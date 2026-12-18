import assert from 'node:assert/strict'
import { setTimeout as sleep } from 'node:timers/promises'
import { pixels } from './pixels.mjs'
import { decode, track, readSpawn, terminalRows } from './vision.mjs'
import { guard } from './guard.mjs'
import { compositor } from './composite.mjs'
import { windowsSampler } from './native.mjs'
import { cells, move } from './physics.mjs'
import { isDeepStrictEqual } from 'node:util'
import { transient } from './recovery.mjs'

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
export function victory(caption) {
  return (
    typeof caption === 'string' &&
    /^(?:finish(?:ed)?|complete(?:d)?|success|congratulations)[!.]*$/i.test(caption.trim())
  )
}
export const topout = (caption) => /^(game over|top out|topped out)[!.]*$/i.test(caption)
export function canRestart(caption) {
  return caption === '' || victory(caption) || topout(caption)
}
export function validTransition(before, after, last) {
  if (last && [1, 0, null].includes(before.remaining) && [null, 0].includes(after.remaining))
    return after.caption === '' || victory(after.caption)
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
export async function controller(page, { url, account, log, signal, das, native = false }) {
  const now = () => performance.now()
  const watcher = await page.evaluateHandle(guard, account)
  const tab = () => {
    signal.throwIfAborted()
    assert(page.url() === url && page.context().pages().length === 1, 'game tab changed')
  }
  const check = async (code = '') => {
    tab()
    await watcher.evaluate((fn, arg) => fn(arg), code)
    signal.throwIfAborted()
  }
  let lastSample, presented, dropTime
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
  let started = false
  async function start(restart = false) {
    assert(!started, 'already started')
    started = true
    // Only the batch driver can authorize one restart after a classified game result.
    if (restart) {
      await check()
      const { caption } = await page.evaluate(pixels, true)
      assert(canRestart(caption), 'unexpected overlay before restart')
      await check('F4')
      await page.keyboard.press('F4')
      await check()
      log('restart', { key: 'F4' })
    }
    log('await_spawn', {})
    const deadline = now() + 9000
    let caption,
      candidate,
      countdown = !restart
    while (now() < deadline) {
      await sleep(24)
      const raw = await capture()
      if (raw.caption !== caption) {
        caption = raw.caption
        log('caption', { caption: caption.slice(0, 40) })
      }
      if (!countdown && /^(READY|GO)!?$/i.test(raw.caption)) countdown = true
      if (!countdown || (restart && raw.remaining !== 100)) continue
      if (
        !presented &&
        !raw.caption &&
        raw.board.every((v) => v === '0,0,0,0') &&
        raw.next.every((v) => v === '0,0,0,0')
      ) {
        presented = native
          ? await windowsSampler(page, watcher, () => log('canvas_relocated', {}))
          : await compositor(page)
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
      if (!presented && !candidate) {
        candidate = observed
        continue
      }
      if (!presented) log('capture', { source: 'visible canvas centres, direct' })
      return first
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
      try {
        await page.keyboard.down(code)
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
      } finally {
        await page.keyboard.up(code)
      }
    }
    await page.keyboard.press(code)
    if (key === 'HD') dropTime = now()
    if (key === 'Left' || key === 'Right') assert(now() - t < das - 10, 'tap too close to DAS')
    do {
      if (!presented) await sleep(12)
      const raw = await capture(key === 'HD', last)
      if (topout(raw.caption)) throw Error('topout')
      if (last) {
        const greyRows = terminalRows(raw)
        if (greyRows) return { remaining: raw.remaining, greyRows }
        const won = victory(raw.caption)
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
  return {
    guard: check,
    recover: true,
    now,
    sleep,
    log,
    read,
    send,
    start,
    diagnostic: () => lastSample,
    lastDrop: () => dropTime,
    close: () => presented?.close?.(),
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
