// OFFLINE ONLY. Openings and piece counts from the published rows of 2aacb765, games_15000.csv.gz.
// Keys and digests as of dc76dfb6 (#128), which settles ties in the last rows otherwise: five of these games
// end on other equal landings, with the same number of pieces.
// Only the simulator receives an opening identifier. Never import this in live play.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { binary, observation, player } from './engine.mjs'
import { plan, predict } from './physics.mjs'

export const pairedOpening = '8927141098130747419'
export const examples = [
  // policy, simulator opening, pieces, inputs, digs at lock 161, FNV path digest
  ['wide', '13561664937333871548', 165, 769, 97, '51e41f0025b68a5d'],
  ['wide_v2', '13561664937333871548', 165, 769, 97, '51e41f0025b68a5d'],
  ['wide', pairedOpening, 172, 795, 94, '223f8373235130c6'],
  ['wide_v2', pairedOpening, 172, 799, 94, '230b7bfe81a79fa9'],
  ['convert', pairedOpening, 167, 756, 97, 'd05a76792a388002'],
  ['convert', '16635777308647422653', 167, 781, 95, '3c404994e5b0f88f'],
  ['convert', '736921201940953599', 167, 783, 95, '029862ed7cd46182'],
  ['wide_v2', '3674775034044664793', 184, 840, 85, 'e9ae2961534ea05f'],
  // From the simulator, not from the published table.
  ['wide_v2_48', pairedOpening, 183, 842, 87, 'c6b5d1c3a95671e9'],
  ['wide_v2_48_net', pairedOpening, 180, 814, 87, '36e5c179d8bdf3e0'],
  ['wide_v2_48_trial', pairedOpening, 173, 798, 92, 'ebc874158a3ab0e6'],
]

// Same key encoding and per-turn newline as paired_eval_3p.rs.
const codes = { Left: 'L', Right: 'R', CW: 'C', CCW: 'W', Rot180: '2', SD: 'S', HD: 'H', Hold: 'O' }
export function pathHash(turns) {
  let h = 0xcbf29ce484222325n
  for (const {
    decision: { inputs },
  } of turns) {
    assert(inputs.length <= 31)
    for (const key of [...inputs, '\n']) {
      const code = key === '\n' ? key : codes[key]
      assert(code)
      h = BigInt.asUintN(64, (h ^ BigInt(code.charCodeAt(0))) * 0x100000001b3n)
    }
  }
  return h.toString(16).padStart(16, '0')
}

export function pairedTrace(strategy, seed = pairedOpening) {
  const row = examples.find((r) => r[0] === strategy && r[1] === seed)
  assert(row, 'missing paired reference')
  const [, , pieces, keys, digs, digest] = row
  const turns = execFileSync(binary('play'), [...player(strategy), '--seed', seed, '--trace'], {
    windowsHide: true,
    encoding: 'utf8',
    maxBuffer: 4 * 1024 * 1024,
  })
    .trim()
    .split(/\r?\n/)
    .map(JSON.parse)
  const end = turns.pop()
  assert.deepEqual(end, {
    bound: null,
    limit: null,
    source: 'reject',
    seed,
    strategy: player(strategy)[1],
    status: 'finish',
    cleared: 100,
    pieces,
  })
  assert.equal(turns.length, pieces)
  assert.equal(
    turns.reduce((n, t) => n + t.decision.inputs.length, 0),
    keys,
  )
  assert.equal(100 - turns[161].observation.remaining, digs)
  assert.equal(pathHash(turns), digest)
  for (const [i, { observation: o, decision: d }] of turns.entries()) {
    assert.equal(o.locked, i)
    const predicted = predict(observation(o), plan(o, d))
    assert.equal(predicted.remaining, turns[i + 1]?.observation.remaining ?? 0)
  }
  return turns
}
