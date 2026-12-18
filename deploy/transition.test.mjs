import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync, mkdtempSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { tmpdir } from 'node:os'
import { randomUUID } from 'node:crypto'
import { chromium } from 'playwright-core'
import { controller } from './keyboard.mjs'
import { RestartTransition, resultTime, personalBest } from './transition.mjs'
import { readSpawn, decode } from './vision.mjs'
import { summarize, launchArgs } from './desk.mjs'
import { runSeries } from './series.mjs'

const pb =
  '45.329\nYOUR NEW PERSONAL BEST\nYour previous record was 46.287 achieved 0 days ago. The improvement is 0.958.\n Cheese race 100L by [profile]'
const done = { status: 'finish', locked: 167, remaining: 0, elapsed_ms: 45247.6 }
const lost = { status: 'operation', reason: 'F4 synchronization timeout', recovery: 'reload' }
const view = (captions = [], remaining = null) => ({ captions, remaining })
test('PB clock is only associated with an already confirmed finish and an exact official URL', () => {
  assert.deepEqual(resultTime(pb, done.elapsed_ms), { ms: 45329, text: '45.329' })
  assert.equal(resultTime(pb, 20000), null)
  assert.equal(resultTime(pb + '\nChallenge', done.elapsed_ms), null)
  assert(personalBest(pb))
  assert(!personalBest('YOUR NEW PERSONAL BEST\nTry again'))
  const id = randomUUID(),
    path = join(mkdtempSync(join(tmpdir(), 'Kiwi-clock-')), id + '.jsonl')
  const write = (rows) =>
    writeFileSync(
      path,
      [
        { event: 'session', id, offline: false, strategy: 'wide', pps: 4 },
        { event: 'start', method: 'F4' },
        ...rows,
      ]
        .map((x) => JSON.stringify(x))
        .join('\n'),
    )
  const result = [
    { event: 'result_view', stage: pb },
    { event: 'game', ...done },
  ]
  write(result)
  assert(!summarize(path, id).resultTime)
  write([...result, { event: 'replay', replay: 'https://jstris.jezevec10.com/replay/123' }])
  const r = summarize(path, id)
  assert.equal(r.locked, 167)
  assert.equal(r.pps.toFixed(2), '3.68')
  assert.equal(r.resultTime, '45.329')
  assert(!r.review)
  const blocked = { event: 'stop', reason: 'unexpected overlay before restart' }
  write([blocked])
  assert(!summarize(path, id).entered)
  write([{ event: 'restart', key: 'F4' }, blocked])
  assert(summarize(path, id).entered)
})
test('fresh countdown, terminal context and all visible captions are mandatory', () => {
  for (const banner of [
    'FINISHED!',
    pb,
    '45.329',
    'YOUR NEW PERSONAL BEST',
    'YOUR NEW PERSONAL BEST\nThis was your first game. Get another PB to track the improvement.',
  ]) {
    const gate = new RestartTransition(done)
    assert.equal(gate.observe(view([banner]), 10), 'settling')
    assert.throws(() => gate.dispatched(), /unarmed/)
    assert.equal(gate.observe(view([banner]), 510), 'ready')
    gate.dispatched()
    assert.throws(() => gate.dispatched(), /duplicate/)
    assert.equal(gate.observe(view([], 100), 530), 'await_countdown')
    assert.equal(gate.observe(view([banner, 'READY'], 100), 600), 'countdown')
    assert.equal(gate.observe(view([banner], 100), 690), 'clearing')
    assert.equal(gate.observe(view(['GO!'], 100), 800), 'countdown')
    assert.equal(gate.observe(view([], 99), 1150), 'await_countdown')
    assert.equal(gate.observe(view([], 100), 1200), 'opening')
    assert(!gate.canReload(view(['READY'], 100)))
    assert(!gate.canReload(view(['unknown'], 100)))
  }
  const gate = new RestartTransition(done)
  for (const s of [[pb, 'Unknown'], ['45.329\nUnknown'], ['READY'], ['PAUSE'], ['1:23.456']])
    assert.throws(() => gate.observe(view(s), 0), /unexpected/)
  assert.throws(() => new RestartTransition({ status: 'bound' }).observe(view([pb]), 0), /overlay/)
  assert.throws(() => new RestartTransition({ status: 'awaiting_replay' }))
  assert.throws(() => gate.observe(view([], 97), 0), /counter/)
  const top = new RestartTransition({ status: 'topout' })
  assert.equal(top.observe(view(['Game Over!'], 88), 0), 'settling')
  assert.equal(top.observe(view([], 88), 50), 'ready')
})
test('reload is limited to one counted, rate-limited attempt following failed F4, never single or after deadline', async () => {
  const opt = { strategy: 'wide', confirmed: true, pps: 4, bound: null, reloadOnce: true }
  assert.throws(() => launchArgs({ ...opt, attempts: 1 }))
  assert(launchArgs({ ...opt, attempts: 3 }).includes('--reload-once'))
  for (const [attempts, enabled, target, expected] of [
    [2, true, null, ['navigate', 'F4']],
    [4, false, null, ['navigate', 'F4']],
    [5, true, 167, ['navigate']],
    ['time', true, null, ['navigate', 'F4']],
    ['goal', true, null, ['navigate', 'F4', 'reload', 'F4']],
  ]) {
    const actions = []
    let t = 0
    await runSeries({
      attempts,
      minutes: attempts === 'time' ? 0.3 : null,
      rate: 6,
      reloadOnce: enabled,
      target,
      now: () => t,
      wait: async (ms) => {
        t += ms
      },
      signal: new AbortController().signal,
      play: async (i, entered, method, inTime) => {
        assert(inTime())
        entered()
        assert.equal(t, (i - 1) * 10000)
        actions.push(method)
        assert(i <= 4)
        return i % 2 === 1 ? done : lost
      },
    })
    assert.deepEqual(actions, expected)
  }
})

const sample = readFileSync(new URL('./evidence/opaque-stop.jsonl', import.meta.url), 'utf8')
  .trim()
  .split('\n')
  .map(JSON.parse)
  .at(-2).sample
const html =
  '<nav><span class="umd-uname">offline</span></nav><div id="ch1"><a href="/u/offline">offline</a> your private room</div><div id="lrem"></div><div id="stage"><canvas id="myCanvas" width=200 height=400></canvas><canvas id="holdCanvas" width=80 height=80></canvas><canvas id="queueCanvas" width=80 height=300></canvas><div class="gCapt" id="prev" style="white-space:pre-line"></div><div class="gCapt" id="count"></div></div>'
async function fixture(browser, scenario) {
  const page = await browser.newPage()
  await page.context().setOffline(true)
  await page.goto('data:text/html;charset=utf-8,' + encodeURIComponent(html))
  const paint = ({ sample, pb, scenario }) => {
    for (const [id, k, w] of [
      ['myCanvas', 'board', 10],
      ['holdCanvas', 'hold', 4],
      ['queueCanvas', 'next', 4],
    ]) {
      const ctx = document.getElementById(id).getContext('2d')
      sample[k].forEach((v, i) => {
        const [r, g, b, a] = v.split(',').map(Number)
        ctx.fillStyle = 'rgba(' + [r, g, b, a / 255].join(',') + ')'
        ctx.fillRect((i % w) * 20, Math.floor(i / w) * 20, 20, 20)
      })
    }
    const el = (id) => document.getElementById(id)
    el('prev').textContent = pb.replace('[profile]', 'offline')
    window.trusted = []
    if (scenario === 'unknown') el('count').textContent = 'Unknown control'
    if (scenario === 'modal')
      document.body.insertAdjacentHTML('beforeend', '<dialog open>Check</dialog>')
    if (scenario === 'challenge') document.title = 'Just a moment...'
    window.addEventListener('keydown', (e) => {
      if (!e.isTrusted) return
      window.trusted.push(e.code)
      if (e.code !== 'F4') return
      el('lrem').textContent = '100'
      if (scenario === 'missing') {
        el('prev').textContent = ''
        return
      }
      el('count').textContent = 'READY'
      if (scenario === 'after') el('prev').textContent = 'Unknown control'
      if (scenario === 'obscured') el('prev').textContent = 'fragment'
      setTimeout(() => {
        if (scenario !== 'after') el('prev').textContent = ''
        el('count').textContent = 'GO!'
      }, 170)
      setTimeout(() => {
        el('count').textContent = ''
      }, 320)
    })
  }
  await page.evaluate(paint, { sample, pb, scenario })
  const events = []
  const io = await controller(page, {
    account: 'offline',
    url: page.url(),
    signal: new AbortController().signal,
    das: 133,
    log: (event, d) => events.push({ event, ...d }),
  })
  if (scenario === 'blur') await page.evaluate(() => window.dispatchEvent(new Event('blur')))
  if (scenario === 'fade')
    await page.evaluate(() => setTimeout(() => (document.getElementById('prev').textContent = ''), 100))
  return { page, io, events, paint }
}

test('offline Chrome handles PB fading or persisting across trusted F4, rejects overlays and blur', async () => {
  const b = await chromium.launch({ channel: 'chrome', headless: true, chromiumSandbox: true })
  try {
    for (const scenario of [
      'fade',
      'persist',
      'obscured',
      'unknown',
      'modal',
      'challenge',
      'blur',
      'after',
    ]) {
      const { page, io, events } = await fixture(b, scenario)
      let debits = 0
      const go = io.start(true, done, () => debits++)
      if (['fade', 'persist', 'obscured'].includes(scenario)) {
        const f = await go
        assert.deepEqual(readSpawn(f).o, readSpawn(decode(sample, 100)).o)
        assert(
          events.some(
            (e) => e.event === 'transition_view' && e.captions.some((x) => x.includes('PERSONAL BEST')),
          ),
        )
        assert(
          events.some(
            (e) =>
              e.event === 'transition_view' && e.phase === 'after_f4' && e.captions.includes('READY'),
          ),
        )
      } else await assert.rejects(go, /unexpected overlay|unexpected dialog|verification|blur/)
      const sent = ['fade', 'persist', 'obscured', 'after'].includes(scenario)
      assert.equal(debits, Number(sent))
      assert.deepEqual(await page.evaluate(() => window.trusted), sent ? ['F4'] : [])
      await assert.rejects(io.reloadReady(), /not eligible/)
      await page.close()
    }
  } finally {
    await b.close()
  }
})
test('offline Chrome missing countdown authorizes a single focused reload check, never repeats F4', async () => {
  const b = await chromium.launch({ channel: 'chrome', headless: true, chromiumSandbox: true })
  try {
    const { page, io, paint } = await fixture(b, 'missing')
    await assert.rejects(io.start(true, done), /F4 synchronization timeout/)
    assert.deepEqual(await page.evaluate(() => window.trusted), ['F4'])
    await io.next(() => {})
    await page.evaluate(() =>
      document.body.insertAdjacentHTML('beforeend', '<dialog open>unknown</dialog>'),
    )
    await assert.rejects(io.guard(':reload'), /unexpected dialog/)
    await page.evaluate(() => document.querySelector('dialog').remove())
    const ticket = await io.reloadReady()
    assert.equal(ticket.remaining, 100)
    await assert.rejects(io.reloadReady(), /not eligible/)
    assert.deepEqual(await io.guard(':reload'), ticket)
    const url = page.url()
    await page.reload()
    assert.equal(page.url(), url)
    await page.evaluate(paint, { sample, pb: '', scenario: 'fresh' })
    await page.evaluate(() => {
      document.getElementById('lrem').textContent = '100'
    })
    const fresh = await controller(page, {
      url,
      account: 'offline',
      signal: new AbortController().signal,
      das: 133,
      log() {},
    })
    assert.deepEqual(readSpawn(await fresh.start()).o, readSpawn(decode(sample, 100)).o)
    assert.deepEqual(await page.evaluate(() => window.trusted), [])
    await page.evaluate(() => window.dispatchEvent(new Event('blur')))
    await assert.rejects(fresh.guard(':reload'), /blur/)
  } finally {
    await b.close()
  }
})
