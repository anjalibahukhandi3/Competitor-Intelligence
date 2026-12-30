import { CanvasTexture, SRGBColorSpace, Sprite, SpriteMaterial } from 'three'

/** Two lines of text that always face the viewer. */
export function createLabel(fontFamily) {
  const canvas = document.createElement('canvas')
  canvas.width = 768
  canvas.height = 224
  const ctx = canvas.getContext('2d')
  const map = new CanvasTexture(canvas)
  map.colorSpace = SRGBColorSpace
  map.anisotropy = 8
  const sprite = new Sprite(
    new SpriteMaterial({ map, transparent: true, depthTest: false, depthWrite: false, toneMapped: false })
  )
  sprite.scale.set(2.57, 0.75, 1)
  sprite.center.set(0.5, 0)
  sprite.renderOrder = 9

  let written = ''
  const write = (name, text) => {
    if (written === name + text) return
    written = name + text
    ctx.clearRect(0, 0, 768, 224)
    ctx.fillStyle = '#ffffff'
    ctx.textAlign = 'center'
    ctx.font = `700 88px ${fontFamily}`
    ctx.fillText(name.length > 13 ? `${name.slice(0, 12)}…` : name, 384, 96, 760)
    ctx.font = `500 72px ${fontFamily}`
    ctx.fillText(text, 384, 188, 760)
    map.needsUpdate = true
  }
  return { sprite, write }
}
