import assert from 'node:assert/strict'
import { join } from 'node:path'
import { parseArgs } from 'node:util'
import { openSync, writeSync, closeSync, readFileSync } from 'node:fs'
import { createHash, randomUUID } from 'node:crypto'
import { setTimeout as sleep } from 'node:timers/promises'
import { controller } from './keyboard.mjs'
import { race } from './controller.mjs'
import { binary, engine, strategies } from './engine.mjs'
import { Pace, reserve } from './safety.mjs'

const { values: v } = parseArgs({
  options: {
    'one-confirmed-game': { type: 'boolean' },
    strategy: { type: 'string', default: 'flux' },
    pps: { type: 'string', default: '2' },
    bound: { type: 'string' },
  },
})
if (!v['one-confirmed-game']) {
  console.log('Disarmed. Read deploy/README.md before authorizing one game.')
  process.exit(0)
}
const { dedicated, standby, url, origin, account } = await import('./browser.mjs')
const strategy = v.strategy,
  pps = Number(v.pps),
  bound = v.bound === undefined ? null : Number(v.bound)
assert(strategies.includes(strategy))
new Pace(pps, 0)
const id = randomUUID()
const fd = openSync(join(import.meta.dirname, 'local', id + '.jsonl'), 'wx')
const abort = new AbortController()
const started = performance.now()
function log(event, data) {
  const ms = Number((performance.now() - started).toFixed(3))
  writeSync(fd, JSON.stringify({ event, ms, ...data }) + '\n')
  if (event === 'lock')
    console.log(
      strategy,
      '|',
      data.locked,
      'pcs |',
      100 - data.remaining,
      '/ 100 |',
      data.keys,
      'keys |',
      data.pps.toFixed(2),
      'PPS',
    )
  if (['caption', 'result', 'stop', 'replay', 'game', 'capture', 'opening'].includes(event))
    console.log(event, data)
}
let release, context, bot, io
function emergency() {
  abort.abort()
  bot?.stop()
  void context?.close().catch(() => {})
}
process.on('SIGINT', emergency)
process.on('SIGTERM', emergency)
console.log(
  'One private Cheese 100L |',
  strategy,
  '| PPS cap',
  pps,
  '| Bound',
  bound ?? 'off',
  '| Esc or Ctrl+C stops |',
  id,
)
try {
  bot = engine(strategy, bound)
  const sha256 = createHash('sha256')
    .update(readFileSync(binary('decide')))
    .digest('hex')
  log('session', {
    id,
    at: new Date().toISOString(),
    offline: false,
    strategy,
    pps,
    bound,
    decide_sha256: sha256,
  })
  const opened = await dedicated()
  context = opened.context
  const page = opened.page
  abort.signal.throwIfAborted()
  assert(await page.evaluate(() => document.hasFocus() && !document.hidden), 'profile tab not focused')
  release = reserve(join(process.env.LOCALAPPDATA, 'DigKiwi', 'safety'), Date.now(), {
    strategy,
    pps,
    bound,
  })
  log('start', { mode: 'private-cheese-100', method: 'single navigation' })
  await standby(page)
  io = await controller(page, { url, account, log, signal: abort.signal, das: 133 })
  const first = await io.start()
  log('opening', { remaining: first.remaining, garbage_rows: first.garbage_rows })
  const result = await race(io, bot, first, { pps, bound })
  log('game', result)
  if (result.status === 'finish') {
    // Only an actual site-created link may be reported. Never submit a result.
    for (let i = 0; i < 35; i++) {
      await sleep(400)
      const links = await page.evaluate(() =>
        [...document.querySelectorAll('a[href*="/replay/"]')]
          .filter((a) => a.checkVisibility())
          .map((a) => a.href),
      )
      const replay = links.find(
        (h) => h.startsWith(origin + '/replay/') && /^\d+\/?$/.test(h.slice(origin.length + 8)),
      )
      if (replay) {
        log('replay', { replay })
        break
      }
    }
    console.log('Confirm playback separately on the official replay page.')
  }
} catch (e) {
  if (io) log('last_visible_centres', { sample: io.diagnostic() })
  const reason = String(e.message).split('\n')[0].replaceAll(account, '[profile]').slice(0, 180)
  log('stop', { reason })
  process.exitCode = 1
} finally {
  bot?.stop()
  try {
    await context?.close()
  } finally {
    release?.()
    closeSync(fd)
  }
}
