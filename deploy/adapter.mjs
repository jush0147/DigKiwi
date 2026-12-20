import { parseArgs } from 'node:util'
import { createInterface } from 'node:readline'
import { mkdirSync, openSync, writeSync, closeSync, readFileSync } from 'node:fs'
import { createHash, randomUUID } from 'node:crypto'
import { join } from 'node:path'
import { engine, binary, defaultStrategy, strategies } from './engine.mjs'
import { info } from './protocol.mjs'
import { Session } from './session.mjs'

const { values: v } = parseArgs({
  options: {
    strategy: { type: 'string', default: defaultStrategy },
    pps: { type: 'string', default: '2' },
    bound: { type: 'string' },
    stdio: { type: 'boolean' },
    help: { type: 'boolean' },
  },
})
if (v.help || !v.stdio) {
  console.error(
    `Offline only: node deploy/adapter.mjs --stdio [--strategy ${strategies.join('|')}] [--pps 2] [--bound 161]`,
  )
  process.exit(0)
}
const strategy = v.strategy,
  pps = Number(v.pps),
  bound = v.bound === undefined ? null : Number(v.bound)
if (
  !strategies.includes(strategy) ||
  !Number.isFinite(pps) ||
  pps < 0.25 ||
  pps > 4 ||
  (bound !== null && (!Number.isInteger(bound) || bound < 1 || bound > 65535))
)
  throw Error('Invalid strategy, PPS or Bound')
const dir = join(import.meta.dirname, 'local')
mkdirSync(dir, { recursive: true })
const id = randomUUID()
const path = join(dir, id + '.jsonl')
const fd = openSync(path, 'wx')
const start = performance.now()
function log(event, fields) {
  const ms = Number((performance.now() - start).toFixed(3))
  writeSync(fd, JSON.stringify({ event, ms, ...fields }) + '\n')
  if (event === 'spawn') {
    const { locked, remaining } = fields.actual
    console.error(
      strategy,
      '|',
      locked,
      'pcs |',
      100 - remaining,
      '/ 100 |',
      ((locked * 1000) / Math.max(1, ms)).toFixed(2),
      'pps',
    )
  } else if (event === 'closed') console.error('Stopped:', fields.reason)
}
console.error('OFFLINE • No Jstris connection • Ctrl+C stops • Log', path)
log('session', {
  id,
  at: new Date().toISOString(),
  offline: true,
  strategy,
  pps,
  bound,
  decide_sha256: createHash('sha256')
    .update(readFileSync(binary('decide')))
    .digest('hex'),
})
const bot = engine(strategy, bound)
const session = new Session(bot, { pps, bound, log })
const lines = createInterface({ input: process.stdin, crlfDelay: Infinity })
const send = (value) => process.stdout.write(JSON.stringify(value) + '\n')
let timer,
  finished = false
function end(reason, code = 0) {
  if (finished) return
  finished = true
  clearTimeout(timer)
  session.close(reason)
  lines.close()
  process.stdin.pause()
  closeSync(fd)
  process.exitCode = code
}
function fail() {
  if (!finished) {
    // Never echo an unvalidated payload or an exception containing it.
    send({ type: 'error', reason: 'invalid_or_stale_session' })
    end('invalid or stale session', 1)
  }
}
function watchdog() {
  clearTimeout(timer)
  timer = setTimeout(fail, 15000)
}
process.on('SIGINT', () => end('emergency stop', 130))
process.on('SIGTERM', () => end('terminated', 143))
process.stdout.on('error', () => end('output lost', 1))
lines.on('close', () => {
  if (!finished) end('host disconnected', 1)
})
lines.on('line', async (line) => {
  if (finished) return
  try {
    if (Buffer.byteLength(line) > 8192) throw Error('line length')
    const m = JSON.parse(line)
    watchdog()
    const reply = await session.receive(m)
    if (finished) return
    if (reply) send(reply)
    else if (!session.done) send({ type: 'ack', for: m.type, turn: m.turn })
    if (session.done) end('complete')
  } catch {
    fail()
  }
})
watchdog()
send(info)
