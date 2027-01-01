import { spawn } from 'node:child_process'
import { createInterface } from 'node:readline'
import { resolve } from 'node:path'
import { availableParallelism } from 'node:os'
import assert from 'node:assert/strict'

export const root = resolve(import.meta.dirname, '..')
export const binary = (name) =>
  resolve(root, 'target/release/digkiwi-' + name + (process.platform === 'win32' ? '.exe' : ''))
export const defaultStrategy = 'wide_v2_48_net'
export const strategies = [defaultStrategy, 'wide_v2_48_trial', 'wide_v2_48_luck', 'wide_v2_48', 'wide_v2', 'convert', 'flux', 'kite', 'tilt', 'wide', 'pivot', 'bc4']
// V2 Wide with four times as many sampled futures, and the same with the learned board score of study #113 on top.
// Threads change the time, never a move. Two are left for the browser and the console.
// Net spreads its futures evenly (#400), likes to fill the garbage up before it digs (#410), tries its best locks out in the
// cheap way of #411 and looks four times as wide over the last twelve rows (#416). No clock: a lock may take half a second.
// Luck (#285) tries them out as well, but starts no more trials after 40 ms, since games an hour count for a record. Once a game
// is expected to end within 177 pieces it thinks for up to 2.5 s a lock.
const threads = Math.min(8, Math.max(1, availableParallelism() - 2))
export const player = (strategy) =>
  strategy.startsWith('wide_v2_48')
    ? [
        '--strategy', 'wide_v2', '--samples', '4', '--threads', String(threads),
        ...(strategy === 'wide_v2_48' ? [] : strategy === 'wide_v2_48_luck' ? ['--leaf'] : ['--even', '--leaf']),
        ...(strategy === 'wide_v2_48_net' ? ['--fill', '--steady', '0', '--end-width', '4'] : []),
        ...(strategy === 'wide_v2_48_trial' ? ['--trial-wide'] : []),
        ...(strategy === 'wide_v2_48_luck' ? ['--patience', '177:2500', '--steady', '40'] : []),
      ]
    : ['--strategy', strategy]
const piece = (v) => typeof v === 'string' && /^[IJLOSTZ]$/.test(v)
const int = (v, max, min = 0) => Number.isInteger(v) && v >= min && v <= max
export function observation(o) {
  assert.deepEqual(Object.keys(o).sort(), [
    'current',
    'garbage_rows',
    'hold',
    'locked',
    'next',
    'remaining',
    'rows',
  ])
  const { current, hold, next, locked, remaining, garbage_rows: g, rows } = o
  assert(piece(current) && (hold === null || piece(hold)))
  assert(Array.isArray(next) && next.length === 5 && [...next].every(piece), 'Next-5 only')
  assert(int(locked, 65535) && int(remaining, 100, 1) && int(g, Math.min(remaining, 9), 1))
  assert(Array.isArray(rows) && rows.length === 20 && [...rows].every((v) => int(v, 1022)))
  for (let i = 0; i < g; i++) {
    const gap = 1023 ^ rows[i]
    assert((gap & (gap - 1)) === 0 && rows[i] !== rows[i - 1], 'invalid garbage')
  }
  // Rebuild everything, including arrays. No host metadata, custom properties or toJSON.
  return { current, hold, next: [...next], locked, remaining, garbage_rows: g, rows: [...rows] }
}
// `leave`: locks a second, and the least seconds from one start to the next.
export function engine(strategy, bound = null, leave = null) {
  assert(strategies.includes(strategy) && (bound === null || int(bound, 65535, 1)))
  const args = player(strategy)
  if (bound !== null) args.push('--bound', String(bound))
  if (leave) args.push('--leave', `${leave.pps}:${leave.every}`)
  // No host environment, browser, simulator path or credentials in the child configuration.
  const env = process.platform === 'win32' ? { SystemRoot: process.env.SystemRoot } : {}
  const child = spawn(binary('decide'), args, {
    cwd: resolve(root, 'target/release'),
    env,
    windowsHide: true,
    stdio: ['pipe', 'pipe', 'inherit'],
  })
  let pending, fault
  function stop(e = new Error('engine stopped')) {
    fault ??= e
    if (pending) {
      clearTimeout(pending.timer)
      pending.reject(fault)
      pending = null
    }
    child.kill()
  }
  child.on('error', stop)
  child.stdin.on('error', stop)
  child.on('exit', (code) => stop(new Error('decide exit ' + code)))
  createInterface({ input: child.stdout }).on('line', (line) => {
    try {
      assert(pending, 'unexpected decision')
      const reply = JSON.parse(line)
      clearTimeout(pending.timer)
      pending.resolve(reply)
      pending = null
    } catch (e) {
      stop(e)
    }
  })
  return {
    stop,
    decide(o, ms = 30000) {
      if (fault) throw fault
      assert(!pending, 'concurrent decision')
      const line = JSON.stringify(observation(o)) + '\n'
      return new Promise((resolve, reject) => {
        pending = { resolve, reject, timer: setTimeout(() => stop(new Error('decision timeout')), ms) }
        child.stdin.write(line)
      })
    },
  }
}
