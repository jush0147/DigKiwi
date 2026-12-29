import { randomUUID } from 'node:crypto'
import { readFileSync, renameSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { defaultStrategy, strategies } from './engine.mjs'

export const defaults = Object.freeze({
  strategy: defaultStrategy, pps: 4, bound: false, limit: 161, giveUp: false,
  mode: 'single', attempts: 5, minutes: 30, stopGoal: false, target: 170,
  reloadOnce: true, restartRate: 6, finishRate: 6, frequency: false,
  scope: 'all', filter: 'all',
})

const integer = (min, max = Number.MAX_SAFE_INTEGER) =>
  n => Number.isSafeInteger(n) && n >= min && n <= max
const validators = {
  strategy: s => strategies.includes(s),
  pps: n => typeof n === 'number' && n >= 0.25 && n <= 4 && +n.toFixed(2) === n,
  limit: integer(1, 65535),
  mode: s => ['single', 'batch', 'time', 'goal'].includes(s),
  attempts: integer(2),
  minutes: integer(1, Math.floor(Number.MAX_SAFE_INTEGER / 60000)),
  target: integer(100, 65535),
  restartRate: integer(1, 12),
  finishRate: integer(1, 12),
  scope: s => s === 'all' || strategies.includes(s),
  filter: s => ['all','replay','snapshots','finish','bound','operation','topout','stop'].includes(s),
}

function checked(data) {
  const clean = {}
  for (const key of Object.keys(defaults)) {
    // Settings saved before this option existed stay valid.
    const value = key === 'giveUp' && data && !Object.hasOwn(data, key) ? false : data?.[key]
    if (!(validators[key]?.(value) ?? (typeof value === 'boolean'))) throw Error('無效的控制台設定')
    clean[key] = value
  }
  return clean
}

export function preferences(dir, settings) {
  const file = join(dir, 'preferences.json')
  if (settings === undefined) {
    try {
      return checked(JSON.parse(readFileSync(file, 'utf8')))
    } catch {
      return defaults
    }
  }
  const clean = checked(settings)
  const temp = file + '.' + randomUUID() + '.tmp'
  writeFileSync(temp, JSON.stringify(clean, null, 2) + '\n', { flag: 'wx' })
  renameSync(temp, file)
  return clean
}
