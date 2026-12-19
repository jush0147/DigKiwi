// A lockstep offline host driving the actual JSON Lines executable.
import { createInterface } from 'node:readline'
import { spawn } from 'node:child_process'
import { parseArgs } from 'node:util'
import assert from 'node:assert/strict'
import { once } from 'node:events'
import { fixture } from './fixture.mjs'
import { rules, info } from './protocol.mjs'
import { defaultStrategy, strategies } from './engine.mjs'
const { values: v } = parseArgs({
  options: {
    strategy: { type: 'string', default: defaultStrategy },
    opening: { type: 'boolean' },
    bound: { type: 'string' },
    pps: { type: 'string', default: '2' },
  },
})
assert(strategies.includes(v.strategy))
assert(Number(v.pps) >= 0.25 && Number(v.pps) <= 4)
if (v.bound !== undefined) assert(Number.isInteger(+v.bound) && +v.bound > 0 && +v.bound <= 65535)
console.error('Preparing offline simulator transcript:', v.strategy)
const { turns, finish } = fixture(v.strategy, v.opening)
const args = ['adapter.mjs', '--stdio', '--strategy', v.strategy, '--pps', v.pps]
if (v.bound !== undefined) args.push('--bound', v.bound)
const child = spawn(process.execPath, args, {
  cwd: import.meta.dirname,
  stdio: ['pipe', 'pipe', 'inherit'],
  windowsHide: true,
})
const exited = once(child, 'exit')
const out = createInterface({ input: child.stdout })[Symbol.asyncIterator]()
async function exchange(msg) {
  if (msg) child.stdin.write(JSON.stringify(msg) + '\n')
  const r = await out.next()
  assert(!r.done, 'adapter closed early')
  const response = JSON.parse(r.value)
  assert.notEqual(response.type, 'error', 'desynchronization')
  return response
}
try {
  assert.deepEqual(await exchange(), info)
  assert.deepEqual(await exchange(rules), { type: 'ready' })
  let stopped = false,
    keys = 0
  for (const { frame, decision } of turns) {
    const turn = frame.turn
    assert.deepEqual(await exchange(frame), { type: 'ack', for: 'start', turn })
    const reply = await exchange({ type: 'suggest', turn })
    if (reply.reason === 'bound') {
      assert(v.bound && reply.upper < frame.remaining)
      console.log('Certified stop', turn, reply.upper)
      stopped = true
      break
    }
    assert.equal(reply.turn, turn)
    assert.deepEqual(reply.inputs, decision.inputs)
    keys += reply.inputs.length
    assert.deepEqual(
      await exchange({ type: 'play', turn, move: reply.moves[0], inputs: reply.inputs }),
      { type: 'ack', for: 'play', turn },
    )
  }
  if (!stopped && finish) {
    const result = await exchange(finish)
    assert.equal(result.status, 'finish')
    console.log(JSON.stringify({ offline: true, strategy: v.strategy, keys, ...result }))
  } else if (!stopped) child.stdin.write('{"type":"stop"}\n')
  const [code] = await exited
  assert.equal(code, 0)
} finally {
  child.kill()
}
