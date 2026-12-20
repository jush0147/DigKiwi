import { execFile, spawn } from 'node:child_process'
import { promisify } from 'node:util'
import { setTimeout as sleep } from 'node:timers/promises'
import assert from 'node:assert/strict'
import { isDeepStrictEqual } from 'node:util'
import { binary } from './engine.mjs'
import { geometry, compositeColor } from './composite.mjs'

export function translated(a, b) {
  if (
    a.dpr !== b.dpr ||
    !isDeepStrictEqual(a.viewport, b.viewport) ||
    a.pageX !== b.pageX ||
    a.pageY !== b.pageY
  )
    return false
  const dx = b.parts.board.x - a.parts.board.x,
    dy = b.parts.board.y - a.parts.board.y
  if (!dx && !dy) return false
  return ['board', 'hold', 'next'].every((key) => {
    const p = a.parts[key]
    return isDeepStrictEqual({ ...p, x: p.x + dx, y: p.y + dy }, b.parts[key])
  })
}

export async function chromePid(page) {
  const browser = page.context().browser()
  const client = await browser.newBrowserCDPSession()
  let pid
  try {
    // The Chrome browser process ID binds the sampler to this foreground window.
    const { processInfo } = await client.send('SystemInfo.getProcessInfo')
    pid = processInfo.find((p) => p.type === 'browser')?.id
    assert(Number.isInteger(pid) && pid > 0)
    return pid
  } finally {
    await client.detach()
  }
}

const run = promisify(execFile)
export async function foreground(game, launcher, signal, activate = false, exe = binary('sample')) {
  signal.throwIfAborted()
  const mode = activate ? '--activate' : '--foreground'
  const { stdout } = await run(exe, [mode, String(game), String(launcher)], {
    windowsHide: true, timeout: 1500, signal,
  })
  return stdout.trim()
}

export async function focusGame(page, launcher, signal, notify, probe = foreground) {
  const pid = await chromePid(page)
  const status = await probe(pid, launcher, signal, true)
  assert(['ready', 'waiting'].includes(status), '請確認專用遊戲視窗未最小化，並關閉其他專用視窗。')
  if (status === 'waiting') notify()
  const deadline = performance.now() + 6000
  do {
    await sleep(status === 'ready' ? 60 : 120, undefined, { signal })
    const current = await probe(pid, launcher, signal, false)
    if (current === 'ready') return
    if (status === 'ready' || current !== 'waiting') break
  } while (performance.now() < deadline)
  throw Error('遊戲視窗未取得前景，未送出 F4。請再按啟動，依提示點遊戲視窗標題列。')
}

export async function windowsSampler(page, watcher, onShift = () => {}) {
  const pid = await chromePid(page)
  let layout = await page.evaluate(geometry)
  let worker = bindGrid(page, pid, layout)
  const sample = async () => {
    let before = await page.evaluate(geometry, watcher)
    const observed = before.layout ?? before
    if (!isDeepStrictEqual(observed, layout)) {
      // Never resample a torn frame. A uniform shift between calls is
      // acceptable only after a second stable measurement with no input.
      assert(translated(layout, observed), 'layout changed before capture')
      const stable = await page.evaluate(geometry, watcher)
      assert.deepEqual(stable, before, 'unstable canvas position')
      worker.close()
      layout = observed
      worker = bindGrid(page, pid, layout)
      onShift()
      before = stable
    }
    if (before.caption) return { before, after: before }
    const bytes = await worker()
    const after = await page.evaluate(geometry, watcher)
    assert.deepEqual(after.layout ?? after, layout, 'layout changed')
    const colors = Array.from({ length: 276 }, (_, i) =>
      compositeColor(bytes.subarray(i * 3, i * 3 + 3), i < 200),
    )
    const centres = {
      board: colors.slice(0, 200),
      hold: colors.slice(200, 216),
      next: colors.slice(216),
    }
    return watcher ? { before, after, centres } : centres
  }
  sample.close = () => worker.close()
  return sample
}

function bindGrid(page, pid, layout) {
  const { dpr, parts, viewport } = layout
  const scaled = (x) => Math.round(x * dpr)
  const rectangles = ['board', 'hold', 'next'].flatMap((key) => {
    const { x, y, w, h, dx, dy } = parts[key]
    return [x, y, x + w * dx, y + h * dy].map(scaled)
  })
  const child = spawn(binary('sample'), [], { windowsHide: true, stdio: ['pipe', 'pipe', 'pipe'] })
  let pending,
    failure,
    reason = ''
  const stop = (err = Error('canvas sampler closed')) => {
    failure ??= err
    if (pending) {
      clearTimeout(pending.timer)
      pending.reject(failure)
      pending = null
    }
    child.kill()
    page.off('close', close)
  }
  const close = () => stop()
  page.once('close', close)
  child.once('error', stop)
  child.stdin.on('error', stop)
  child.stderr.on('data', (chunk) => {
    reason += chunk.toString().slice(0, 400)
  })
  child.once('close', () => stop(Error('Windows canvas: ' + (reason.split('\n')[2] || 'unavailable'))))
  child.stdout.on('data', (chunk) => {
    if (!pending || pending.count + chunk.length > 828) return stop(Error('unexpected canvas sample'))
    chunk.copy(pending.buf, pending.count)
    pending.count += chunk.length
    if (pending.count === 828) {
      clearTimeout(pending.timer)
      pending.resolve(pending.buf)
      pending = null
    }
  })
  child.stdin.write([pid, ...viewport.map(scaled), ...rectangles].join(' ') + '\n')
  const sample = async () => {
    if (failure) throw failure
    assert(!pending)
    return new Promise((resolve, reject) => {
      pending = {
        buf: Buffer.alloc(828),
        count: 0,
        resolve,
        reject,
        timer: setTimeout(() => stop(Error('canvas timeout')), 1000),
      }
      child.stdin.write('sample\n')
    })
  }
  sample.close = close
  return sample
}
