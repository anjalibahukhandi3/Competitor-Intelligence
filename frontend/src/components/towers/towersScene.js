import {
  DirectionalLight,
  HemisphereLight,
  Mesh,
  MeshStandardMaterial,
  Vector3,
} from 'three'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { createStage, ease } from '@/components/three/stage'
import { createLabel } from './label'
import { CUT, RAISED, SAME, createGlass } from './materials'

const LOT = 2.5
const TALLEST = 3.7
const LOWEST = 0.35
const FLOOR = -1.75

/**
 * One glass tower per competitor, as tall as its price. The solid core inside is
 * as tall as the price was at the start: orange once the price went up, green once
 * it came down.
 *
 * towers:  [{ name, start }], start being the first price or null
 * add:     text for a free place at the end, or null
 * highest: the price that reaches the full height
 * onPoint: (index | null) => void, with towers.length for the free place
 * onPick:  (index) => void
 * onMove:  (x, y) => void, where the tower last pointed at or shown is on the canvas
 */
export function createTowers(canvas, options) {
  const { towers, add, highest, dark, fontFamily, onPoint, onPick, onMove } = options
  const places = towers.length + (add ? 1 : 0)
  const heightOf = (price) => (price === null ? LOWEST : Math.max(LOWEST, (price / highest) * TALLEST))

  let pointed = null
  let watched = null
  const where = new Vector3()

  const stage = createStage(canvas, {
    rest: { yaw: -0.32, pitch: 0.24 },
    width: places * LOT + 1.4,
    height: 7.4,
    sway: 0.05,
    follow: 0.12,
    shadows: true,
    onPoint: (object) => {
      const index = object?.userData.lot ?? null
      if (index === pointed) return
      pointed = index
      if (index !== null) watched = index
      onPoint?.(index)
    },
    onTap: (object) => object && onPick?.(object.userData.lot),
    onFrame: update,
  })

  const sky = new HemisphereLight('#ffffff', '#8fa0ff', 1)
  const sun = new DirectionalLight('#ffffff', 2.6)
  sun.position.set(-5, 9, 6)
  sun.castShadow = true
  sun.shadow.mapSize.set(1024, 1024)
  sun.shadow.radius = 6
  sun.shadow.normalBias = 0.05
  const reach = places * LOT
  Object.assign(sun.shadow.camera, { left: -reach, right: reach, top: reach, bottom: -reach, far: 40 })
  stage.scene.add(sky, sun)

  const floor = new Mesh(
    new RoundedBoxGeometry(places * LOT + 0.6, 0.3, 3.3, 5, 0.14),
    new MeshStandardMaterial({ roughness: 0.3, metalness: 0.1 })
  )
  floor.position.y = FLOOR - 0.15
  floor.receiveShadow = true
  stage.root.add(floor)

  const outer = new RoundedBoxGeometry(1.6, 1, 1.6, 6, 0.1)
  const inner = new RoundedBoxGeometry(0.8, 1, 0.8, 5, 0.09)
  const glass = createGlass()

  const items = Array.from({ length: places }, (_, lot) => {
    const tower = towers[lot]
    const x = (lot - (places - 1) / 2) * LOT
    const shell = new Mesh(outer, glass)
    const core = new Mesh(inner, new MeshStandardMaterial({ color: SAME, roughness: 0.35 }))
    const label = createLabel(fontFamily)
    shell.position.x = core.position.x = label.sprite.position.x = x
    shell.castShadow = core.castShadow = true
    shell.userData = core.userData = { pick: true, lot }
    core.visible = Boolean(tower) && tower.start !== null
    label.write(tower ? tower.name : add, '')
    shell.scale.y = core.scale.y = 0.01
    shell.position.y = core.position.y = label.sprite.position.y = FLOOR
    stage.root.add(core, shell, label.sprite)

    if (!tower) {
      // A plus sign on the free place.
      const white = new MeshStandardMaterial({ color: '#ffffff', roughness: 0.4 })
      for (const [w, d] of [[0.7, 0.16], [0.16, 0.7]]) {
        const bar = new Mesh(new RoundedBoxGeometry(w, 0.1, d, 3, 0.04), white)
        bar.position.set(x, FLOOR + LOWEST + 0.07, 0)
        bar.userData = { pick: true, lot }
        stage.root.add(bar)
      }
    }
    return {
      shell,
      core,
      label,
      height: 0.01,
      target: LOWEST,
      start: tower ? heightOf(tower.start) : 0,
      tint: SAME,
      wait: lot * 0.09,
      lift: 0,
      fade: 1,
      grown: 0,
    }
  })

  function update(dt) {
    items.forEach((item, index) => {
      item.wait -= dt
      if (item.wait > 0) return
      item.height = ease(item.height, item.target, dt, 6)
      item.grown = ease(item.grown, 1, dt, 4)
      item.lift = ease(item.lift, index === pointed ? 1 : 0, dt, 10)
      // The one pointed at stands out, the other names step back.
      item.fade = ease(item.fade, pointed === null || index === pointed ? 1 : 0.4, dt, 10)
      item.label.sprite.material.opacity = item.fade
      const start = Math.max(0.01, item.start * item.grown)
      const wide = 1 + item.lift * 0.09
      item.shell.scale.set(wide, item.height, wide)
      item.shell.position.y = FLOOR + item.height / 2
      item.core.scale.y = start
      item.core.position.y = FLOOR + 0.01 + start / 2
      item.core.rotation.y += dt * (0.2 + item.lift * 2) * (dt > 1 ? 0 : 1)
      item.core.material.color.lerp(item.tint, 1 - Math.exp(-5 * dt))
      item.label.sprite.position.y =
        FLOOR + Math.max(item.height, item.core.visible ? start : 0) + 0.25 + item.lift * 0.12
    })

    if (watched !== null && onMove) {
      items[watched].label.sprite.getWorldPosition(where)
      where.y += 0.9
      where.project(stage.camera)
      onMove(((where.x + 1) / 2) * canvas.clientWidth, ((1 - where.y) / 2) * canvas.clientHeight)
    }
  }

  function setDark(value) {
    floor.material.color.set(value ? '#2f47b4' : '#4a66dc')
    stage.scene.environmentIntensity = value ? 0.75 : 1
    sky.intensity = value ? 0.7 : 1.2
    stage.request()
  }

  setDark(dark)
  return {
    /** prices: [{ amount, text }], one per tower */
    show(prices) {
      prices.forEach(({ amount, text }, index) => {
        const item = items[index]
        const { name, start } = towers[index]
        item.target = heightOf(amount)
        item.tint = amount === null || amount === start ? SAME : amount > start ? RAISED : CUT
        item.label.write(name, text)
      })
      stage.request()
    },
    /** Moves the note to a tower. */
    watch(index) {
      watched = index
      stage.request()
    },
    setDark,
    dispose: stage.dispose,
  }
}
