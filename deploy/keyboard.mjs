import assert from 'node:assert/strict'
import { heldKeys } from './held-keys.mjs'
import { setTimeout as delay } from 'node:timers/promises'
import { pixels } from './pixels.mjs'
import { decode, track, readSpawn, terminalRows } from './vision.mjs'
import { guard } from './guard.mjs'
import { compositor } from './composite.mjs'
import { windowsSampler } from './native.mjs'
import { cells, move } from './physics.mjs'
import { isDeepStrictEqual } from 'node:util'
import { transient } from './recovery.mjs'
import { victory, topout, countdown, personalBest, RestartTransition } from './transition.mjs'
export { victory, topout } from './transition.mjs'

const keys = {
  Left: 'ArrowLeft',
  Right: 'ArrowRight',
  CW: 'ArrowUp',
  CCW: 'KeyZ',
  Rot180: 'KeyA',
  Hold: 'KeyC',
  SD: 'ArrowDown',
  HD: 'Space',
}
export function validTransition(before, after, last) {
  if (last && [1, 0, null].includes(before.remaining) && [null, 0].includes(after.remaining))
    return after.caption === '' || victory(after.caption) || personalBest(after.caption)
  return (
    !after.caption &&
    Number.isInteger(before.remaining) &&
    before.remaining > 0 &&
    after.remaining === before.remaining - 1
  )
}
export function sameFootprintRotation(key, pose, target, rows) {
  if (key !== 'Rot180' || !target || !['I', 'S', 'Z'].includes(pose.piece)) return false
  const occupied = (p) =>
    cells(p)
      .map(([y, x]) => y * 10 + x)
      .sort((a, b) => a - b)
  return (
    isDeepStrictEqual(move({ rows }, pose, key), target) &&
    isDeepStrictEqual(occupied(pose), occupied(target))
  )
}
export async function controller(page, { url, account, log, signal, das, native = false, onInterrupt }) {
  const now = () => performance.now()
  signal.throwIfAborted()
  const watcher = await page.evaluateHandle(guard, account)
  const input = heldKeys(page.keyboard, signal)
  const sleep = (ms) => delay(ms, undefined, { signal })
  // One turn of the event loop, for the last moments before a hard drop.
  const tick = () => {
    signal.throwIfAborted()
    return new Promise((resolve) => setImmediate(resolve))
  }
  let closed = false,
    dispose
  if (onInterrupt) {
    void watcher
      .evaluate((fn) => fn.interrupted)
      .then(
        (reason) => {
          if (!closed && reason) onInterrupt(reason)
        },
        () => {
          if (!closed) onInterrupt('game tab changed')
        },
      )
  }
  const tab = () => {
    signal.throwIfAborted()
    assert(!closed, 'closed input controller')
    assert(page.url() === url && page.context().pages().length === 1, 'game tab changed')
  }
  const check = async (code = '', ticket) => {
    tab()
    const result = await watcher.evaluate((fn, args) => fn(...args), [code, ticket])
    tab()
    signal.throwIfAborted()
    return result
  }
  let lastSample, presented, dropTime
  const cancelCapture = () => presented?.close?.()
  signal.addEventListener('abort', cancelCapture, { once: true })
  const capture = async (transition = false, last = false) => {
    if (native && presented) {
      for (let attempt = 0; attempt < 2; attempt++) {
        tab()
        const { before, after, centres } = await presented()
        tab()
        if (before.remaining === after.remaining && before.caption === after.caption)
          return (lastSample = { remaining: after.remaining, caption: after.caption, ...centres })
        assert(transition && !attempt && validTransition(before, after, last), 'changed while sampling')
      }
      throw Error('unstable capture')
    }
    await check()
    let raw = await page.evaluate(pixels, Boolean(presented))
    if (presented && !raw.caption) {
      for (let attempt = 0; attempt < 2; attempt++) {
        const centres = await presented()
        const after = await page.evaluate(pixels, true)
        if (raw.remaining === after.remaining && raw.caption === after.caption) {
          Object.assign(raw, centres)
          break
        }
        // Only an already dispatched HD may change the counter. Discard a torn
        // frame and re-read once with no further key. Never retry the input.
        assert(transition && !attempt && validTransition(raw, after, last), 'changed while sampling')
        raw = after
        if (raw.caption) break
      }
      await check()
    }
    lastSample = raw
    return lastSample
  }
  const read = async () => {
    for (let i = 0; ; i++) {
      try {
        const raw = await capture()
        if (topout(raw.caption)) throw Error('topout')
        assert(!raw.caption, 'unexpected overlay: ' + raw.caption.slice(0, 50))
        return decode(raw, raw.remaining)
      } catch (e) {
        if (i >= 2 || !transient(e)) throw e
        log('resample', { reason: e.message.split('\n')[0] })
        await sleep(16)
      }
    }
  }
  let started = false,
    reloadGate
  async function reloadReady() {
    assert(reloadGate, 'not eligible for reload')
    const gate = reloadGate
    reloadGate = undefined
    const first = await check(':reload')
    assert(gate.canReload(first), 'unconfirmed page before reload')
    await sleep(140)
    const second = await check(':reload')
    assert.deepEqual(second, first, 'unstable page before reload')
    assert(gate.canReload(second), 'unconfirmed page before reload')
    return second
  }
  async function start(restart = false, previous, debit = () => {}) {
    assert(!started, 'already started')
    started = true
    let prior, gate, unknownSince
    const observe = async () => {
      const view = await check(':observe')
      const phase = gate.sent ? 'after_f4' : 'before_f4'
      const token = JSON.stringify([phase, view])
      if (prior !== token) {
        prior = token
        log('transition_view', {
          phase,
          remaining: view.remaining,
          captions: view.captions.slice(0, 8).map((x) => x.slice(0, 400)),
        })
      }
      try {
        const state = gate.observe(view, now())
        unknownSince = undefined
        return { view, state }
      } catch (e) {
        // After dispatch, wait without sending anything for a transient
        // unreadable caption. Persistent or security-related UI is fatal.
        if (
          !gate.sent ||
          e.message !== 'unexpected overlay after restart' ||
          /captcha|verif|cloudflare|access denied|too many requests|rate limit|pause|sign in|login/i.test(
            view.captions.join(' '),
          )
        )
          throw e
        unknownSince ??= now()
        if (now() - unknownSince >= 1200) throw e
        return { view, state: 'obscured' }
      }
    }
    if (restart) {
      gate = new RestartTransition(previous)
      const limit = now() + 9000
      let reserved = false,
        announced = false
      while (now() < limit) {
        const { view, state } = await observe()
        if (state === 'ready') {
          if (!reserved) {
            debit()
            reserved = true
          }
          // The same watcher checks focus, dialogs and the exact caption
          // snapshot again when arming the trusted F4. No blind retry.
          if (await check('F4', view)) {
            gate.dispatched()
            await input.press('F4')
            await check()
            log('restart', { key: 'F4' })
            break
          }
        } else if (!announced) {
          log('settling', { status: 'settling' })
          announced = true
        }
        await sleep(40)
      }
      assert(gate.sent, 'result transition timeout; no retry')
    }
    log('await_spawn', {})
    const deadline = now() + 9000
    let caption, candidate
    while (now() < deadline) {
      await sleep(24)
      if (gate && (await observe()).state !== 'opening') {
        candidate = undefined
        continue
      }
      const raw = await capture()
      if (raw.caption !== caption) {
        caption = raw.caption
        log('caption', { caption: caption.slice(0, 40) })
      }
      if (raw.caption) {
        if (gate) gate.observe({ captions: [raw.caption], remaining: raw.remaining }, now())
        else assert(countdown(raw.caption), 'unexpected opening overlay')
        candidate = undefined
        continue
      }
      if (restart && raw.remaining !== 100) continue
      if (
        !presented &&
        !raw.caption &&
        raw.board.every((v) => v === '0,0,0,0') &&
        raw.next.every((v) => v === '0,0,0,0')
      ) {
        presented = native
          ? await windowsSampler(page, watcher, () => log('canvas_relocated', {}))
          : await compositor(page)
        tab()
        log('capture', {
          source: native ? 'visible canvas centres, Windows' : 'visible canvas centres, composited',
        })
        continue
      }
      if (raw.caption || !raw.board.some((v) => v.endsWith(',255'))) continue
      if (!raw.board.slice(0, 10).some((v) => v.endsWith(',255'))) continue
      const first = decode(raw, raw.remaining)
      const observed = readSpawn(first).o
      // A direct buffer can be present for one frame only. Select the
      // source before any decision and require the same visible opening.
      if (candidate) assert.deepEqual(observed, candidate, 'unstable opening')
      if ((!presented || gate) && !candidate) {
        candidate = observed
        continue
      }
      if (!presented) log('capture', { source: 'visible canvas centres, direct' })
      return first
    }
    if (gate?.sent && gate.canReload(await check(':reload'))) {
      reloadGate = gate
      throw Error('F4 synchronization timeout')
    }
    throw Error('opening timeout; no retry')
  }
  async function send(key, before, pose, target, rows, last, deadline = Infinity) {
    assert(started && Object.hasOwn(keys, key), 'unarmed input')
    const code = keys[key]
    await check(code)
    const t = now()
    assert(t < deadline, 'lock delay budget exhausted before dispatch')
    if (last) {
      assert(key === 'HD' && before.remaining === 1, 'invalid terminal attempt')
      log('terminal_attempt', { remaining: before.remaining })
    }
    if (key === 'SD') {
      // Only Instant soft drop. Release even on focus loss or bad frame.
      return input.press(code, async () => {
        while (now() - t < 180) {
          if (!presented) await sleep(8)
          const f = await read()
          assert(
            f.remaining === before.remaining &&
              f.hold === before.hold &&
              f.next.join('') === before.next.join(''),
            'soft drop drift',
          )
          assert(now() - t < 300, 'unverified soft drop time')
          if (track(f, rows, pose).y === target.y) return f
        }
        throw Error('soft drop timeout')
      })
    }
    await input.press(code)
    if (key === 'HD') dropTime = now()
    if (key === 'Left' || key === 'Right') assert(now() - t < das - 10, 'tap too close to DAS')
    do {
      if (!presented) await sleep(12)
      const raw = await capture(key === 'HD', last)
      if (topout(raw.caption)) throw Error('topout')
      if (last) {
        const greyRows = terminalRows(raw)
        if (greyRows) return { remaining: raw.remaining, greyRows }
        // A PB may be drawn before the final counter. Never infer a win
        // solely from the PB banner when the counter is hidden.
        const pb = personalBest(raw.caption)
        if (pb && raw.remaining !== 0) {
          await sleep(16)
          continue
        }
        const won = victory(raw.caption) || pb
        assert(!raw.caption || won, 'unexpected terminal overlay')
        if (raw.remaining === 0) {
          if (raw.caption) return { remaining: 0, caption: raw.caption.slice(0, 80) }
          return decode(raw, 0)
        }
        if (won && raw.remaining === null) {
          return { remaining: 0, counterVisible: false, caption: raw.caption.slice(0, 80) }
        }
        continue
      }
      assert(!raw.caption, 'overlay while playing')
      assert(now() - t < 450, 'late visual acknowledgement')
      const f = decode(raw, raw.remaining)
      const identical =
        f.grid.join('') === before.grid.join('') &&
        f.next.join('') === before.next.join('') &&
        f.hold === before.hold
      // A swap of identical pieces is invisible; its spawn pose is still verified by race().
      if (!identical || (key === 'Hold' && before.hold === pose.piece)) return f
      // Some S/Z/I kicks change the rotation state but not a single cell.
      // The trusted keydown and the exact occupied cells are observable, the
      // internal rotation index is not. Never press it twice to get a change.
      if (sameFootprintRotation(key, pose, target, rows)) {
        track(f, rows, target, { exact: true })
        log('same_footprint', { key, before: pose, predicted: target })
        return f
      }
    } while (now() - t < (last ? 3000 : 180))
    throw Error('no visual acknowledgement for ' + key)
  }
  // Moves through the open air: every key is still armed, trusted and released on its own,
  // but the screen is read once, after the last one, until `seen` accepts what it shows.
  // `pause` spreads the keys over time that would be spent waiting for the hard drop anyway.
  async function burst(list, seen, deadline = Infinity, tell = () => {}, pause = 0) {
    assert(started && list.length, 'unarmed input')
    const began = now()
    let sent = 0
    try {
      for (const key of list) {
        assert(['Hold', 'Left', 'Right', 'CW', 'CCW', 'Rot180'].includes(key), 'not a move in the air')
        if (sent && pause > 0) {
          const until = began + sent * pause
          while (now() < until) await tick()
        }
        await check(keys[key])
        const t = now()
        assert(t < deadline, 'lock delay budget exhausted before dispatch')
        tell(sent)
        await input.press(keys[key])
        sent++
        if (key === 'Left' || key === 'Right') assert(now() - t < das - 10, 'tap too close to DAS')
      }
      const t = now()
      do {
        if (!presented) await sleep(12)
        const raw = await capture()
        if (topout(raw.caption)) throw Error('topout')
        assert(!raw.caption, 'overlay while playing')
        const f = decode(raw, raw.remaining)
        if (seen(f)) return f
      } while (now() - t < 180)
      throw Error('no visual acknowledgement for ' + list.at(-1))
    } catch (error) {
      error.sent = sent
      throw error
    }
  }
  return {
    guard: check,
    recover: true,
    now,
    sleep,
    tick,
    log,
    read,
    send,
    burst,
    start,
    reloadReady,
    diagnostic: () => lastSample,
    lastDrop: () => dropTime,
    close() {
      if (dispose) return dispose
      closed = true
      dispose = (async () => {
        signal.removeEventListener('abort', cancelCapture)
        cancelCapture()
        try {
          await input.close()
        } finally {
          await watcher.evaluate((fn) => fn.dispose()).catch(() => {})
          await watcher.dispose().catch(() => {})
        }
      })()
      return dispose
    },
    next: async (nextLog) => {
      await check()
      presented?.close?.()
      presented = null
      lastSample = undefined
      dropTime = undefined
      started = false
      log = nextLog
    },
  }
}
