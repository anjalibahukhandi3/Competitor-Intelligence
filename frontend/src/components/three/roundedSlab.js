import { ExtrudeGeometry, Shape } from 'three'

/**
 * A flat slab with rounded corners, centred on the origin and facing +z.
 * Material 0 covers the front, with the texture stretched edge to edge.
 * Material 1 covers the back and the rim.
 */
export function roundedSlab(width, height, depth, radius) {
  const x = width / 2
  const y = height / 2
  const shape = new Shape()
    .moveTo(radius - x, -y)
    .lineTo(x - radius, -y)
    .quadraticCurveTo(x, -y, x, radius - y)
    .lineTo(x, y - radius)
    .quadraticCurveTo(x, y, x - radius, y)
    .lineTo(radius - x, y)
    .quadraticCurveTo(-x, y, -x, y - radius)
    .lineTo(-x, radius - y)
    .quadraticCurveTo(-x, -y, radius - x, -y)

  const geometry = new ExtrudeGeometry(shape, { depth, bevelEnabled: false, curveSegments: 6 })
  geometry.translate(0, 0, -depth / 2)

  const { position, uv } = geometry.attributes
  for (let i = 0; i < uv.count; i++) {
    uv.setXY(i, position.getX(i) / width + 0.5, position.getY(i) / height + 0.5)
  }

  // three puts the back and then the front in the first group.
  const [{ count: faces }, rim] = geometry.groups
  geometry.clearGroups()
  geometry.addGroup(0, faces / 2, 1)
  geometry.addGroup(faces / 2, faces / 2, 0)
  geometry.addGroup(rim.start, rim.count, 1)
  return geometry
}
