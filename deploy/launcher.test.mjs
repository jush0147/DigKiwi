// The launcher is offline. Both browser opening and the live process are replaced
// with recording fakes. This suite never uses a dedicated account or starts a game.
import test from 'node:test'
import assert from 'node:assert/strict'
import { EventEmitter } from 'node:events'
import { mkdtempSync, writeFileSync, readFileSync, appendFileSync, rmSync, utimesSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { randomUUID, createHash } from 'node:crypto'
import { Desk, launchArgs } from './desk.mjs'
import { launcher } from './launcher.mjs'
import { replayUrl } from './runtime.mjs'
const options = { confirmed: true, strategy: 'flux', pps: 2, bound: null }
function setup() {
  const dir = mkdtempSync(join(tmpdir(), 'DigKiwi UI ')),
    opened = [],
    launched = [],
    commands = []
  const id = randomUUID()
  const put = (id, replay, offline = false) =>
    writeFileSync(
      join(dir, id + '.jsonl'),
      [
        {
          event: 'session',
          id,
          at: '2026-01-02T01:02:03Z',
          offline,
          strategy: 'flux',
          pps: 2,
          bound: null,
        },
        { event: 'opening', ms: 100 },
        { event: 'request', observation: { current: 'S', hold: null, next: ['J', 'O', 'Z', 'I', 'T'] } },
        { event: 'decision', decision_ms: 0.3, decision: { inputs: ['HD'] } },
        { event: 'input', key: 'HD', ms: 610 },
        { event: 'lock', locked: 20, remaining: 90, pps: 1.25, ms: 16100 },
        { event: 'terminal_attempt' },
        { event: 'stop', reason: 'test stop' },
        { event: 'replay', replay },
      ]
        .map((x) => JSON.stringify(x))
        .join('\n') + '\n',
    )
  put(id, 'https://jstris.jezevec10.com/replay/123')
  put(randomUUID(), 'https://example.org/replay/123')
  put(randomUUID(), null, true)
  const services = {
    dir,
    check: async () => {
      throw Error('Unexpected profile check')
    },
    open: (...args) => {
      opened.push(args)
      return true
    },
    launch: (args) => {
      const child = Object.assign(new EventEmitter(), {
        connected: true,
        send: (msg) => commands.push(msg),
      })
      launched.push({ args, child })
      return child
    },
  }
  return { services, commands, launched, opened, id }
}
test('explicitly armed single-game arguments, four strategies, PPS and Bound validation', () => {
  for (const strategy of ['bc4', 'flux', 'kite', 'tilt', 'wide', 'pivot', 'wide_v2', 'wide_v2_48', 'wide_v2_48_net', 'wide_v2_48_trial', 'wide_v2_48_luck', 'convert'])
    for (const pps of [0.25, 2, 4]) {
      assert.deepEqual(launchArgs({ ...options, strategy, pps }), [
        '--one-confirmed-game',
        '--strategy',
        strategy,
        '--pps',
        String(pps),
      ])
    }
  assert.deepEqual(launchArgs({ ...options, bound: 161 }).slice(-2), ['--bound', '161'])
  for (const invalid of [
    { confirmed: false },
    { strategy: 'other' },
    { pps: 0.2 },
    { pps: 4.01 },
    { pps: NaN },
    { bound: 0 },
    { bound: 1.2 },
    { bound: 65536 },
  ])
    assert.throws(() => launchArgs({ ...options, ...invalid }))
})
test('new installation, profile pinning, concurrency, close and stop send no second launch', async () => {
  const { services, commands, launched } = setup(),
    desk = new Desk(services)
  await assert.rejects(desk.dispatch('start', options))
  await assert.rejects(desk.dispatch('profile', '../name'))
  await desk.dispatch('profile', 'offline')
  await assert.rejects(desk.dispatch('profile', 'different'))
  await desk.dispatch('start', options)
  await assert.rejects(desk.dispatch('start', options))
  await assert.rejects(desk.dispatch('login'))
  desk.close()
  desk.close()
  assert.deepEqual(commands, ['stop'])
  launched[0].child.emit('exit', 0)
  await assert.rejects(desk.dispatch('start', options))
  assert.equal(launched.length, 1)
})
test('history ignores simulations and untrusted replay links and never launches an arbitrary path', async () => {
  const { services, opened, id } = setup(),
    desk = new Desk(services)
  for (const url of [
    'https://jstris.jezevec10.com/replay/1?redirect=x',
    'https://jstris.jezevec10.com.evil/replay/2',
    'file:///a',
    'javascript:alert(1)',
    'https://jstris.jezevec10.com/?play=3&mode=3',
  ])
    assert.equal(replayUrl(url), null)
  const history = desk.records()
  assert.equal(history.length, 2)
  const item = history.find((e) => e.id === id)
  assert.equal(item.status, 'awaiting_replay')
  assert.equal(item.cleared, 10)
  await assert.rejects(desk.dispatch('log', '../account.txt'))
  await assert.rejects(desk.dispatch('replay', history.find((e) => !e.replay).id))
  await desk.dispatch('replay', id)
  await desk.dispatch('log', id)
  assert.deepEqual(opened, [
    ['replay', item.replay],
    ['log', join(services.dir, id + '.jsonl')],
  ])
})
test('manual profile is pinned, preflight never plays and cancellation excludes concurrent starts', async () => {
  const { services, opened, launched } = setup()
  const desk = new Desk({
    ...services,
    check: (name, signal) =>
      new Promise((resolve) => {
        assert.equal(name, 'offline')
        signal.addEventListener('abort', () => resolve(true))
      }),
  })
  await assert.rejects(desk.dispatch('verify'))
  await assert.rejects(desk.dispatch('check'))
  await desk.dispatch('profile', 'offline')
  await desk.dispatch('verify', 'https://untrusted.example/')
  assert.deepEqual(opened, [['verify', 'offline']])
  for (const action of ['stop', 'close']) {
    const pending = desk.dispatch('check')
    assert(desk.active)
    for (const other of ['login', 'verify', 'check', 'start'])
      await assert.rejects(desk.dispatch(other, options))
    desk[action]()
    await assert.rejects(pending, /取消檢查/)
    assert(!desk.active)
  }
  assert.equal(launched.length, 0)
  assert.equal(desk.records().length, 2)
})
test('a profile stop before start differs from a zero-key attempt after start', () => {
  const { services } = setup()
  const desk = new Desk(services)
  for (const entered of [false, true]) {
    const id = randomUUID()
    const events = [
      { event: 'session', offline: false, id },
      { event: 'profile', status: 'challenge' },
      ...(entered ? [{ event: 'start' }] : []),
      { event: 'stop', reason: 'test' },
    ]
    writeFileSync(join(services.dir, id + '.jsonl'), events.map((e) => JSON.stringify(e)).join('\n'))
    assert.equal(desk.records().find((e) => e.id === id).status, entered ? 'stop' : 'preflight')
  }
})
test('a review is displayed only for the exact unchanged log and replay', () => {
  const { services, id } = setup(),
    desk = new Desk(services)
  const file = join(services.dir, id + '.jsonl')
  const entry = () => desk.records().find((e) => e.id === id)
  const record = {
    logSha256: createHash('sha256').update(readFileSync(file)).digest('hex'),
    replay: entry().replay,
    remaining: 0,
    locked: 21,
    pps: 1.19,
    time: '0:18.000',
  }
  const receipt = (r) => writeFileSync(file + '.review.json', JSON.stringify(r))
  receipt({ ...record, replay: 'https://jstris.jezevec10.com/replay/456' })
  assert(!entry().review)
  receipt(record)
  assert.equal(entry().review.locked, 21)
  assert.equal(entry().locked, 20)
  appendFileSync(file, '\n')
  assert(!entry().review)
})
test('a finished log is read once, and again only when it, its side files or the reader change', () => {
  const { services, id } = setup()
  const file = join(services.dir, id + '.jsonl'),
    saved = join(services.dir, 'summaries.json')
  const rows = () => JSON.stringify(new Desk(services).records())
  const first = rows()
  // Mark the stored summary, so that a reused one can be told from a new reading.
  const mark = (change = () => {}) => {
    const x = JSON.parse(readFileSync(saved, 'utf8'))
    x.logs[id].row.reason = 'stored'
    change(x)
    writeFileSync(saved, JSON.stringify(x))
  }
  const reused = () => new Desk(services).records().find((e) => e.id === id).reason === 'stored'
  assert.equal(rows(), first)
  mark()
  assert(reused())
  assert(reused())
  for (const change of [
    () => appendFileSync(file, '\n'),
    () => utimesSync(file, 1, 1),
    () => writeFileSync(file + '.wait.json', '{}'),
    () => writeFileSync(file + '.review.json', '{}'),
    () => mark((x) => (x.reader = 'older')),
    () => mark((x) => (x.logs[id].row.id = randomUUID())),
    () => writeFileSync(saved, '{"reader":'),
    () => rmSync(saved),
  ]) {
    mark()
    change()
    assert(!reused())
    assert.equal(rows(), first)
  }
  rmSync(file)
  assert(!new Desk(services).records().some((e) => e.id === id))
  assert(!readFileSync(saved, 'utf8').includes(id))
})
test('a long history opens with its newest records and draws the rest on scrolling', async () => {
  const { services } = setup()
  const ids = Array.from({ length: 450 }, (_, i) => {
    const id = randomUUID(),
      at = new Date(Date.UTC(2026, 1, 1, 0, i)).toISOString()
    writeFileSync(
      join(services.dir, id + '.jsonl'),
      JSON.stringify({ event: 'session', id, at, offline: false, strategy: i % 2 ? 'wide' : 'flux', pps: 4 }) + '\n',
    )
    return id
  }).reverse()
  const app = await launcher({ headless: true, services })
  try {
    const { page } = app,
      rows = page.locator('#list tr')
    assert.equal(await page.innerText('#count'), '452 筆')
    assert.equal(await rows.count(), 200)
    for (const n of [400, 452]) {
      await rows.last().scrollIntoViewIfNeeded()
      await page.waitForFunction((n) => document.querySelectorAll('#list tr').length === n, n)
    }
    const top = await page.evaluate(() => scrollY)
    await page.evaluate((record) => window.receive({ event: 'saved', record, stats }), {
      ...app.desk.history.get(ids[0]),
      id: randomUUID(),
    })
    assert.equal(await page.innerText('#count'), '453 筆')
    assert((await rows.count()) >= 452)
    assert(Math.abs((await page.evaluate(() => scrollY)) - top) < 200)
    await page.selectOption('#scope', 'wide')
    assert.equal(await page.innerText('#count'), '226 筆')
    assert.equal(await rows.count(), 226)
  } finally {
    await app.ctx.close()
    await app.desk.close()
  }
})
test('offline Chrome launcher: configure, filter, open, live stats, emergency and disarm', async () => {
  const { services, opened, commands, launched } = setup()
  let checks = 0
  services.check = async (name, signal, notify) => {
    assert.equal(name, 'offline')
    if (++checks === 1) throw Error('Cloudflare 驗證未通過。請按「人工驗證」。')
    if (checks === 2) {
      notify({ status: 'challenge', reason: '等待網站驗證' })
      await new Promise((resolve) => signal.addEventListener('abort', resolve))
    }
    return true
  }
  const { ctx, page, desk } = await launcher({ headless: !process.env.DIGKIWI_WINDOW_TEST, services })
  try {
    page.setDefaultTimeout(5000)
    assert.equal(await page.evaluate(() => navigator.onLine), false)
    assert(await page.isDisabled('#start'))
    assert.equal(await page.locator('#list tr').count(), 2)
    await page.click('#login')
    await page.fill('#name', 'offline')
    await page.click('#save')
    await page.waitForFunction(() => document.getElementById('profile').textContent === 'offline')
    await page.selectOption('#filter', 'replay')
    assert.equal(await page.locator('#list tr').count(), 1)
    await page.getByText('逐手日誌', { exact: true }).click()
    await page.waitForSelector('#detail[open]')
    assert.match(await page.innerText('#turnText'), /J O Z I T/)
    assert.equal(await page.inputValue('#link'), 'https://jstris.jezevec10.com/replay/123')
    await page.click('#dismiss')
    await page.click('.play')
    await page.waitForFunction(() => document.getElementById('message').textContent.includes('回放視窗'))
    assert.equal(opened.length, 1)
    await page.selectOption('#mode', 'batch')
    assert(!(await page.isChecked('#bound')))
    assert(await page.isVisible('#attempts'))
    await page.focus('#attempts')
    await page.keyboard.press('Enter')
    assert.equal(launched.length, 0)
    await page.fill('#attempts', '1')
    assert(await page.isDisabled('#start'))
    await page.selectOption('#mode', 'goal')
    assert(await page.isEnabled('#start'))
    await page.selectOption('#mode', 'time')
    assert(await page.isVisible('#minutes'))
    await page.check('#stopGoal')
    await page.fill('#target', '168')
    assert.equal(await page.locator('[data-s][aria-pressed=true]').innerText(), 'V2 Wide 48 Net')
    for (const name of ['wide_v2', 'wide_v2_48', 'wide_v2_48_net', 'wide_v2_48_trial', 'wide_v2_48_luck', 'convert']) {
      await page.click('[data-s=' + name + ']')
      assert.equal(await page.locator('[data-s][aria-pressed=true]').getAttribute('data-s'), name)
      assert.equal(await page.locator('#scope option[value=' + name + ']').count(), 1)
      assert.match(await page.innerText('#note'), /尚待實機完賽驗收/)
    }
    await page.click('[data-s=wide]')
    await page.click('[data-s=pivot]')
    assert.equal(await page.locator('[data-s]').count(), 12)
    await page.uncheck('#stopGoal')
    await page.selectOption('#mode', 'single')
    await page.click('#verify')
    await page.waitForFunction(() =>
      document.querySelector('#message').textContent.includes('Hidden account'),
    )
    assert.deepEqual(opened.at(-1), ['verify', 'offline'])
    assert(await page.isEnabled('#start'))
    await page.click('#check')
    await page.waitForFunction(() =>
      document.querySelector('#message').textContent.includes('Cloudflare'),
    )
    await page.click('#check')
    await page.waitForFunction(() => document.querySelector('#state').textContent === '網站驗證')
    assert(await page.isDisabled('#verify'))
    assert.equal(await page.innerText('#stop'), '取消檢查')
    await page.keyboard.press('Escape')
    await page.waitForFunction(() => document.querySelector('#message').textContent.includes('取消檢查'))
    await page.click('#check')
    await page.waitForFunction(() => document.querySelector('#state').textContent === '帳號已核對')
    assert(await page.isEnabled('#start'))
    assert.equal(launched.length, 0)
    await page.click('[data-s=kite]')
    await page.fill('#pps', '1.75')
    await page.check('#bound')
    await page.fill('#limit', '165')
    assert(await page.isEnabled('#start'))
    await page.click('#start')
    await page.waitForSelector('#stop')
    assert.deepEqual(launched[0].args, [
      '--one-confirmed-game',
      '--strategy',
      'kite',
      '--pps',
      '1.75',
      '--bound',
      '165',
    ])
    const child = launched[0].child
    child.emit('message', { event: 'opening' })
    child.emit('message', { event: 'decision', decision_ms: 12.345 })
    child.emit('message', { event: 'lock', remaining: 37, locked: 124, keys: 576, pps: 1.214 })
    await page.waitForFunction(() => document.querySelector('#cleared').textContent === '63')
    assert.equal(await page.innerText('#latency'), '12.3')
    assert.equal(await page.innerText('#rate'), '1.21')
    assert.equal(await page.innerText('#keys'), '576')
    assert(await page.isDisabled('#folder'))
    if (process.env.DIGKIWI_PREVIEW) {
      await page.waitForFunction(
        () =>
          document.querySelector('#bar').offsetWidth >
          0.61 * document.querySelector('.meter').offsetWidth,
      )
      await page.screenshot({ path: process.env.DIGKIWI_PREVIEW })
    }
    await page.keyboard.press('Escape')
    await page.waitForFunction(() => document.querySelector('#stop').disabled)
    assert.deepEqual(commands, ['stop'])
    child.emit('message', { event: 'stop', reason: 'emergency stop' })
    child.emit('exit', 1)
    await page.waitForSelector('#start')
    assert(await page.isEnabled('#start'))
    assert(!desk.active)
    assert.equal(launched.length, 1)
    await page.selectOption('#mode', 'batch')
    await page.fill('#attempts', '3')
    await page.check('#bound')
    assert(await page.isDisabled('#giveUp'), 'only for players with the learned scores')
    await page.click('[data-s=wide_v2_48_net]')
    assert(await page.isEnabled('#giveUp'))
    for (const n of ['149', '181']) {
      await page.fill('#limit', n)
      assert(await page.isDisabled('#giveUp'))
    }
    await page.fill('#limit', '161')
    await page.check('#giveUp')
    await page.click('#start')
    await page.waitForSelector('#stop')
    assert.deepEqual(launched[1].args.slice(0, 2), ['--attempts', '3'])
    assert(launched[1].args.includes('--reload-once'))
    assert(launched[1].args.includes('--give-up'))
    launched[1].child.emit('message', { event: 'session', index: 2, attempts: 3 })
    await page.waitForFunction(() => document.getElementById('attempt').textContent === '2 / 3 局')
    if (process.env.DIGKIWI_BATCH_PREVIEW)
      await page.screenshot({ path: process.env.DIGKIWI_BATCH_PREVIEW, fullPage: true })
    assert.equal(await page.innerText('#locked'), '0')
    launched[1].child.emit('message', { event: 'game', status: 'bound', remaining: 12, attempts: 3 })
    launched[1].child.emit('exit', 0)
    await page.waitForSelector('#start')
    for (const width of [920, 720, 390]) {
      await page.setViewportSize({ width, height: 610 })
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    }
  } finally {
    await ctx.close()
  }
})
