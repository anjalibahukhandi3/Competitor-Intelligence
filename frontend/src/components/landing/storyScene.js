import {
  DirectionalLight,
  HemisphereLight,
  InstancedMesh,
  MathUtils,
  Mesh,
  MeshPhysicalMaterial,
  MeshStandardMaterial,
  Object3D,
  PerspectiveCamera,
  PointLight,
  Vector3,
  Color,
} from 'three'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { createStage, ease, themeColor } from '@/components/three/stage'
import { createLabel } from '@/components/towers/label'
import { CUT, RAISED, SAME, createGlass } from '@/components/towers/materials'
import { COMPANIES, MONTHS, amountIn, priceAt } from './storyPrices'

const LOT = 2.6
const ROW = 1.9
const UNIT = 0.075
const PAST = new Color('#c9d4ff')

const xOf = (index) => (index - (COMPANIES.length - 1) / 2) * LOT

/**
 * Where the camera is in each part of the story, held from one mark to the other.
 * shift: how far the picture moves right and down, in parts of the canvas,
 * to leave room for the text. phone: the same for tall canvases, and far, how
 * much further back the camera stands.
 */
const SHOTS = [
  { from: 0, to: 0.08, eye: [10.5, 7.6, 25.5], look: [0, 2, 0], shift: [0.2, 0.04], phone: { far: 2, shift: [0, 0.27] } },
  { from: 0.24, to: 0.38, eye: [xOf(0) + 6.4, 4.6, 12], look: [xOf(0), 2, 0], shift: [0.18, 0.04], phone: { far: 1.35, shift: [0, -0.12] } },
  { from: 0.5, to: 0.64, eye: [xOf(4) + 3.6, 7.2, 13.4], look: [xOf(4), 2.4, 0], shift: [-0.14, 0.05], phone: { far: 1.55, shift: [0, -0.135] } },
  { from: 0.86, to: 1, eye: [23.5, 24.5, 17.5], look: [0, 0, -9.5], shift: [0.2, 0.01], phone: { far: 1.75, shift: [0, -0.16] } },
]

/**
 * The home page's 3D story: five glass towers, seen from closer as the page is
 * scrolled, and at the end a whole year of prices, one row per month.
 *
 * onPoint: ({ company, monthsAgo } | null) => void
 * onMove:  (x, y) => void, where the tower last pointed at is on the canvas
 */
export function createPriceStory(canvas, { fontFamily, onPoint, onMove }) {
  const camera = new PerspectiveCamera(30, 1, 0.1, 120)
  const eye = new Vector3()
  const look = new Vector3()
  const spare = new Vector3()
  const where = new Vector3()
  const size = { width: 1, height: 1 }
  let progress = 0
  let shown = 0
  let pointed = null

  const stage = createStage(canvas, {
    rest: { yaw: 0, pitch: 0 },
    sway: 0.02,
    follow: 0.07,
    shadows: true,
    camera,
    onResize: (width, height) => {
      Object.assign(size, { width, height })
      camera.aspect = width / height
    },
    onPoint: (object, instance) => {
      const next = !object
        ? null
        : object === past
          ? { company: instance % COMPANIES.length, monthsAgo: Math.floor(instance / COMPANIES.length) + 1 }
          : { company: object.userData.company, monthsAgo: 0 }
      if (next?.company === pointed?.company && next?.monthsAgo === pointed?.monthsAgo) return
      pointed = next
      onPoint(next)
    },
    onFrame: update,
  })

  const sky = new HemisphereLight('#ffffff', '#8fa0ff', 1.1)
  const sun = new DirectionalLight('#ffffff', 2.6)
  sun.position.set(-8, 14, 9)
  sun.target.position.set(0, 0, -8)
  sun.castShadow = true
  sun.shadow.mapSize.set(2048, 2048)
  sun.shadow.radius = 6
  sun.shadow.normalBias = 0.05
  Object.assign(sun.shadow.camera, { left: -20, right: 20, top: 20, bottom: -20, far: 60 })
  const lamp = new PointLight('#ffffff', 26, 12, 1.6)
  lamp.position.set(0, 3, 4)
  stage.scene.add(sky, sun, sun.target)
  stage.root.add(lamp)

  const depth = 3.2
  const floor = new Mesh(
    new RoundedBoxGeometry(COMPANIES.length * LOT + 0.8, 0.34, depth, 5, 0.16),
    new MeshStandardMaterial({ roughness: 0.22, metalness: 0.1 })
  )
  floor.position.y = -0.17
  floor.receiveShadow = true
  stage.root.add(floor)

  const outer = new RoundedBoxGeometry(1.65, 1, 1.65, 7, 0.12)
  const inner = new RoundedBoxGeometry(0.82, 1, 0.82, 5, 0.09)
  const glass = createGlass({ thickness: 0.3, ior: 1.12, attenuationDistance: 3.5 })
  const towers = COMPANIES.map((company, index) => {
    const shell = new Mesh(outer, glass)
    const core = new Mesh(inner, new MeshStandardMaterial({ color: SAME, roughness: 0.3 }))
    const label = createLabel(fontFamily)
    for (const part of [shell, core, label.sprite]) part.position.x = xOf(index)
    shell.castShadow = core.castShadow = true
    shell.userData = core.userData = { pick: true, company: index }
    stage.root.add(core, shell, label.sprite)
    return { company, shell, core, label, height: 0.01, core0: 0.01, wait: index * 0.12 }
  })

  // The months before this one, a row each, nearest first.
  const rows = MONTHS - 1
  const past = new InstancedMesh(
    new RoundedBoxGeometry(1.5, 1, 1.3, 4, 0.1),
    new MeshPhysicalMaterial({ transparent: true, opacity: 0.84, roughness: 0.12, envMapIntensity: 1.2, clearcoat: 1 }),
    rows * COMPANIES.length
  )
  past.userData = { pick: true }
  past.castShadow = past.receiveShadow = true
  past.frustumCulled = false
  const bars = Array.from({ length: past.count }, (_, i) => {
    const row = Math.floor(i / COMPANIES.length) + 1
    const company = COMPANIES[i % COMPANIES.length]
    const amount = amountIn(company, row)
    const earlier = row < rows ? amountIn(company, row + 1) : amount
    past.setColorAt(i, amount > earlier ? RAISED : amount < earlier ? CUT : PAST)
    return { x: xOf(i % COMPANIES.length), row, height: amount * UNIT }
  })
  stage.root.add(past)

  const now = new Date()
  const months = Array.from({ length: MONTHS }, (_, row) => {
    const label = createLabel(fontFamily)
    label.write(new Date(now.getFullYear(), now.getMonth() - row).toLocaleDateString('en-US', { month: 'short' }), '')
    label.sprite.position.set(xOf(COMPANIES.length - 1) + 2.3, -0.55, -row * ROW)
    label.sprite.scale.multiplyScalar(0.95)
    stage.root.add(label.sprite)
    return label.sprite
  })

  const helper = new Object3D()

  function moveCamera() {
    const isTall = size.width < size.height
    const next = Math.max(1, SHOTS.findIndex(({ to }) => shown <= to))
    const [a, b] = [SHOTS[next - 1], SHOTS[next]]
    const t = MathUtils.smootherstep(shown, a.to, b.from)
    eye.set(...a.eye).lerp(spare.set(...b.eye), t)
    look.set(...a.look).lerp(spare.set(...b.look), t)
    const far = isTall ? MathUtils.lerp(a.phone.far, b.phone.far, t) : Math.max(1, 1.55 / camera.aspect)
    camera.position.copy(eye).sub(look).multiplyScalar(far).add(look)
    camera.lookAt(look)
    const [from, to] = isTall ? [a.phone.shift, b.phone.shift] : [a.shift, b.shift]
    const { width, height } = size
    camera.setViewOffset(
      width,
      height,
      -MathUtils.lerp(from[0], to[0], t) * width,
      -MathUtils.lerp(from[1], to[1], t) * height,
      width,
      height
    )
  }

  function update(dt, time) {
    shown = ease(shown, progress, dt, 7)
    moveCamera()

    const year = MathUtils.clamp((shown - 0.64) / 0.24, 0, 1)
    for (const [index, tower] of towers.entries()) {
      tower.wait -= dt
      if (tower.wait > 0) {
        tower.shell.scale.y = tower.core.scale.y = 0.01
        continue
      }
      const { amount, before } = priceAt(tower.company, shown)
      const isPointed = pointed?.company === index && pointed.monthsAgo === 0
      tower.height = ease(tower.height, amount * UNIT, dt, 5)
      tower.core0 = ease(tower.core0, before * UNIT, dt, 5)
      const wide = ease(tower.shell.scale.x, isPointed ? 1.07 : 1, dt, 10)
      tower.shell.scale.set(wide, tower.height, wide)
      tower.shell.position.y = tower.height / 2 + 0.01
      tower.core.scale.y = tower.core0
      tower.core.position.y = tower.core0 / 2 + 0.02
      tower.core.rotation.y = time * 0.25 + index
      const tint = amount === before ? SAME : amount > before ? RAISED : CUT
      tower.core.material.color.lerp(tint, 1 - Math.exp(-4 * dt))
      tower.label.write(tower.company.name, `${tower.company.plan} $${amount}`)
      // With the whole year behind them, the names move down to the front edge.
      const above = Math.max(tower.height, tower.core0) + 0.22
      tower.label.sprite.position.y = MathUtils.lerp(above, -1, year)
      tower.label.sprite.position.z = year * 2.6
    }

    floor.scale.z = 1 + (year * rows * ROW) / depth
    floor.position.z = (-year * rows * ROW) / 2
    past.visible = year > 0
    if (past.visible) {
      bars.forEach(({ x, row, height }, i) => {
        const grown = MathUtils.smoothstep(year * 1.9 - (row / rows) * 0.9, 0, 1)
        const isPointed = pointed?.monthsAgo === row && pointed.company === i % COMPANIES.length
        const tall = Math.max(0.001, height * grown)
        helper.position.set(x, tall / 2 + 0.01, -row * ROW)
        helper.scale.set(isPointed ? 1.12 : 1, tall, isPointed ? 1.12 : 1)
        helper.updateMatrix()
        past.setMatrixAt(i, helper.matrix)
      })
      past.instanceMatrix.needsUpdate = true
      past.computeBoundingSphere()
    }
    months.forEach((sprite, row) => {
      sprite.material.opacity = MathUtils.clamp(year * 1.9 - (row / rows) * 0.9, 0, 1)
      sprite.visible = sprite.material.opacity > 0.01
    })

    if (pointed) {
      const { company, monthsAgo } = pointed
      where.set(xOf(company), amountIn(COMPANIES[company], monthsAgo) * UNIT + (monthsAgo ? 0.3 : 1.2), -monthsAgo * ROW)
      lamp.position.x = ease(lamp.position.x, where.x, dt, 5)
      lamp.position.z = ease(lamp.position.z, where.z + 2.6, dt, 5)
      stage.root.localToWorld(where).project(camera)
      onMove(((where.x + 1) / 2) * size.width, ((1 - where.y) / 2) * size.height)
    }
  }

  return {
    setProgress(value) {
      progress = value
      stage.request()
    },
    /** Takes the panel's colour, which differs between the themes. */
    setTheme(isDark) {
      stage.scene.background = new Color(themeColor('stage'))
      floor.material.color.set(isDark ? '#2f47b4' : '#4a66dc')
      stage.scene.environmentIntensity = isDark ? 0.75 : 1
      sky.intensity = isDark ? 0.7 : 1.1
      stage.request()
    },
    dispose() {
      past.dispose()
      stage.dispose()
    },
  }
}
