// Proposed host contract. No browser hooks, gameplay API calls, or simulator imports.
import assert from 'node:assert/strict'
import { observation } from './engine.mjs'
import { cells } from './physics.mjs'

export const profile = 'digkiwi-100l-v1'
export const info = {
  type: 'info',
  name: 'DigKiwi',
  version: '0.2.0',
  author: 'DigKiwi',
  features: [profile],
}
// A synthetic identifier. This build does not authenticate or authorize a live account.
export const rules = Object.freeze({
  type: 'rules',
  profile,
  account: 'offline-fixture',
  hidden: true,
  ranked: false,
  mode: 'cheese100',
})

export function exact(obj, fields) {
  assert(obj && typeof obj === 'object' && !Array.isArray(obj), 'object required')
  const names = Object.keys(obj)
  assert(
    names.length === fields.length && fields.every((k) => Object.hasOwn(obj, k)),
    'field allow-list',
  )
}

// The host emits exactly 20 visible rows. Full internal matrices are never accepted.
// Each garbage cell must be labelled G and form a contiguous prefix from the floor.
export function publicBoard(board) {
  assert(Array.isArray(board) && board.length === 20, 'visible rows only')
  const rows = []
  let garbage_rows = 0
  for (const line of board) {
    assert(Array.isArray(line) && line.length === 10, 'board width')
    let mask = 0,
      garbage = 0
    for (let x = 0; x < 10; x++) {
      const v = line[x]
      if (v === null) continue
      assert(typeof v === 'string' && /^[GILJOSTZ]$/.test(v), 'board cell')
      if (v === 'G') garbage++
      mask |= 1 << x
    }
    if (garbage) {
      assert(garbage === 9 && rows.length === garbage_rows, 'garbage geometry')
      garbage_rows++
    }
    assert(mask < 1023, 'uncleared row')
    rows.push(mask)
  }
  return { rows, garbage_rows }
}

export function startObservation(m) {
  exact(m, ['type', 'turn', 'remaining', 'queue', 'hold', 'board'])
  assert(m.type === 'start' && Array.isArray(m.queue) && m.queue.length === 6, 'current + five required')
  const { rows, garbage_rows } = publicBoard(m.board)
  return observation({
    current: m.queue[0],
    hold: m.hold,
    next: m.queue.slice(1),
    locked: m.turn,
    remaining: m.remaining,
    garbage_rows,
    rows,
  })
}

// Only remember already revealed draws. Never query a future piece or the host bag.
export class History {
  #count = 0
  #seen = new Set()
  #draw(piece) {
    if (this.#count % 7 === 0) this.#seen.clear()
    assert(!this.#seen.has(piece), 'duplicate in visible seven-bag history')
    this.#seen.add(piece)
    this.#count++
  }
  accept(o, previous) {
    const queue = [o.current, ...o.next]
    if (!previous) {
      assert(
        o.locked === 0 &&
          o.remaining === 100 &&
          o.garbage_rows === 9 &&
          o.hold === null &&
          o.rows.slice(9).every((m) => m === 0),
        'invalid initial spawn',
      )
      assert(!['SZ', 'ZS'].includes(queue.slice(0, 2).join('')), 'unexpected opening pair')
      queue.forEach((p) => this.#draw(p))
    } else {
      const { expected, remaining, garbage_rows, locked, hold, known } = previous
      assert(
        o.locked === locked && o.remaining === remaining && o.garbage_rows === garbage_rows,
        'counter drift',
      )
      assert(o.hold === hold && known.every((p, i) => queue[i] === p), 'Hold or preview drift')
      assert(
        expected.every((m, i) => m === null || o.rows[i] === m),
        'board drift',
      )
      for (const p of queue.slice(known.length)) this.#draw(p)
    }
    assert(this.#count === o.locked + 6 + Number(o.hold !== null), 'draw count drift')
  }
}

// Convert the actual occupied cells to a TBP true rotation centre, including the
// symmetric equivalents used by Jstris bots. No spin bonus is requested.
export function tbpMove(landing) {
  const type = landing.piece,
    points = cells(landing)
  const left = Math.min(...points.map((p) => p[1])),
    bottom = Math.min(...points.map((p) => p[0]))
  let x = landing.x + 1,
    y = landing.y + 1,
    r = landing.r
  if (type === 'O') {
    r = 0
    x = left
    y = bottom
  }
  if ('ISZ'.includes(type)) {
    r = r % 2 ? 3 : 0
    if (type === 'I') {
      x = left + (r === 0 ? 1 : 0)
      y = bottom + (r === 3 ? 1 : 0)
    } else {
      x = left + 1
      y = bottom + (r === 3 ? 1 : 0)
    }
  }
  return { location: { type, orientation: ['north', 'east', 'south', 'west'][r], x, y }, spin: 'none' }
}
