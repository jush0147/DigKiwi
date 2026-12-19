export function guard(accountName) {
  // Installed only in the dedicated game tab. No page object or game variable access.
  let reason = '',
    expected = ''
  const listeners = new AbortController()
  const options = { signal: listeners.signal, capture: true }
  let interrupt
  const interrupted = new Promise((resolve) => {
    interrupt = resolve
  })
  const abort = (why) => {
    reason ||= why
    interrupt(reason)
  }
  window.addEventListener('blur', () => abort('blur'), options)
  document.addEventListener('visibilitychange', () => abort('visibility changed'), options)
  window.addEventListener('pointerdown', () => abort('pointer stop'), options)
  window.addEventListener(
    'keydown',
    (e) => {
      if (
        !expected ||
        e.code !== expected ||
        !e.isTrusted ||
        e.repeat ||
        e.altKey ||
        e.metaKey ||
        e.ctrlKey ||
        e.shiftKey
      )
        abort(e.code === 'Escape' ? 'manual key or repeat: Escape' : 'manual key or repeat')
      expected = ''
    },
    options,
  )
  const visible = (el) => el.checkVisibility({ opacityProperty: true, visibilityProperty: true })
  function snapshot() {
    const counter = document.getElementById('lrem')
    const value = counter && visible(counter) ? counter.innerText.trim() : ''
    const captions = [...document.querySelectorAll('#stage .gCapt')]
      .filter(visible)
      .map((el) => el.innerText.trim().replaceAll(accountName, '[profile]'))
      .filter(Boolean)
    return { remaining: /^\d+$/.test(value) ? Number(value) : null, captions }
  }
  const check = (code, ticket) => {
    if (reason) throw Error(reason)
    if (expected) throw Error('missing keydown')
    if (
      !document.hasFocus() ||
      document.hidden ||
      /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName) ||
      document.activeElement.isContentEditable
    )
      throw Error('lost game focus')
    const account = document.querySelector('nav .umd-uname')
    const signed = document.querySelector('#ch1 a[href="/u/' + accountName + '"]')
    if (
      account?.textContent.trim() !== accountName ||
      signed?.textContent.trim() !== accountName ||
      document.querySelector('#settingsBox')?.checkVisibility() ||
      !document.querySelector('#ch1')?.innerText.includes('your private room')
    )
      throw Error('room or account changed')
    if (code) {
      if (
        /just a moment|請稍候|请稍候|attention required|security verification|rate limit|too many requests/i.test(
          document.title,
        ) ||
        [
          ...document.querySelectorAll(
            'iframe[src^="https://challenges.cloudflare.com/"],#challenge-running,#challenge-form',
          ),
        ].some(visible)
      )
        throw Error('website verification or restriction')
      if (
        [
          ...document.querySelectorAll(
            'dialog[open],[aria-modal="true"],[role="dialog"],[role="alertdialog"],.modal,.ui-dialog',
          ),
        ].some(visible)
      )
        throw Error('unexpected dialog')
      const view = snapshot()
      if (code === ':reload') {
        if (
          !['stage', 'myCanvas', 'holdCanvas', 'queueCanvas'].every((id) => {
            const el = document.getElementById(id)
            return el && visible(el)
          })
        )
          throw Error('game area missing before reload')
        return view
      }
      if (code === ':observe') return view
      if (code === 'F4') {
        if (!ticket || JSON.stringify(view) !== JSON.stringify(ticket)) return false
      } else if (view.captions.length) throw Error('unexpected overlay before key')
      expected = code
      return true
    }
  }
  check.interrupted = interrupted
  check.dispose = () => {
    listeners.abort()
    expected = ''
    reason = 'disarmed'
    interrupt(null)
  }
  return check
}
