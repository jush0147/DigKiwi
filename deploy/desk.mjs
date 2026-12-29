import { readFileSync, writeFileSync, renameSync, existsSync, mkdirSync, readdirSync, lstatSync } from 'node:fs'
import { join } from 'node:path'
import { fork, spawn } from 'node:child_process'
import assert from 'node:assert/strict'
import { configuration, dataDir, logDir, replayUrl, sessionName, validAccount, origin } from './runtime.mjs'
import { binary } from './engine.mjs'
import { createHash, randomUUID } from 'node:crypto'
import { checkOnly, profileUrl } from './profile.mjs'
import { givesUp, policy } from './series.mjs'
import { archive } from './stats.mjs'
import { resultTime } from './transition.mjs'
import { defaults, preferences } from './preferences.mjs'

export function launchArgs(input) {
  assert(input?.confirmed === true, '請由控制台啟動挑戰。')
  const { strategy, pps, bound } = configuration(input)
  const { attempts, minutes, target, rate, finishRate, reloadOnce, giveUp } = policy(input)
  assert(!giveUp || givesUp(strategy, bound), '提早重開只支援 V2 Wide 48 Net、Trial 與 Luck。')
  return [
    ...(attempts === 1 ? ['--one-confirmed-game'] : ['--attempts', String(attempts)]),
    '--strategy',
    strategy,
    '--pps',
    String(pps),
    ...(bound === null ? [] : ['--bound', String(bound)]),
    ...(minutes === null ? [] : ['--minutes', String(minutes)]),
    ...(target === null ? [] : ['--target', String(target)]),
    ...(rate === 6 ? [] : ['--rate', String(rate)]),
    ...(finishRate === 6 ? [] : ['--finish-rate', String(finishRate)]),
    ...(reloadOnce ? ['--reload-once'] : []),
    ...(giveUp ? ['--give-up'] : []),
  ]
}
function readAccount(dir) {
  const file = join(dir, 'account.txt')
  if (!existsSync(file)) return ''
  const name = readFileSync(file, 'utf8').trim()
  assert(validAccount(name), '請檢查 local/account.txt 的專用帳號名稱。')
  return name
}
function run() {
  return fork(join(import.meta.dirname, 'live.mjs'), ['--launcher'], {
    windowsHide: true,
    stdio: ['ignore', 'inherit', 'inherit', 'ipc'],
    execArgv: [],
  })
}
function openExternal(kind, value) {
  const windows = process.platform === 'win32'
  let exe, args
  if (kind === 'log') {
    exe = windows ? join(process.env.SystemRoot, 'System32', 'notepad.exe') : 'xdg-open'
    args = [value]
  } else if (kind === 'folder') {
    exe = windows ? join(process.env.SystemRoot, 'explorer.exe') : 'xdg-open'
    args = [value]
  } else {
    assert(
      kind === 'login' ||
        (kind === 'verify' && validAccount(value)) ||
        (kind === 'replay' && replayUrl(value)),
    )
    exe = windows
      ? join(process.env.ProgramFiles, 'Google', 'Chrome', 'Application', 'chrome.exe')
      : '/opt/google/chrome/chrome'
    args = [
      '--user-data-dir=' + join(dataDir(), 'Chrome'),
      '--no-first-run',
      '--no-default-browser-check',
      '--mute-audio',
      kind === 'login' ? origin + '/login' : kind === 'verify' ? profileUrl(value) : value,
    ]
  }
  return new Promise((resolve, reject) => {
    const child = spawn(exe, args, { stdio: 'ignore', detached: true })
    child.once('error', reject)
    child.once('spawn', () => {
      child.unref()
      resolve(true)
    })
  })
}
export function summarize(file, id) {
  const source = readFileSync(file, 'utf8')
  const lines = source.trim().split(/\r?\n/)
  const s = {
    id,
    locked: 0,
    keys: 0,
    cleared: 0,
    status: 'interrupted',
    replay: null,
    reason: '',
    ms: 0,
    entered: false,
    runMs: 0,
    recoveries: 0,
    snapshots: 0,
  }
  let base,
    batch,
    viaF4 = false,
    dispatched = false,
    stage,
    entered = false,
    terminal = false
  for (const [i, line] of lines.entries()) {
    let e
    try {
      e = JSON.parse(line)
      assert(e && typeof e.event === 'string')
    } catch {
      if (!i) return null
      s.status = 'partial'
      break
    }
    if (!i) {
      if (e.event !== 'session' || e.id !== id || e.offline !== false) return null
      batch = e.batch
      Object.assign(s, { at: e.at, strategy: e.strategy, cap: e.pps, bound: e.bound })
    }
    if (Number.isFinite(e.ms)) s.runMs = Math.max(s.runMs, e.ms)
    if (isSnapshot(e)) s.snapshots++
    switch (e.event) {
      case 'recovery':
        s.recoveries++
        break
      case 'settled':
        if (Number.isFinite(e.waitMs) && e.waitMs > 0) s.runMs += e.waitMs
        break
      case 'start':
        entered = true
        viaF4 = e.method === 'F4'
        break
      case 'restart':
        dispatched = e.key === 'F4'
        break
      case 'result_view':
        stage = e.stage
        break
      case 'opening':
        entered = true
        base = e.ms
        break
      case 'input':
        s.keys++
        break
      case 'lock':
        Object.assign(s, {
          locked: e.locked,
          cleared: 100 - e.remaining,
          pps: Number.isFinite(e.pps) ? e.pps : null,
        })
        break
      case 'terminal_attempt':
        terminal = true
        break
      case 'stop':
        s.status = terminal ? 'awaiting_replay' : entered || s.keys || s.locked ? 'stop' : 'preflight'
        s.reason = String(e.reason ?? '').slice(0, 160)
        break
      case 'game':
        s.status = ['finish', 'bound', 'awaiting_replay', 'operation', 'topout'].includes(e.status)
          ? e.status
          : 'interrupted'
        if (s.status === 'bound' && e.combo) s.combo = true
        if (s.status === 'bound' && e.leave !== undefined) s.left = true
        if (e.reason) s.reason = String(e.reason).slice(0, 160)
        if (e.elapsed_ms > 0) s.playMs = e.elapsed_ms
        if (
          e.status === 'finish' &&
          e.remaining === 0 &&
          Number.isSafeInteger(e.locked) &&
          e.locked >= 100
        ) {
          s.locked = e.locked
          s.cleared = 100
          if (e.elapsed_ms > 0) s.pps = (e.locked * 1000) / e.elapsed_ms
        }
        break
      case 'replay':
        s.replay = replayUrl(e.replay)
        break
    }
    if (base !== undefined && ['input', 'lock', 'game', 'stop'].includes(e.event))
      s.ms = Math.max(0, e.ms - base)
  }
  // Older versions reserved an entry before checking the result overlay.
  // This exact stop site precedes key dispatch. Preserve uncertain starts.
  if (
    viaF4 &&
    !dispatched &&
    base === undefined &&
    !s.keys &&
    !s.locked &&
    s.reason === 'unexpected overlay before restart'
  ) {
    entered = false
    s.status = 'preflight'
  }
  if (s.status === 'finish' && s.cleared === 100 && s.replay) {
    const timing = resultTime(stage, s.playMs)
    if (timing && (s.locked * 1000) / timing.ms <= s.cap) {
      s.resultTime = timing.text
      s.playMs = timing.ms
      s.pps = (s.locked * 1000) / timing.ms
    }
  }
  if (s.playMs) s.ms = s.playMs
  const waiting = file + '.wait.json'
  if (sessionName.test(batch) && existsSync(waiting) && lstatSync(waiting).isFile()) {
    try {
      const r = JSON.parse(readFileSync(waiting, 'utf8'))
      if (r.id === id && r.batch === batch && Number.isFinite(r.waitMs) && r.waitMs > 0)
        s.runMs += r.waitMs
    } catch {
      // A partial wait receipt cannot invalidate the underlying game.
    }
  }
  s.entered = entered || s.keys > 0 || s.locked > 0
  if (
    s.status === 'stop' &&
    /^(ground contact timeout|late visual acknowledgement|no visual acknowledgement|unsupported pixel|layout changed|changed while sampling|opening timeout)/i.test(
      s.reason,
    )
  )
    s.status = 'operation'
  // Optional evidence from a separately reviewed playback, never passed to
  // a running session. Only associate it with the exact original log.
  const receipt = file + '.review.json'
  if (s.replay && existsSync(receipt) && lstatSync(receipt).isFile()) {
    try {
      const r = JSON.parse(readFileSync(receipt, 'utf8'))
      if (
        r.logSha256 === createHash('sha256').update(source).digest('hex') &&
        r.replay === s.replay &&
        r.remaining === 0 &&
        r.locked === s.locked + Number(s.status === 'awaiting_replay') &&
        Number.isFinite(r.pps) &&
        r.pps > 0 &&
        r.pps <= s.cap &&
        typeof r.time === 'string'
      )
        s.review = { locked: r.locked, pps: r.pps, time: r.time }
    } catch {
      /* A corrupt review cannot override the original log. */
    }
  }
  return s
}
const isSnapshot = (e) =>
  ['incident', 'resample', 'last_visible_centres'].includes(e.event) &&
  Array.isArray(e.sample?.board) &&
  e.sample.board.length === 200 &&
  Array.isArray(e.sample.hold) &&
  e.sample.hold.length === 16 &&
  Array.isArray(e.sample.next) &&
  e.sample.next.length === 60
// Summaries of finished logs, so that opening the console reads each log once and not every
// time. A summary holds for the exact sizes and times of the log and its two side files, and
// for the code that made it. Anything else is read again. Deleting the file is always safe.
const reader = createHash('sha256')
  .update([summarize, isSnapshot, replayUrl, sessionName].join('\n'))
  .update(readFileSync(new URL('./transition.mjs', import.meta.url)))
  .digest('hex')
function summaries(dir) {
  const path = join(dir, 'summaries.json')
  const files = new Set(
    readdirSync(dir, { withFileTypes: true })
      .filter((f) => f.isFile())
      .map((f) => f.name),
  )
  let old = {}
  try {
    const saved = JSON.parse(readFileSync(path, 'utf8'))
    if (saved.reader === reader) old = saved.logs
  } catch {
    // None yet, or damaged: read the logs.
  }
  const logs = {}
  let read = 0
  for (const name of files) {
    const id = name.slice(0, -6)
    if (!name.endsWith('.jsonl') || !sessionName.test(id)) continue
    const stamp = ['', '.wait.json', '.review.json']
      .map((x) => {
        if (!files.has(name + x)) return '-'
        const { size, mtimeMs } = lstatSync(join(dir, name + x))
        return size + '@' + mtimeMs
      })
      .join(' ')
    const row = old[id]?.row
    if (old[id]?.stamp === stamp && (row === null || row?.id === id)) logs[id] = old[id]
    else {
      read++
      logs[id] = { stamp, row: summarize(join(dir, name), id) }
    }
  }
  if (read || Object.keys(old).length !== Object.keys(logs).length)
    try {
      const temp = path + '.' + randomUUID() + '.tmp'
      writeFileSync(temp, JSON.stringify({ reader, logs }), { flag: 'wx' })
      renameSync(temp, path)
    } catch {
      // The logs are the record. Without this file the next start is only slower.
    }
  return Object.values(logs).map((x) => x.row)
}
export function incidentFrames(file) {
  const frames = []
  let turn = 0
  for (const line of readFileSync(file, 'utf8').trim().split(/\r?\n/)) {
    let e
    try {
      e = JSON.parse(line)
    } catch {
      break
    }
    if (e.event === 'request') turn++
    if (!isSnapshot(e)) continue
    const { board, hold, next, remaining } = e.sample
    frames.push({
      board,
      hold,
      next,
      remaining,
      turn,
      ms: e.ms,
      event: e.event,
      reason: e.reason,
      key: e.key,
    })
  }
  return frames
}
export function turnDetails(file) {
  const turns = []
  for (const line of readFileSync(file, 'utf8').trim().split(/\r?\n/)) {
    let row
    try {
      row = JSON.parse(line)
    } catch {
      break
    }
    if (row?.event === 'request')
      turns.push({
        number: turns.length + 1,
        observation: row.observation,
        inputs: [],
        confirmed: [],
        outcome: '未確認鎖定',
      })
    const t = turns.at(-1)
    if (!t) continue
    switch (row?.event) {
      case 'decision':
        t.decision = row.decision
        t.ms = row.decision_ms
        break
      case 'suggestion':
        t.move = row.moves?.[0]
        break
      case 'input':
        t.inputs.push(row.key)
        break
      case 'recovery':
      case 'resample':
        ;(t.checks ??= []).push({
          event: row.event,
          reason: row.reason,
          pose: row.pose,
          suffix: row.suffix,
        })
        break
      case 'key_ack':
        t.confirmed.push(row.pose)
        break
      case 'lock':
        t.outcome = '已鎖定'
        t.actual = row.actual
        break
      case 'terminal_board':
        t.finalRows = row.rows
        break
      case 'stop':
        t.reason = row.reason
        break
      case 'game':
        if (row.status === 'finish') t.outcome = '完賽'
        else if (row.status === 'bound') t.outcome = row.leave !== undefined ? '希望不大，提早重開' : row.combo ? 'Combo 停損' : '非 O 供應不足'
        else t.outcome = row.status
        if (row.reason) t.reason = row.reason
        break
    }
  }
  return turns
}

export class Desk {
  #child = null
  #worker = null
  #retiring = null
  #retained = false
  #checking = null
  #closed = false
  constructor({
    dir = logDir,
    launch,
    workerFactory = run,
    launcherPid,
    open = openExternal,
    check = checkOnly,
    onUpdate = () => {},
  } = {}) {
    this.dir = dir
    this.launch = launch
    this.workerFactory = workerFactory
    this.launcherPid = launcherPid
    this.open = open
    this.check = check
    this.onUpdate = onUpdate
    this.history = new Map()
    mkdirSync(dir, { recursive: true })
  }
  get active() {
    return !!this.#child || !!this.#checking || !!this.#retiring
  }
  stop() {
    if (this.#checking) {
      this.#checking.abort()
      return
    }
    const c = this.#child
    if (!c || !c.connected || c.stopping) return
    c.stopping = true
    c.send('stop', (err) => {
      if (err && c.connected) c.disconnect()
    })
    this.onUpdate({ event: 'stopping' })
  }
  close() {
    if (this.#closed) return this.#retiring
    this.#closed = true
    this.stop()
    return this.#release()
  }
  #release() {
    if (this.#retiring) return this.#retiring
    const child = this.#worker
    if (!child) return
    this.#retiring = new Promise((resolve) => {
      child.once('exit', resolve)
      if (child.connected)
        child.send('close', (err) => {
          if (err && child.connected) child.disconnect()
        })
    }).finally(() => {
      this.#retiring = null
    })
    return this.#retiring
  }
  records() {
    const rows = summaries(this.dir)
      .filter(Boolean)
      .sort((a, b) => String(b.at).localeCompare(String(a.at)))
    this.history = new Map(rows.map((r) => [r.id, r]))
    return rows
  }
  async dispatch(action, data) {
    assert(!this.#closed, '已關閉')
    if (action === 'stop') {
      this.stop()
      return
    }
    if (action === 'preferences') return preferences(this.dir, data)
    assert(!this.active, '請先停止目前對局。')
    const dir = this.dir
    if (action === 'release') {
      await this.#release()
      return true
    }
    if (action === 'init') {
      const history = this.records()
      return {
        account: readAccount(dir),
          preferences: preferences(dir),
          defaults,
        retained: this.#retained,
        ready: existsSync(binary('decide')) && existsSync(binary('sample')),
        history,
        stats: archive(dir, history),
      }
    }
    if (action === 'profile') {
      assert(validAccount(data), '請輸入專用帳號名稱。')
      writeFileSync(join(dir, 'account.txt'), data + '\n', { flag: 'wx', flush: true })
      return readAccount(dir)
    }
    if (action === 'folder') return this.open('folder', dir)
    if (['login', 'verify', 'check'].includes(action)) {
      assert(!this.#retained, '請先按「關閉遊戲視窗」，再進行登入或帳號檢查。')
      const name = readAccount(dir)
      assert(name, '請先設定專用帳號。')
      if (action === 'login') return this.open('login')
      if (action === 'verify') return this.open('verify', name)
      const controller = (this.#checking = new AbortController())
      try {
        const ok = await this.check(name, controller.signal, (data) => {
          if (!this.#closed && !controller.signal.aborted) this.onUpdate({ event: 'profile', ...data })
        })
        controller.signal.throwIfAborted()
        assert(ok === true, '無法確認專用隱藏帳號。')
        return true
      } catch (e) {
        if (controller.signal.aborted) throw Error('已取消檢查，未開局。')
        throw e
      } finally {
        this.#checking = null
      }
    }
    if (action === 'log' || action === 'replay' || action === 'details' || action === 'snapshots') {
      assert(typeof data === 'string' && sessionName.test(data), '無效的紀錄代號。')
      const file = join(dir, data + '.jsonl')
      assert(lstatSync(file).isFile(), '無效的紀錄。')
      const entry = summarize(file, data)
      assert(entry, '無此實戰紀錄。')
      if (action === 'snapshots') return { frames: incidentFrames(file), reason: entry.reason }
      if (action === 'details') {
        const turns = turnDetails(file)
        if (entry.review && turns.length === entry.review.locked)
          turns.at(-1).outcome = '官方回放已核對完賽'
        return { entry, turns }
      }
      if (action === 'log') return this.open('log', file)
      assert(entry.replay, '尚未取得官方 Replay。')
      return this.open('replay', entry.replay)
    }
    assert(action === 'start', '不支援的操作。')
    const args = launchArgs(data)
    assert(readAccount(dir), '請先設定專用隱藏帳號。')
    assert(existsSync(binary('decide')), '請先執行 build.ps1（Linux 為 build.sh），或使用完整 Windows 版。')
    assert(existsSync(binary('sample')), '缺少畫面取樣器。請執行 build.ps1（Linux 為 build.sh）。')
    if (!this.launch && !this.#worker) {
      const host = (this.#worker = this.workerFactory())
      const idleClosed = ({ event }) => {
        if (event !== 'window_closed' || this.#worker !== host || this.#child || !this.#retained) return
        this.#retained = false
        if (!this.#closed && !this.#retiring) this.onUpdate({ event })
      }
      host.on('message', idleClosed)
      host.once('exit', () => {
        host.off('message', idleClosed)
        if (this.#worker !== host) return
        idleClosed({ event: 'window_closed' })
        this.#worker = null
        this.#retained = false
      })
      host.on('error', () => {
        if (host.connected) host.disconnect()
      })
    }
    const child = this.launch ? this.launch(args) : this.#worker
    assert(child.connected, '控制程序已離線。')
    child.stopping = false
    this.#child = child
    let currentId, lastSavedId
    const end = (code, retained = false) => {
      if (this.#child !== child) return
      child.off('message', onMessage)
      child.off('error', onError)
      child.off('exit', onExit)
      this.#child = null
      this.#retained = retained
      if (!this.#closed)
        this.onUpdate({
          event: 'ended',
          code,
          retained,
          current: !!currentId && currentId === lastSavedId,
        })
    }
    const onMessage = (msg) => {
      if (msg.event === 'session') currentId = msg.id
      if (msg.event === 'ended' && child === this.#worker) return end(msg.code, !!msg.retained)
      if (this.#child === child && msg.event === 'saved' && sessionName.test(msg.id)) {
        try {
          const row = summarize(join(dir, msg.id + '.jsonl'), msg.id)
          assert(row)
          this.history.set(row.id, row)
          const stats = archive(dir, [...this.history.values()].reverse())
          lastSavedId = msg.id
          if (!this.#closed) this.onUpdate({ event: 'saved', record: row, stats })
        } catch {
          if (!this.#closed) this.onUpdate({ event: 'stop', reason: '紀錄保存失敗，已停止挑戰。' })
          this.stop()
        }
        return
      }
      if (this.#child === child && !this.#closed) this.onUpdate(msg)
    }
    const onError = (err) => {
      if (!this.#closed) this.onUpdate({ event: 'stop', reason: err.message })
      if (!child.pid) end(1)
      else this.stop()
    }
    const onExit = (code) => end(code)
    child.on('message', onMessage)
    child.once('error', onError)
    child.once('exit', onExit)
    if (child === this.#worker)
      child.send({ action: 'start', args, launcherPid: this.launcherPid }, (err) => {
        if (err) onError(err)
      })
    return true
  }
}
