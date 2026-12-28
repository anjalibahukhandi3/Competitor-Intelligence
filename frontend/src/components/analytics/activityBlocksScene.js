import {
  AmbientLight,
  BoxGeometry,
  CanvasTexture,
  Color,
  DirectionalLight,
  Mesh,
  MeshBasicMaterial,
  MeshLambertMaterial,
  PlaneGeometry,
  SRGBColorSpace,
} from 'three'
import { createStage, ease, themeColor } from '@/components/three/stage'

const STEP = 1
const BLOCK = 0.72
const MAX_HEIGHT = 2.4

function createLabel(text, color, fontFamily, align) {
  const canvas = document.createElement('canvas')
  canvas.width = 512
  canvas.height = 96
  const ctx = canvas.getContext('2d')
  ctx.font = `500 54px ${fontFamily}`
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
 * rows: [{ name, counts: [number] }], months: [{ short }]
 * onHover: ({ row, month } | null) => void
 */
export function createActivityBlocks(canvas, { rows, months, fontFamily, onHover }) {
  // Slightly off the text colour, so the light still shapes each side.
  const block = new Color(themeColor('ink')).lerp(new Color(themeColor('paper')), 0.14)
  const mark = new Color(themeColor('mark'))
  const flat = new Color(themeColor('line'))
  const muted = themeColor('muted')
  const max = Math.max(1, ...rows.flatMap((row) => row.counts))
  const left = (-(months.length - 1) * STEP) / 2
  const back = (-(rows.length - 1) * STEP) / 2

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
        mesh.position.y = mesh.scale.y / 2 - 0.8
        const color = mesh === hovered ? mark : mesh.userData.count ? block : flat
        mesh.material.color.lerp(color, 1 - Math.exp(-14 * dt))
      }
    },
    onPoint: hover,
    onTap: hover,
  })

  stage.scene.add(new AmbientLight(0xffffff, 2.1))
  const sun = new DirectionalLight(0xffffff, 2.2)
  sun.position.set(-3, 6, 5)
  stage.scene.add(sun)

  rows.forEach((row, rowIndex) => {
    const z = back + rowIndex * STEP
    row.counts.forEach((count, monthIndex) => {
      const mesh = new Mesh(
        new BoxGeometry(BLOCK, 1, BLOCK),
        new MeshLambertMaterial({ color: count ? block : flat })
      )
      mesh.position.set(left + monthIndex * STEP, 0, z)
      mesh.userData = { pick: true, row: rowIndex, month: monthIndex, count }
      stage.root.add(mesh)
      blocks.push({
        mesh,
        height: count ? (count / max) * MAX_HEIGHT : 0.05,
        delay: (rowIndex + monthIndex) * 0.05,
        state: { wait: 0, grown: 0 },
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
