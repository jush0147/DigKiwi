export function guard(accountName) {
  // Installed only in the dedicated game tab. No page object or game variable access.
  let reason = '',
    expected = ''
  const abort = (why) => {
    reason ||= why
  }
  window.addEventListener('blur', () => abort('blur'))
  document.addEventListener('visibilitychange', () => abort('visibility changed'))
  window.addEventListener('pointerdown', () => abort('pointer stop'), true)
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
        abort('manual key or repeat')
      expected = ''
    },
    true,
  )
  return (code) => {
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
    if (code) expected = code
  }
}
