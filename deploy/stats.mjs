// Aggregation only. This file is never imported by the strategy process.
import {
  mkdirSync,
  readFileSync,
  writeFileSync,
  renameSync,
  existsSync,
  copyFileSync,
  constants,
} from 'node:fs'
import { join } from 'node:path'
import { createHash, randomUUID } from 'node:crypto'
import { strategies } from './engine.mjs'
import { sessionName, replayUrl } from './runtime.mjs'
export const thresholds = [161, 165, 170, 175]

function playedMs(row) {
  if (!row.review) return row.ms
  const match = /^(?:(\d+):)?(\d+(?:\.\d+)?)$/.exec(row.review.time)
  const seconds = match && Number(match[1] || 0) * 60 + Number(match[2])
  if (seconds > 0 && Math.abs(row.review.locked / seconds - row.review.pps) <= 0.01)
    return seconds * 1000
  return (row.review.locked * 1000) / row.review.pps
}

function prefer(row, n, best) {
  if (!best || n !== best.locked) return !best || n < best.locked
  if (Boolean(row.replay) !== Boolean(best.replay)) return Boolean(row.replay)
  const pps = row.review?.pps ?? row.pps ?? 0
  if (pps !== (best.pps ?? 0)) return pps > (best.pps ?? 0)
  return row.id < best.id
}

function totals(rows) {
  const s = {
    starts: 0,
    finishes: 0,
    bound: 0,
    combo: 0,
    slow: 0,
    topout: 0,
    operation: 0,
    pending: 0,
    stopped: 0,
    recovered: 0,
    best: null,
    histogram: {},
    hits: Object.fromEntries(thresholds.map((x) => [x, 0])),
    runtimeMs: 0,
    playingMs: 0,
    pieces: 0,
  }
  for (const row of rows) {
    if (!row.entered) continue
    s.starts++
    const n = row.review?.locked ?? row.locked
    const ms = playedMs(row)
    s.runtimeMs += Math.max(0, row.runMs ?? 0)
    s.recovered += row.recoveries ?? 0
    if (ms > 0 && n > 0) {
      s.pieces += n
      s.playingMs += ms
    }
    if (row.review || (row.status === 'finish' && row.cleared === 100 && n >= 100)) {
      s.finishes++
      s.histogram[n] = (s.histogram[n] ?? 0) + 1
      for (const cut of thresholds) if (n <= cut) s.hits[cut]++
      if (prefer(row, n, s.best))
        s.best = {
          id: row.id,
          strategy: row.strategy,
          locked: n,
          pps: row.review?.pps ?? row.pps,
          time: row.review?.time ?? row.resultTime ?? null,
          at: row.at,
          replay: replayUrl(row.replay),
        }
    } else if (row.status === 'bound') {
      s.bound++
      if (row.combo) s.combo++
      if (row.slow) s.slow++
    } else if (['topout', 'operation'].includes(row.status)) s[row.status]++
    else if (row.status === 'awaiting_replay') s.pending++
    else s.stopped++
  }
  const hours = s.runtimeMs / 3600000
  s.startsPerHour = hours ? s.starts / hours : 0
  s.finishesPerHour = hours ? s.finishes / hours : 0
  s.pps = s.playingMs ? (s.pieces * 1000) / s.playingMs : 0
  return s
}
export function statistics(rows) {
  const valid = rows.filter((r) => strategies.includes(r.strategy))
  return Object.fromEntries(
    ['all', ...strategies].map((k) => [
      k,
      totals(k === 'all' ? valid : valid.filter((s) => s.strategy === k)),
    ]),
  )
}
function save(path, data) {
  const temp = path + '.' + randomUUID() + '.tmp'
  writeFileSync(temp, JSON.stringify(data, null, 2) + '\n', { flag: 'wx', flush: true })
  renameSync(temp, path)
}
export function archive(dir, rows) {
  const stats = statistics(rows)
  const folder = join(dir, 'best')
  mkdirSync(folder, { recursive: true })
  const best = {}
  for (const [key, s] of Object.entries(stats)) {
    const r = s.best
    if (!r || !sessionName.test(r.id)) continue
    const name = r.id + '.jsonl',
      source = join(dir, name),
      copy = join(folder, name)
    if (!existsSync(copy)) copyFileSync(source, copy, constants.COPYFILE_EXCL)
    const sha = (x) => createHash('sha256').update(readFileSync(x)).digest('hex')
    const logSha256 = sha(copy)
    if (sha(source) !== logSha256) throw Error('最佳紀錄與封存校驗不符。原檔已保留。')
    if (existsSync(source + '.review.json') && !existsSync(copy + '.review.json'))
      copyFileSync(source + '.review.json', copy + '.review.json', constants.COPYFILE_EXCL)
    best[key] = { ...r, logSha256, file: name }
  }
  save(join(folder, 'best.json'), best)
  save(join(dir, 'statistics.json'), stats)
  return stats
}
