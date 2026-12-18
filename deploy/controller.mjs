import assert from 'node:assert/strict'
import { Session } from './session.mjs'
import { rules, tbpMove } from './protocol.mjs'
import { readSpawn, track } from './vision.mjs'
import { afterHold, move, plan, predict, fall } from './physics.mjs'

// Remove only the verified active piece and its ghost. No raster data enters Session.
export function visibleBoard(f, rows) {
  return f.grid.map((line, y) => [...line].map((k, x) => (rows[y] & (1 << x) ? k : null)))
}
export async function race(io, bot, first, { pps, bound = null }) {
  const start = io.now()
  const session = new Session(bot, {
    pps,
    bound,
    canvas: true,
    clock: { now: io.now },
    log: io.log,
    wait: async (ms) => {
      await io.sleep(ms)
      await io.guard()
    },
  })
  let count = 0,
    frame = first,
    seen = readSpawn(first)
  try {
    await session.receive({ ...rules, account: 'verified-hidden-profile' })
    for (;;) {
      const { o } = seen
      let pose = seen.pose
      await session.receive({
        type: 'start',
        turn: o.locked,
        remaining: o.remaining,
        hold: o.hold,
        queue: [o.current, ...o.next],
        board: visibleBoard(frame, o.rows),
      })
      const reply = await session.receive({ type: 'suggest', turn: o.locked })
      if (reply.reason === 'bound') {
        // Bound may cause a legal restart. Require the same visible state even
        // when no more piece inputs will be sent for this attempt.
        await io.guard()
        const current = await io.read()
        assert.equal(current.remaining, o.remaining, 'Bound counter changed')
        assert.equal(current.garbage_rows, o.garbage_rows, 'Bound garbage changed')
        assert.equal(current.hold, o.hold, 'Bound Hold changed')
        assert.deepEqual(current.next, o.next, 'Bound queue changed')
        track(current, o.rows, pose)
        return { status: 'bound', locked: o.locked, remaining: o.remaining, upper: reply.upper }
      }
      const d = session.decision
      const pred = predict(o, plan(o, d))
      const sent = []
      let q = afterHold(o, false),
        ground = null,
        contact = null
      const deadline = () => (ground === null ? Infinity : Math.min(ground + 350, contact + 4000))
      function verify(f, p, key, at) {
        assert.equal(f.remaining, o.remaining, 'counter changed during piece')
        assert.equal(f.garbage_rows, o.garbage_rows, 'garbage changed during piece')
        assert.equal(f.hold, q.hold, 'Hold mismatch')
        assert.deepEqual(f.next.slice(0, q.queue.length), q.queue, 'preview shift mismatch')
        const actual = track(f, o.rows, p)
        // Do not credit idle frames or speculative inputs. Only an observed
        // successful lateral step renews L1. Keep a separate total L2 budget.
        assert(io.now() < deadline(), 'ground contact timeout')
        if (!fall(o.rows, actual)) {
          contact ??= at ?? io.now()
          ground ??= contact
        }
        if (ground !== null && (key === 'Left' || key === 'Right')) ground = at
        assert(io.now() < deadline(), 'ground contact timeout')
        return actual
      }
      const refresh = async () => {
        await io.guard()
        frame = await io.read()
        pose = verify(frame, pose)
      }
      if (io.lastDrop && io.now() - (io.lastDrop() ?? start) < 100) await io.guard()
      else await refresh()
      for (const [i, key] of d.inputs.entries()) {
        // Spend the interval positioning. Leave room for a final visual
        // check during long waits, and start a tuck up to 200 ms early.
        // Hard drop alone consumes the PPS slot. Never bank an overrun.
        if (key === 'HD' || key === 'SD') {
          const lead = key === 'HD' ? 0 : Math.min(200, (d.inputs.length - i - 1) * 45)
          const wait = () => session.pace.wait(io.now()) - lead
          if (wait() > 80) {
            await io.sleep(Math.floor(wait() - 40))
            await refresh()
          }
          while (wait() > 0) await io.sleep(Math.ceil(wait()))
          if (key === 'HD') session.pace.check(io.now())
        }
        // Re-run the remaining path at the actual height after gravity and each input.
        const landing = plan(o, d, pose, i)
        const target = move(o, pose, key)
        const at = io.now()
        assert(at < deadline(), 'lock delay budget exhausted')
        io.log('input', { turn: o.locked, key, pose, at })
        const nextFrame = await io.send(
          key,
          frame,
          pose,
          target,
          o.rows,
          pred.remaining === 0 && key === 'HD',
          deadline(),
        )
        count++
        sent.push(key)
        if (key === 'HD') {
          // Use completion of the actual key press, never a scheduled timestamp.
          const pressed = io.lastDrop?.() ?? io.now()
          assert(pressed >= at && pressed <= io.now(), 'invalid hard drop time')
          session.pace.confirm(pressed)
          if (pred.remaining) {
            assert.equal(nextFrame.hold, q.hold, 'post-lock Hold')
            seen = readSpawn(nextFrame, pred, q.queue)
            assert.deepEqual(seen.o.next.slice(0, 4), q.queue.slice(1), 'post-lock queue')
            assert.equal(seen.o.remaining, pred.remaining, 'line counter')
            assert.equal(seen.o.garbage_rows, pred.garbage_rows, 'garbage count')
          } else {
            if (nextFrame.greyRows) {
              assert.deepEqual(nextFrame.greyRows, pred.expected, 'grey terminal board mismatch')
              io.log('terminal_board', {
                turn: o.locked,
                counter: nextFrame.remaining,
                rows: nextFrame.greyRows,
              })
              if (nextFrame.remaining === null) {
                session.close('final cells matched, counter hidden')
                return { status: 'awaiting_replay', keys: count, elapsed_ms: io.now() - start }
              }
            }
            assert.equal(nextFrame.remaining, 0, 'finish not confirmed')
          }
          await session.receive({ type: 'play', turn: o.locked, move: tbpMove(landing), inputs: sent })
          io.log('lock', {
            locked: pred.locked,
            remaining: pred.remaining,
            keys: count,
            pps: (pred.locked * 1000) / (io.now() - start),
            actual: pred.remaining ? seen.o : nextFrame,
          })
          if (!pred.remaining) {
            // Some result screens cover or clear the final board. Do not invent it.
            if (nextFrame.greyRows) {
              await session.receive({
                type: 'finish',
                turn: pred.locked,
                remaining: 0,
                greyRows: nextFrame.greyRows,
              })
            } else if (nextFrame.grid) {
              assert(
                nextFrame.rows.every((m, i) => m === pred.expected[i]),
                'terminal board mismatch',
              )
              await session.receive({
                type: 'finish',
                turn: pred.locked,
                remaining: 0,
                board: visibleBoard(nextFrame, nextFrame.rows),
              })
            } else session.close('result screen: final cells unavailable')
            return {
              status: 'finish',
              locked: pred.locked,
              remaining: 0,
              keys: count,
              elapsed_ms: io.now() - start,
            }
          }
          frame = nextFrame
          break
        }
        if (key === 'Hold') q = afterHold(o, true)
        pose = verify(nextFrame, target, key, at)
        if (q.queue.length < 5) q = { ...q, queue: nextFrame.next.slice() }
        frame = nextFrame
        io.log('key_ack', { pose, hold: frame.hold, next: frame.next, elapsed_ms: io.now() - at })
      }
    }
  } finally {
    session.close('controller stopped')
  }
}
