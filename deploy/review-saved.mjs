// Playback only. No live navigation. Never write to an original session log.
import { readFileSync, writeFileSync, existsSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { join } from 'node:path'
import assert from 'node:assert/strict'
import { Desk } from './desk.mjs'
import { logDir, replayUrl, sessionName } from './runtime.mjs'
import { dedicated, account } from './browser.mjs'
const [id, ...extra] = process.argv.slice(2)
assert(sessionName.test(id) && !extra.length, 'Usage: node deploy/review-saved.mjs <session UUID>')
const records = new Desk()
  .records()
  .filter(
    (s) =>
      s.id === id &&
      ['awaiting_replay', 'finish'].includes(s.status) &&
      !s.review &&
      replayUrl(s.replay),
  )
assert(records.length === 1, 'Expected one saved finish or pending result with a new official Replay')
const { context, page } = await dedicated()
try {
  for (const s of records) {
    const source = join(logDir, s.id + '.jsonl'),
      dest = source + '.review.json'
    assert(!existsSync(dest))
    const hash = createHash('sha256').update(readFileSync(source)).digest('hex')
    await page.goto(s.replay, { waitUntil: 'load' })
    assert(page.url() === s.replay)
    const play = page.locator('#pause')
    await play.waitFor({ timeout: 15000 })
    await page.waitForFunction(
      () =>
        !document.querySelector('#pause')?.disabled ||
        document.querySelector('#load')?.checkVisibility(),
      null,
      { timeout: 15000 },
    )
    await page.waitForTimeout(1200)
    console.log({
      record: s.locked,
      load: await page.locator('#load').isVisible(),
      ready: await play.isEnabled(),
    })
    if ((await play.isDisabled()) && (await page.locator('#load').isVisible()))
      await page.locator('#load').click()
    await page
      .waitForFunction(() => document.querySelector('#pause')?.disabled === false, null, {
        timeout: 15000,
      })
      .catch(async (e) => {
        console.log(
          'playback unavailable',
          await page
            .locator('#stage')
            .innerText()
            .then((s) => s.replaceAll(account, '[profile]').slice(0, 120)),
        )
        throw e
      })
    const profile = await page.evaluate(
      (name) =>
        [...document.querySelectorAll('a[href="/u/' + name + '"]')].some(
          (a) => a.checkVisibility() && !a.closest('nav,footer') && a.innerText.trim() === name,
        ),
      account,
    )
    assert(profile, 'Replay owner not confirmed')
    assert(
      /100\s*lines remaining/i.test(await page.locator('#sprintInfo').innerText()),
      'opening missing',
    )
    await page.locator('#speed').selectOption({ label: '10.0x' })
    if ((await play.innerText()).trim() === 'Play') await play.click()
    await page.waitForFunction(
      () => /^\s*0\s*lines remaining/i.test(document.getElementById('sprintInfo')?.innerText),
      null,
      { timeout: 35000 },
    )
    await page.waitForTimeout(550)
    const info = await page.locator('#statTable').innerText()
    const pick = (key) =>
      info
        .split('\n')
        .map((x) => x.trim().split(/\s+/))
        .find((a) => a[0] === key)?.[1]
    const locked = Number(pick('#')),
      pps = Number(pick('PPS')),
      time = pick('Time')
    console.log({ logged: s.locked, official: locked, pps, time })
    assert(
      page.url() === s.replay &&
        locked === s.locked + Number(s.status === 'awaiting_replay') &&
        pps > 0 &&
        pps <= s.cap &&
        time,
    )
    writeFileSync(
      dest,
      JSON.stringify(
        {
          logSha256: hash,
          replay: s.replay,
          locked,
          pps,
          time,
          remaining: 0,
          checkedAt: new Date().toISOString(),
          source: 'visible replay stats',
        },
        null,
        2,
      ) + '\n',
      { flag: 'wx', flush: true },
    )
  }
} finally {
  await context.close()
}
