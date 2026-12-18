// Chromium may clear a presented WebGL drawing buffer. In that case sample the
// same visible coordinates in the composited page, never the renderer internals.
import { PNG } from 'pngjs'
import assert from 'node:assert/strict'
import { palette } from './vision.mjs'

export function geometry(watcher) {
  if (watcher) watcher('')
  const parts = {}
  const s = document.getElementById('myCanvas').height / 20
  if (!Number.isInteger(s) || s < 8) throw Error('invalid cell size')
  for (const [name, id, w, h] of [
    ['board', 'myCanvas', 10, 20],
    ['hold', 'holdCanvas', 4, 4],
    ['next', 'queueCanvas', 4, 15],
  ]) {
    const a = document.getElementById(id)
    const r = a.getBoundingClientRect()
    if (
      !a.checkVisibility({ opacityProperty: true, visibilityProperty: true }) ||
      a.height !== s * h ||
      a.width < s * w ||
      a.width >= s * (w + 1) ||
      r.x < 0 ||
      r.y < 0 ||
      r.right > innerWidth ||
      r.bottom > innerHeight
    )
      throw Error('invalid visible canvas bounds')
    parts[name] = { x: r.x, y: r.y, w, h, dx: (r.width * s) / a.width, dy: r.height / h }
  }
  const { hold, board, next } = parts
  if (
    !(
      hold.x + 4 * hold.dx <= board.x &&
      board.x + 10 * board.dx <= next.x &&
      Math.abs(hold.y - board.y) < 2 &&
      Math.abs(next.y - board.y) < 2 &&
      next.x + 4 * next.dx - hold.x < 23 * board.dx
    )
  )
    throw Error('unexpected canvas layout')
  const x = Math.floor(hold.x),
    y = Math.floor(Math.min(hold.y, board.y, next.y))
  const clip = {
    x,
    y,
    width: Math.ceil(next.x + 4 * next.dx) - x,
    height: Math.ceil(board.y + 20 * board.dy) - y,
  }
  if (
    visualViewport.scale !== 1 ||
    visualViewport.offsetLeft !== 0 ||
    visualViewport.offsetTop !== 0 ||
    clip.x < 0 ||
    clip.y < 0 ||
    clip.x + clip.width > innerWidth ||
    clip.y + clip.height > innerHeight
  )
    throw Error('unexpected viewport')
  const layout = {
    parts,
    clip,
    viewport: [innerWidth, innerHeight],
    pageX: visualViewport.pageLeft,
    pageY: visualViewport.pageTop,
    dpr: devicePixelRatio,
  }
  if (!watcher) return layout
  const counter = document.getElementById('lrem')
  const text = counter?.checkVisibility() ? counter.innerText.trim() : ''
  const caption =
    Array.from(document.querySelectorAll('#stage .gCapt'))
      .find((el) => el.checkVisibility({ opacityProperty: true, visibilityProperty: true }))
      ?.innerText.trim() ?? ''
  return { layout, remaining: /^\d+$/.test(text) ? Number(text) : null, caption }
}

export function compositeColor(rgb, board) {
  if (Math.max(...rgb) <= 8) return '0,0,0,0'
  if (board) {
    for (const [k, p] of Object.entries(palette)) {
      if (k !== 'G' && p.every((v, j) => Math.abs(v * 0.5 - rgb[j]) <= 3)) return [...p, 128].join(',')
    }
  }
  return [...rgb, 255].join(',')
}

export function sampleImage(image, layout) {
  const { parts, clip } = layout
  const sx = image.width / clip.width,
    sy = image.height / clip.height
  assert(Math.abs(sx - sy) < 0.02 && sx > 0.45 && sx < 5, 'capture scale')
  const out = {}
  for (const [name, { x, y, w, h, dx, dy }] of Object.entries(parts)) {
    out[name] = Array.from({ length: w * h }, (_, i) => {
      const col = Math.floor((x - clip.x + ((i % w) + 0.5) * dx) * sx)
      const row = Math.floor((y - clip.y + (Math.floor(i / w) + 0.5) * dy) * sy)
      const offset = 4 * (row * image.width + col)
      const rgb = [...image.data.subarray(offset, offset + 3)]
      return compositeColor(rgb, name === 'board')
    })
  }
  return out
}

export async function compositor(page) {
  const layout = await page.evaluate(geometry)
  // Same PNG capture as a Playwright screenshot, restricted to this visible
  // rectangle. Ask Chrome to downsample before transfer. At least 8 px/cell.
  const { clip, pageX, pageY, dpr, parts } = layout
  const step = Math.min(...Object.values(parts).flatMap((p) => [p.dx, p.dy]))
  assert(step >= 8 && dpr >= 0.5 && dpr <= 5, 'unsupported canvas scale')
  const scale = Math.max(0.5, 8 / step) / dpr
  const capture = {
    format: 'png',
    captureBeyondViewport: false,
    optimizeForSpeed: true,
    clip: { ...clip, x: clip.x + pageX, y: clip.y + pageY, scale },
  }
  const client = await page.context().newCDPSession(page)
  return async () => {
    assert.deepEqual(await page.evaluate(geometry), layout, 'layout changed before capture')
    let timer
    const timeout = new Promise((_, reject) => {
      timer = setTimeout(() => reject(Error('capture timeout')), 1000)
    })
    const { data } = await Promise.race([
      client.send('Page.captureScreenshot', capture),
      timeout,
    ]).finally(() => clearTimeout(timer))
    assert.deepEqual(await page.evaluate(geometry), layout, 'layout changed')
    const png = PNG.sync.read(Buffer.from(data, 'base64'))
    assert(
      Math.abs(png.width - clip.width * scale * dpr) <= 2 &&
        Math.abs(png.height - clip.height * scale * dpr) <= 2,
      'unexpected capture dimensions',
    )
    return sampleImage(png, layout)
  }
}
