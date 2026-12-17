import assert from 'node:assert/strict'
import { join } from 'node:path'
import { parseArgs } from 'node:util'
import { writeSync, readFileSync } from 'node:fs'
import { createHash, randomUUID } from 'node:crypto'
import { setTimeout as sleep } from 'node:timers/promises'
import { controller } from './keyboard.mjs'
import { race } from './controller.mjs'
import { binary, engine } from './engine.mjs'
import { reserve } from './safety.mjs'
import { openLog, closeLog, configuration, logDir, replayUrl } from './runtime.mjs'

const { values: v } = parseArgs({
  options: {
    'one-confirmed-game': { type: 'boolean' },
    engineering: { type: 'boolean' },
    strategy: { type: 'string', default: 'flux' },
    pps: { type: 'string', default: '2' },
    bound: { type: 'string' },
  },
})
const engineering = v.engineering === true
assert(!(engineering && v['one-confirmed-game']), 'choose exactly one launch mode')
if (!v['one-confirmed-game'] && !engineering) {
  console.log('Disarmed. Read deploy/README.md before authorizing one game.')
  process.exit(0)
}
let account, url
const strategy = v.strategy,
  pps = Number(v.pps),
  bound = v.bound === undefined ? null : Number(v.bound)
configuration({ strategy, pps, bound })
if (engineering)
  assert(strategy === 'flux' && pps === 2 && bound === null, 'wrong engineering configuration')
const id = randomUUID()
const fd = openLog(logDir, id)
const abort = new AbortController()
const started = performance.now()
let possibleFinish = false
function log(event, data) {
  if (event === 'terminal_attempt') possibleFinish = true
  const ms = Number((performance.now() - started).toFixed(3))
  writeSync(fd, JSON.stringify({ event, ms, ...data }) + '\n')
  if (
    process.connected &&
    [
      'session',
      'profile',
      'start',
      'opening',
      'decision',
      'lock',
      'terminal_attempt',
      'game',
      'replay',
      'stop',
    ].includes(event)
  ) {
    // Only progress and results go to the launcher. No page handles, samples or decision inputs.
    const { locked, remaining, keys, pps, status, reason, decision_ms, replay } = data
    process.send(
      { event, id, ms, locked, remaining, keys, pps, status, reason, decision_ms, replay },
      (error) => {
        if (error) emergency()
      },
    )
  }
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
let finished = false
async function collectResult(page) {
  // No game inputs after a potential last drop, even when its overlay was
  // unrecognised. Read only the visible stage and the site's replay links.
  for (let i = 0; i < 35; i++) {
    await sleep(400)
    if (page.url() !== url) return
    const { links, stage } = await page.evaluate(() => ({
      links: [...document.querySelectorAll('a[href*="/replay/"]')]
        .filter((a) => a.checkVisibility())
        .map((a) => a.href),
      stage: document.getElementById('stage')?.innerText.slice(0, 400) ?? '',
    }))
    const replay = links.find(replayUrl)
    if (i === 0 || replay || i === 34)
      log('result_view', { stage: stage.replaceAll(account, '[profile]') })
    if (replay) {
      log('replay', { replay })
      return
    }
  }
}
function emergency() {
  abort.abort()
  bot?.stop()
  void context?.close().catch(() => {})
}
process.on('SIGINT', emergency)
process.on('SIGTERM', emergency)
if (process.send) {
  process.on('disconnect', emergency)
  process.on('message', (message) => {
    if (message === 'stop') emergency()
  })
}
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
    engineering,
    strategy,
    pps,
    bound,
    decide_sha256: sha256,
  })
  const browser = await import('./browser.mjs')
  account = browser.account
  url = browser.url
  abort.signal.throwIfAborted()
  const opened = await browser.dedicated(abort.signal, (data) => log('profile', data))
  context = opened.context
  const page = opened.page
  abort.signal.throwIfAborted()
  assert(await page.evaluate(() => document.hasFocus() && !document.hidden), 'profile tab not focused')
  release = reserve(join(process.env.LOCALAPPDATA, 'DigKiwi', 'safety'), Date.now(), {
    engineering,
    strategy,
    pps,
    bound,
  })
  log('start', { mode: 'private-cheese-100', method: 'single navigation' })
  abort.signal.throwIfAborted()
  await browser.standby(page)
  io = await controller(page, { url, account, log, signal: abort.signal, das: 133 })
  const first = await io.start()
  log('opening', { remaining: first.remaining, garbage_rows: first.garbage_rows })
  const result = await race(io, bot, first, { pps, bound })
  finished = ['finish', 'awaiting_replay'].includes(result.status)
  log('game', result)
  if (finished) {
    await collectResult(page)
    console.log('Confirm playback separately on the official replay page.')
  }
} catch (e) {
  if (io) log('last_visible_centres', { sample: io.diagnostic() })
  const reason = abort.signal.aborted
    ? 'emergency stop'
    : !account
      ? 'Dedicated account missing or invalid'
      : String(e.message).split('\n')[0].replaceAll(account, '[profile]').slice(0, 180)
  log('stop', { reason })
  if (possibleFinish && !finished && !abort.signal.aborted && context?.pages().length === 1)
    await collectResult(context.pages()[0]).catch(() => {})
  process.exitCode = 1
} finally {
  bot?.stop()
  try {
    await context?.close()
  } finally {
    // No further engineering starts after a possible completion until the
    // official playback has been independently checked.
    try {
      closeLog(fd, release, Date.now(), finished || possibleFinish)
    } finally {
      if (process.connected) process.disconnect()
    }
  }
}
