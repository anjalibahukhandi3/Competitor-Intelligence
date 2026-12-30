import {
  CanvasTexture,
  Color,
  DirectionalLight,
  Mesh,
  MeshBasicMaterial,
  MeshStandardMaterial,
  PlaneGeometry,
  SRGBColorSpace,
} from 'three'
import { roundedSlab } from '@/components/three/roundedSlab'
import { createStage, ease, themeColor } from '@/components/three/stage'

const STEP = 1
const BLOCK = 0.72
const MAX_HEIGHT = 2.4

/** Reads a CSS colour such as var(--chart-1) as three can use it. */
const resolveColour = (value) =>
  value.startsWith('var(')
    ? getComputedStyle(document.documentElement).getPropertyValue(value.slice(4, -1)).trim()
    : value

function createLabel(text, color, fontFamily, align) {
  const canvas = document.createElement('canvas')
  canvas.width = 512
  canvas.height = 96
  const ctx = canvas.getContext('2d')
  ctx.font = `600 54px ${fontFamily}`
  ctx.fillStyle = color
  ctx.textAlign = align
  ctx.textBaseline = 'middle'
  const x = { left: 0, center: 256, right: 512 }[align]
  ctx.fillText(text.length > 17 ? `${text.slice(0, 16)}…` : text, x, 48, 512)
  const map = new CanvasTexture(canvas)
  map.colorSpace = SRGBColorSpace
  map.anisotropy = 8
  const label = new Mesh(
    new PlaneGeometry(2.4, 0.45),
    new MeshBasicMaterial({ map, transparent: true, depthWrite: false })
  )
  label.rotation.x = -Math.PI / 2
  return label
}

/**
 * One block per competitor and month, as tall as its number of changes.
 * rows: [{ name, colour, counts: [number] }], months: [{ short }]
 * onHover: ({ row, month } | null) => void
 */
export function createActivityBlocks(canvas, { rows, months, fontFamily, onHover }) {
  const flat = new Color(themeColor('line'))
  const muted = themeColor('muted')
  const max = Math.max(1, ...rows.flatMap((row) => row.counts))
  const left = (-(months.length - 1) * STEP) / 2
  const back = (-(rows.length - 1) * STEP) / 2

  // Stood on end, so the blocks keep round corners at any height.
  const footprint = roundedSlab(BLOCK, BLOCK, 1, 0.2).rotateX(-Math.PI / 2)
  footprint.clearGroups()
  const blocks = []
  let hovered = null

  const hover = (object) => {
    if (object === hovered) return
    hovered = object
    onHover(object ? { row: object.userData.row, month: object.userData.month } : null)
  }

  const stage = createStage(canvas, {
    rest: { yaw: -0.5, pitch: 0.55 },
    width: months.length * STEP + 3.6,
    height: Math.max(5.4, rows.length * 0.85 + 2.9),
    sway: 0.04,
    onFrame: (dt) => {
      for (const { mesh, height, delay, state } of blocks) {
        state.wait += dt
        if (state.wait > delay) state.grown = ease(state.grown, 1, dt, 5)
        mesh.scale.y = Math.max(0.001, height * state.grown)
        const isHovered = mesh === hovered
        state.lift = ease(state.lift, isHovered ? 1 : 0, dt, 12)
        mesh.scale.x = mesh.scale.z = 1 + state.lift * 0.14
        mesh.position.y = mesh.scale.y / 2 - 0.8 + state.lift * 0.12
        mesh.material.emissiveIntensity = state.lift * 0.35
      }
    },
    follow: 0.1,
    shadows: true,
    onPoint: hover,
    onTap: hover,
  })

  const sun = new DirectionalLight(0xffffff, 2.4)
  sun.position.set(-3, 6, 5)
  sun.castShadow = true
  sun.shadow.mapSize.set(1024, 1024)
  sun.shadow.normalBias = 0.03
  stage.scene.environmentIntensity = 0.4
  stage.scene.add(sun)

  rows.forEach((row, rowIndex) => {
    const colour = resolveColour(row.colour)
    const z = back + rowIndex * STEP
    row.counts.forEach((count, monthIndex) => {
      const mesh = new Mesh(
        footprint,
        new MeshStandardMaterial({
          color: count ? colour : flat,
          emissive: colour,
          emissiveIntensity: 0,
          roughness: 0.3,
        })
      )
      mesh.position.set(left + monthIndex * STEP, 0, z)
      mesh.castShadow = mesh.receiveShadow = true
      mesh.userData = { pick: true, row: rowIndex, month: monthIndex, count }
      stage.root.add(mesh)
      blocks.push({
        mesh,
        height: count ? (count / max) * MAX_HEIGHT : 0.05,
        delay: (rowIndex + monthIndex) * 0.05,
        state: { wait: 0, grown: 0, lift: 0 },
      })
    })

    const label = createLabel(row.name, muted, fontFamily, 'left')
    label.position.set(-left + 0.6 + 1.2, -0.79, z)
    stage.root.add(label)
  })

  months.forEach((month, index) => {
    const label = createLabel(month.short, muted, fontFamily, 'center')
    label.position.set(left + index * STEP, -0.79, -back + 0.75)
    stage.root.add(label)
  })

  stage.request()
  return stage
}
