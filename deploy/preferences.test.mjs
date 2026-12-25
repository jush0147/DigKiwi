import test from 'node:test'
import assert from 'node:assert/strict'
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { tmpdir } from 'node:os'
import { preferences, defaults } from './preferences.mjs'
import { launcher } from './launcher.mjs'

const temp = () => mkdtempSync(join(tmpdir(), 'DigKiwi-options-'))
test('settings reject invalid values and never persist launch authority or account data', () => {
  const dir = temp()
  const file = join(dir, 'preferences.json')
  writeFileSync(file, '{')
  assert.deepEqual(preferences(dir), defaults)
  for (const change of [{ pps: 4.01 }, { strategy: 'unknown' }, { mode: 'start' }, { bound: 1 },
    { attempts: 1 }, { restartRate: 13 }, { finishRate: 0 }, { minutes: -1 }]) {
    assert.throws(() => preferences(dir, { ...defaults, ...change }))
  }
  // Settings from before the give-up option are kept, with the option off.
  const { giveUp, ...old } = { ...defaults, pps: 3.5, limit: 159 }
  writeFileSync(file, JSON.stringify(old))
  assert.deepEqual(preferences(dir), { ...old, giveUp: false })
  preferences(dir, { ...defaults, confirmed: true, account: 'offline' })
  assert.deepEqual(JSON.parse(readFileSync(file)), defaults)
})

test('launcher remembers edits across restarts without starting a game and persists reset', async () => {
  const dir = temp()
  writeFileSync(join(dir, 'account.txt'), 'offline')
  const open = () => launcher({ headless: true, services: { dir, launch: () => assert.fail('game') } })
  const custom = { strategy: 'convert', pps: 3.65, bound: true, limit: 166, giveUp: false, mode: 'time',
    attempts: 17, minutes: 42, stopGoal: true, target: 165, reloadOnce: false,
    restartRate: 5, finishRate: 3, frequency: true, scope: 'wide_v2', filter: 'snapshots' }
  for (let i = 0; i < 3; i++) {
    const { page: p, ctx } = await open()
    try {
      const values = i === 1 ? custom : defaults
      assert.equal(await p.inputValue('#slider'), String(values.pps))
      assert.equal(await p.locator('[data-s][aria-pressed=true]').getAttribute('data-s'), values.strategy)
      for (const [key, value] of Object.entries(values)) {
        if (key === 'strategy') continue
        const actual = await p.locator('#'+key).evaluate(el =>
          el.tagName === 'DETAILS' ? el.open : el.type === 'checkbox' ? el.checked : el.value)
        assert.equal(String(actual), String(value), key)
      }
      assert.equal(await p.isVisible('#stop'), false)
      if (!i) {
        await p.click('[data-s=convert]')
        await p.fill('#pps', '3.65')
        await p.check('#bound')
        await p.fill('#limit', '166')
        await p.selectOption('#mode', 'batch')
        await p.fill('#attempts', '17')
        await p.selectOption('#mode', 'time')
        await p.fill('#minutes', '42')
        await p.check('#stopGoal')
        await p.fill('#target', '165')
        await p.uncheck('#reloadOnce')
        await p.click('#frequency summary')
        await p.fill('#restartRate','5')
        await p.fill('#finishRate','3')
        await p.selectOption('#scope','wide_v2')
        await p.selectOption('#filter','snapshots')
        await p.waitForFunction(() => document.querySelector('#savedSettings').textContent === '已儲存')
        assert.deepEqual(preferences(dir), custom)
      } else if (i === 1) {
        await p.click('#resetSettings')
        await p.waitForFunction(() => document.querySelector('#savedSettings').textContent === '已恢復')
        assert.deepEqual(preferences(dir), defaults)
        assert.equal(readFileSync(join(dir, 'account.txt'),'utf8'), 'offline')
      }
    } finally {
      await ctx.close()
    }
  }
})
