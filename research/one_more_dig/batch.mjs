import {parentPort} from 'node:worker_threads'

// Each item is independent. The same calculation can be run directly
// to emit one JSON line at a time or checked in memory by reproduce.mjs.
export function emit(x) {
  if(parentPort)parentPort.postMessage(x)
  else console.log(JSON.stringify(x))
}
