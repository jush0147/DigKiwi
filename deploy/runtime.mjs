import { mkdirSync, openSync, closeSync } from 'node:fs'
import { homedir } from 'node:os'
import { isAbsolute, join } from 'node:path'
import assert from 'node:assert/strict'
import { strategies } from './engine.mjs'
import { Pace } from './safety.mjs'
// The dedicated Chrome profile and the entry ledger, outside the checkout.
export function dataDir() {
  const { LOCALAPPDATA, XDG_DATA_HOME: xdg } = process.env
  if (process.platform === 'win32') {
    assert(LOCALAPPDATA)
    return join(LOCALAPPDATA, 'DigKiwi')
  }
  assert(process.platform === 'linux', '只支援 Windows 與 Linux。')
  // A relative path must be ignored, says the XDG base directory specification.
  return join(xdg && isAbsolute(xdg) ? xdg : join(homedir(), '.local', 'share'), 'DigKiwi')
}
export const logDir = join(import.meta.dirname, 'local')
export const sessionName = /^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/
export function openLog(dir, id) {
  assert(sessionName.test(id), 'invalid session id')
  mkdirSync(dir, { recursive: true })
  return openSync(join(dir, id + '.jsonl'), 'wx')
}
export function closeLog(fd, release, end, complete) {
  try {
    release?.(end, complete)
  } finally {
    closeSync(fd)
  }
}
export function configuration({ strategy, pps, bound }) {
  assert(strategies.includes(strategy), 'unknown strategy')
  new Pace(pps, 0)
  assert(bound === null || (Number.isInteger(bound) && bound >= 1 && bound <= 65535), 'invalid Bound')
  return { strategy, pps, bound }
}
export const validAccount = (s) => typeof s === 'string' && /^[a-zA-Z0-9_-]{1,32}$/.test(s)
export const origin = 'https://jstris.jezevec10.com'
export const replayUrl = (s) =>
  typeof s === 'string' && /^https:\/\/jstris\.jezevec10\.com\/replay\/[0-9]{1,15}\/?$/.test(s)
    ? s
    : null
