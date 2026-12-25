import assert from 'node:assert/strict'
import { isDeepStrictEqual } from 'node:util'
import { setTimeout as sleep } from 'node:timers/promises'
import { History, exact, rules, startObservation, publicBoard, tbpMove } from './protocol.mjs'
import { afterHold, plan, predict } from './physics.mjs'
import { Pace } from './safety.mjs'
import { tooSlow, validBoundStop } from './series.mjs'

// One session per process. No input may be queued behind an outstanding decision.
// This is the consumer of a proposed host interface, not a Jstris network client.
export class Session {
  #phase = 'rules'
  #history = new History()
  #previous = null
  #pending = null
  #obs
  #busy = false
  #abort = new AbortController()
  #decision
  #rules
  get decision() {
    assert(this.#phase === 'play', 'no pending decision')
    return structuredClone(this.#decision)
  }
  constructor(
    bot,
    { pps = 2, bound = null, giveUp = false, log = () => {}, clock = performance, wait = sleep, canvas = false } = {},
  ) {
    this.#rules = canvas ? { ...rules, account: 'verified-hidden-profile' } : rules
    this.bot = bot
    this.bound = bound
    this.giveUp = giveUp
    this.log = log
    this.clock = clock
    this.wait = wait
    this.canvas = canvas
    this.pace = new Pace(pps, clock.now())
  }
  get done() {
    return this.#phase === 'closed'
  }
  get phase() {
    return this.#phase
  }
  repair(sent, pose, suffix) {
    assert(this.canvas && this.#phase === 'play' && this.#pending, 'no pending canvas input')
    assert(
      isDeepStrictEqual(sent, this.#pending.inputs.slice(0, sent.length)) && !sent.includes('HD'),
      'repair prefix',
    )
    assert(suffix.length && !suffix.includes('Hold'), 'invalid repair')
    const inputs = [...sent, ...suffix]
    const landing = plan(this.#obs, { ...this.#decision, inputs }, pose, sent.length)
    assert(isDeepStrictEqual(tbpMove(landing), this.#pending.action), 'repair changed landing')
    this.#pending.inputs = inputs
    return inputs
  }
  close(reason = 'stopped') {
    if (this.done) return
    this.#phase = 'closed'
    this.#abort.abort()
    this.bot.stop()
    this.log('closed', { reason })
  }
  async receive(m) {
    try {
      assert(!this.done, 'closed session')
      if (m?.type === 'stop' || m?.type === 'quit') {
        exact(m, ['type'])
        this.close(m.type)
        return
      }
      assert(!this.#busy && m?.type === this.#phase, 'out-of-order host message')
      this.#busy = true
      return await this.#step(m)
    } catch (e) {
      this.close('invalid input or desynchronization')
      throw e
    } finally {
      this.#busy = false
    }
  }
  async #step(m) {
    switch (m.type) {
      case 'rules':
        assert(isDeepStrictEqual(m, this.#rules), 'unsupported host or mode')
        this.log('rules', this.#rules)
        this.#phase = 'start'
        return { type: 'ready' }
      case 'start': {
        const o = startObservation(m)
        this.#history.accept(o, this.#previous)
        this.#obs = o
        if (!this.canvas) this.pace.confirm(this.clock.now())
        this.log('spawn', { actual: o })
        this.#phase = 'suggest'
        return
      }
      case 'suggest': {
        exact(m, ['type', 'turn'])
        const o = this.#obs
        assert(m.turn === o.locked, 'stale request')
        const t = this.clock.now()
        this.log('request', { observation: o })
        const slow = this.giveUp ? tooSlow(this.bound, o) : null
        if (slow !== null) {
          this.log('decision', { turn: m.turn, decision_ms: 0, decision: { action: 'stop', slow } })
          this.close('bound')
          return { type: 'suggestion', turn: m.turn, moves: [], reason: 'bound', slow }
        }
        const d = await this.bot.decide(o, 10000)
        this.#abort.signal.throwIfAborted()
        const decision_ms = this.clock.now() - t
        this.log('decision', { turn: m.turn, decision_ms, decision: d })
        if (d.action === 'stop') {
          assert(validBoundStop(this.bound, o, d), 'invalid stop')
          this.close('bound')
          const stop = { type: 'suggestion', turn: m.turn, moves: [], reason: 'bound', upper: d.upper }
          if (d.combo) stop.combo = { target: d.combo.target, supply_upper: d.combo.supply_upper }
          return stop
        }
        const landing = plan(o, d)
        this.#decision = d
        const action = tbpMove(landing)
        const q = afterHold(o, d.inputs[0] === 'Hold')
        const prediction = predict(o, landing)
        // At most two new previews are revealed by a lock after an empty Hold.
        this.#pending = { ...prediction, hold: q.hold, known: q.queue, action, inputs: d.inputs }
        const signal = this.#abort.signal
        // The Canvas executor can position while the drop interval elapses.
        // A structured host owns its inputs, so keep its original suggestion gate.
        if (!this.canvas) {
          while (this.pace.wait(this.clock.now()) > 0)
            await this.wait(Math.ceil(this.pace.wait(this.clock.now())), undefined, { signal })
          this.pace.check(this.clock.now())
        }
        signal.throwIfAborted()
        this.#phase = 'play'
        const result = { type: 'suggestion', turn: m.turn, moves: [action], inputs: d.inputs }
        this.log('suggestion', { ...result, elapsed_ms: this.clock.now() - t })
        return structuredClone(result)
      }
      case 'play': {
        exact(m, ['type', 'turn', 'move', 'inputs'])
        const p = this.#pending
        assert(
          m.turn === this.#obs.locked &&
            isDeepStrictEqual(m.move, p.action) &&
            isDeepStrictEqual(m.inputs, p.inputs),
          'execution differs from decision',
        )
        this.log('ack', { turn: m.turn, actual_move: m.move, actual_inputs: m.inputs })
        this.#previous = p
        this.#pending = null
        this.#phase = p.remaining ? 'start' : 'finish'
        return
      }
      case 'finish': {
        // A grey result screen exposes occupancy, not individual piece colours.
        // Keep this variant private to the Canvas host and the finish phase.
        const grey = this.#rules.account === 'verified-hidden-profile' && Object.hasOwn(m, 'greyRows')
        exact(m, ['type', 'turn', 'remaining', grey ? 'greyRows' : 'board'])
        const { rows, garbage_rows } = grey
          ? { rows: m.greyRows, garbage_rows: this.#previous.garbage_rows }
          : publicBoard(m.board)
        assert(
          m.turn === this.#previous.locked &&
            m.remaining === 0 &&
            garbage_rows === 0 &&
            isDeepStrictEqual(rows, this.#previous.expected),
          'unconfirmed finish',
        )
        const result = { type: 'result', status: 'finish', locked: m.turn, remaining: 0, rows }
        this.log('result', result)
        this.close('finish')
        return result
      }
      default:
        throw Error('unsupported message')
    }
  }
}
