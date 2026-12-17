// Runs in the browser. No references to game objects, network or storage.
// Only sample visible centres in the three documented UI canvases.
export function pixels(metadataOnly = false) {
  function read(id, cols, rows, size) {
    const src = document.getElementById(id)
    if (
      !src ||
      !src.checkVisibility() ||
      src.height !== size * rows ||
      src.width < cols * size ||
      src.width >= size * (cols + 1)
    )
      throw Error('canvas geometry: ' + id)
    const box = src.getBoundingClientRect()
    if (box.left < 0 || box.top < 0 || box.bottom > innerHeight || box.right > innerWidth)
      throw Error('clipped canvas: ' + id)
    const c = document.createElement('canvas')
    c.width = cols
    c.height = rows
    const ctx = c.getContext('2d', { willReadFrequently: true })
    ctx.imageSmoothingEnabled = false
    ctx.drawImage(src, 0, 0, cols * size, rows * size, 0, 0, cols, rows)
    const data = ctx.getImageData(0, 0, cols, rows).data
    return Array.from({ length: cols * rows }, (_, i) =>
      Array.from(data.subarray(i * 4, i * 4 + 4)).join(','),
    )
  }
  const size = document.getElementById('myCanvas').height / 20
  if (!Number.isInteger(size) || size < 8) throw Error('bad scaling')
  const counter = document.getElementById('lrem')
  const remaining =
    counter?.checkVisibility() && /^\d+$/.test(counter.innerText.trim())
      ? Number(counter.innerText)
      : null
  const caption =
    Array.from(document.querySelectorAll('#stage .gCapt'))
      .find((el) => el.checkVisibility({ opacityProperty: true, visibilityProperty: true }))
      ?.innerText.trim() ?? ''
  if (metadataOnly) return { remaining, caption }
  return {
    remaining,
    caption,
    board: read('myCanvas', 10, 20, size),
    next: read('queueCanvas', 4, 15, size),
    hold: read('holdCanvas', 4, 4, size),
  }
}
