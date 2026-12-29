import assert from 'node:assert/strict'
import { Session } from './session.mjs'
import { rules, tbpMove } from './protocol.mjs'
import { readSpawn, track } from './vision.mjs'
import { afterHold, move, plan, predict, fall } from './physics.mjs'
import { observeTwice, partial, reroute, recoverableKey, faultKind } from './recovery.mjs'

// Remove only the verified active piece and its ghost. No raster data enters Session.
export function visibleBoard(f, rows) {
  return f.grid.map((line, y) => [...line].map((k, x) => (rows[y] & (1 << x) ? k : null)))
}
// The keys from `i` on that only move the piece through open air, and where they take it.
// Gravity may pull it down while they are sent: two rows lower they must do exactly the same.
export function airborne(o, pose, inputs, i) {
  const keys = []
  let end = pose
  for (; !['SD', 'HD'].includes(inputs[i]); i++) keys.push(inputs[i])
  const shift = keys[0] === 'Hold' ? 1 : 0
  try {
    for (const lower of [0, 1, 2]) {
      const start = shift ? move(o, pose, 'Hold') : pose
      let p = { ...start, y: start.y - lower }
      for (const key of keys.slice(shift)) {
        const q = move(o, p, key)
        if (!fall(o.rows, p) || !fall(o.rows, q)) return null
        p = q
      }
      if (!lower) end = p
      else if (p.x !== end.x || p.r !== end.r || p.y !== end.y - lower) return null
    }
  } catch {
    return null
  }
  return keys.length > 1 ? { keys, end } : null
}
export async function race(io, bot, first, { pps, bound = null, giveUp = false }) {
  const start = io.now()
  const session = new Session(bot, {
    pps,
    bound,
    giveUp,
    canvas: true,
    clock: { now: io.now },
    log: io.log,
    wait: async (ms) => {
      await io.sleep(ms)
      await io.guard()
    },
  })
  let count = 0,
    misses = 0,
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
        const result = { status: 'bound', locked: o.locked, remaining: o.remaining }
        if (reply.leave) return { ...result, leave: reply.leave }
        result.upper = reply.upper
        if (reply.combo) result.combo = reply.combo
        return result
      }
      const d = session.decision
      const destination = plan(o, d)
      const pred = predict(o, destination)
      const sent = []
      let repairs = 0
      function repair(actual, reason) {
        assert(++repairs <= 2, 'no safe route')
        const suffix = reroute(o, actual, destination)
        d.inputs = session.repair(sent, actual, suffix)
        io.log('recovery', { turn: o.locked, reason, pose: actual, suffix })
      }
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
      for (let i = 0; i < d.inputs.length; i++) {
        const key = d.inputs[i]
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
          // A Windows timer may wake 16 ms late, and that was paid on every piece.
          // Sleep short of the time and let the clock itself end the wait.
          while (wait() > 0)
            await (!io.tick
              ? io.sleep(Math.ceil(wait()))
              : wait() > 18
                ? io.sleep(Math.floor(wait() - 17))
                : io.tick())
          if (key === 'HD') session.pace.check(io.now())
        }
        // Re-run the remaining path at the actual height after gravity and each input.
        let landing
        try {
          landing = plan(o, d, pose, i)
        } catch (error) {
          if (!io.recover || !/^(blocked shift|blocked rotation|landing mismatch)/.test(error.message))
            throw error
          io.log('incident', { turn: o.locked, key, reason: error.message.split('\n')[0] })
          await refresh()
          repair(pose, 'gravity')
          i--
          continue
        }
        // After two bursts that went wrong, this game goes on one key at a time.
        const run = io.burst && misses < 2 ? airborne(o, pose, d.inputs, i) : null
        if (run) {
          const at = io.now()
          assert(at < deadline(), 'lock delay budget exhausted')
          const last = run.keys.at(-1)
          let p = pose
          const tell = (n) => {
            io.log('input', { turn: o.locked, key: run.keys[n], pose: p, at: io.now() })
            p = move(o, p, run.keys[n])
          }
          if (run.keys[0] === 'Hold') q = afterHold(o, true)
          const seen = (f) => {
            try {
              assert(f.remaining === o.remaining && f.garbage_rows === o.garbage_rows && f.hold === q.hold)
              assert.deepEqual(f.next.slice(0, q.queue.length), q.queue)
              track(f, o.rows, run.end)
              return true
            } catch {
              return false
            }
          }
          // When only the hard drop is left, slide over instead of jumping and then standing still:
          // use the wait for the drop, less the time to look at the screen, and never more than 30 ms a key.
          const spare = d.inputs[i + run.keys.length] === 'HD' ? session.pace.wait(io.now()) - 80 : 0
          const pause = Math.max(0, Math.min(30, spare / run.keys.length))
          try {
            frame = await io.burst(run.keys, seen, deadline(), tell, pause)
            count += run.keys.length
            sent.push(...run.keys)
            i += run.keys.length - 1
          } catch (error) {
            if (!io.recover || !recoverableKey(error) || !error.sent) throw error
            misses++
            const done = run.keys.slice(0, error.sent)
            count += done.length
            sent.push(...done)
            io.log('incident', { turn: o.locked, key: last, burst: done, reason: error.message.split('\n')[0] })
            const moves = done.slice(done[0] === 'Hold' ? 1 : 0)
            const start = done[0] === 'Hold' ? move(o, pose, 'Hold') : pose
            if (q.queue.length < 5) {
              const { next } = await io.read()
              assert.deepEqual(next.slice(0, q.queue.length), q.queue, 'preview shift mismatch')
              q = { ...q, queue: next.slice() }
            }
            const found = await observeTwice(io, o, q, start, start, done.at(-1), deadline(), partial(o, start, moves))
            pose = verify(found.frame, found.actual)
            frame = found.frame
            repair(pose, error.message.split('\n')[0])
            i += done.length - 1
            continue
          }
          pose = verify(frame, run.end, last, at)
          if (q.queue.length < 5) q = { ...q, queue: frame.next.slice() }
          io.log('key_ack', { pose, hold: frame.hold, next: frame.next, elapsed_ms: io.now() - at, burst: run.keys.length })
          continue
        }
        const target = move(o, pose, key)
        const at = io.now()
        assert(at < deadline(), 'lock delay budget exhausted')
        io.log('input', { turn: o.locked, key, pose, at })
        let nextFrame
        try {
          nextFrame = await io.send(
            key,
            frame,
            pose,
            target,
            o.rows,
            pred.remaining === 0 && key === 'HD',
            deadline(),
          )
        } catch (error) {
          if (!io.recover || !recoverableKey(error) || (key === 'HD' && !pred.remaining)) throw error
          await io.guard()
          if (key === 'HD' || key === 'Hold') {
            // Re-read only. A second hard drop or swap could consume another piece.
            io.log('resample', { turn: o.locked, key, reason: error.message.split('\n')[0] })
            nextFrame = await io.read()
          } else {
            io.log('incident', { turn: o.locked, key, reason: error.message.split('\n')[0] })
            count++
            sent.push(key)
            const seen = await observeTwice(io, o, q, pose, target, key, deadline())
            pose = verify(seen.frame, seen.actual)
            frame = seen.frame
            repair(pose, error.message.split('\n')[0])
            continue
          }
        }
        count++
        sent.push(key)
        if (key === 'HD') {
          // Use the actual key press, never a scheduled timestamp. The key goes down
          // between `at` and `pressed`. Count at most 10 ms of that as part of the interval.
          const pressed = io.lastDrop?.() ?? io.now()
          assert(pressed >= at && pressed <= io.now(), 'invalid hard drop time')
          session.pace.confirm(Math.max(at, pressed - 10))
          if (pred.remaining) {
            const confirmSpawn = (f) => {
              assert.equal(f.hold, q.hold, 'post-lock Hold')
              assert.equal(f.remaining, pred.remaining, 'line counter')
              assert.equal(f.garbage_rows, pred.garbage_rows, 'garbage count')
              assert.deepEqual(f.next.slice(0, 4), q.queue.slice(1), 'post-lock queue')
              return readSpawn(f, pred, q.queue)
            }
            try {
              seen = confirmSpawn(nextFrame)
            } catch (error) {
              if (!io.recover || faultKind(error) !== 'operation') throw error
              // Some renders update the board and previews a frame apart.
              // Never send an input or infer a new preview from this frame.
              io.log('resample', { turn: o.locked, key, reason: error.message.split('\n')[0] })
              await io.sleep(16)
              await io.guard()
              nextFrame = await io.read()
              seen = confirmSpawn(nextFrame)
            }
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
                return {
                  status: 'awaiting_replay',
                  candidate: pred.locked,
                  keys: count,
                  elapsed_ms: io.now() - start,
                }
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
        try {
          pose = verify(nextFrame, target, key, at)
        } catch (error) {
          if (!io.recover) throw error
          if (key === 'Hold' && faultKind(error) === 'operation') {
            io.log('resample', { turn: o.locked, key, reason: error.message.split('\n')[0] })
            await io.sleep(16)
            await io.guard()
            nextFrame = await io.read()
            pose = verify(nextFrame, target, key, at)
          } else {
            if (!recoverableKey(error)) throw error
            io.log('incident', { turn: o.locked, key, reason: error.message.split('\n')[0] })
            const seen = await observeTwice(io, o, q, pose, target, key, deadline())
            pose = verify(seen.frame, seen.actual)
            frame = seen.frame
            repair(pose, error.message.split('\n')[0])
            continue
          }
        }
        if (q.queue.length < 5) q = { ...q, queue: nextFrame.next.slice() }
        frame = nextFrame
        io.log('key_ack', { pose, hold: frame.hold, next: frame.next, elapsed_ms: io.now() - at })
      }
    }
  } finally {
    session.close('controller stopped')
  }
}
