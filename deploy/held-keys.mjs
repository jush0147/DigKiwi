// Only release codes pressed by this driver, on the original game page.
// A stop may race a keydown. Wait for that dispatch, then send exactly one up.
import assert from 'node:assert/strict'

export function heldKeys(keyboard, signal) {
  const held = new Map()
  let disarmed = false,
    draining,
    releaseError
  function release(code) {
    const item = held.get(code)
    if (!item) return Promise.resolve()
    item.up ??= item.down
      .catch(() => {})
      .then(() => keyboard.up(code))
      .catch((e) => {
        releaseError = e
        throw e
      })
      .finally(() => held.delete(code))
    return item.up
  }
  function stop() {
    disarmed = true
    signal.removeEventListener('abort', stop)
    draining ??= Promise.allSettled([...held.keys()].map(release))
    return draining
  }
  signal.addEventListener('abort', stop, { once: true })
  async function press(code, whileHeld) {
    signal.throwIfAborted()
    assert(!disarmed && !releaseError && !held.size, 'keyboard disarmed or busy')
    const item = { down: keyboard.down(code) }
    held.set(code, item)
    try {
      await item.down
      signal.throwIfAborted()
      assert(!disarmed, 'keyboard disarmed')
      if (whileHeld) return await whileHeld()
    } finally {
      await (item.up ?? release(code))
    }
  }
  return {
    press,
    async close() {
      await stop()
      if (releaseError) throw Error('key release failed; close the dedicated game window')
    },
  }
}
