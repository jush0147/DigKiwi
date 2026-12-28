import {parentPort,workerData} from 'node:worker_threads'
import {compute,selected} from './panels.mjs'

const {offset,stride}=workerData
const items=selected()
for(let i=offset;i<items.length;i+=stride)parentPort.postMessage(compute(...items[i]))
