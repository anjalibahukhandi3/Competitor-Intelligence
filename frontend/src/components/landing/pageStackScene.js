import {
  BoxGeometry,
  CanvasTexture,
  Group,
  Mesh,
  MeshBasicMaterial,
  PlaneGeometry,
  SRGBColorSpace,
} from 'three'
import { createStage, ease, themeColor } from '@/components/three/stage'
import { PAGE_URL, PAGE_VERSIONS } from './pageVersions'

// Texture pixels per scene unit, and the sheet size in units.
const PX = 260
const WIDTH = 3.4
const HEIGHT = 3.9
const THICKNESS = 0.05

// Vertical centre and height of each line on the page, in texture pixels.
const TITLE_LINE = { y: 235, height: 112 }
const planLine = (index) => ({ y: 445 + index * 190, height: 150 })

function drawTexture(width, height, paint) {
  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height
  paint(canvas.getContext('2d'))
  const texture = new CanvasTexture(canvas)
  texture.colorSpace = SRGBColorSpace
  texture.anisotropy = 8
  return texture
}

function createPainter(colors, fontFamily) {
  const text = (ctx, value, x, y, { size, weight = 400, color, align = 'left', strike }) => {
    ctx.font = `${weight} ${size}px ${fontFamily}`
    ctx.fillStyle = color
    ctx.textAlign = align
    ctx.textBaseline = 'middle'
    ctx.fillText(value, x, y)
    if (strike) {
      const w = ctx.measureText(value).width
      ctx.fillRect(align === 'right' ? x - w : x, y - 2, w, 4)
    }
    return ctx.measureText(value).width
  }

  const title = (ctx, version, y, color) =>
    text(ctx, version.title, 60, y, { size: 58, weight: 650, color })

  const plan = (ctx, item, y, { ink, muted }) => {
    text(ctx, item.name, 60, y - 24, { size: 40, weight: 650, color: ink })
    text(ctx, item.note, 60, y + 28, { size: 32, color: muted })
    const right = WIDTH * PX - 60
    const w = text(ctx, item.price, right, y, { size: 62, weight: 650, color: ink, align: 'right' })
    if (item.was) {
      text(ctx, item.was, right - w - 28, y, { size: 50, color: muted, align: 'right', strike: true })
    }
  }

  return {
    sheet: (version) =>
      drawTexture(WIDTH * PX, HEIGHT * PX, (ctx) => {
        const w = WIDTH * PX
        const h = HEIGHT * PX
        ctx.fillStyle = colors.paper
        ctx.fillRect(0, 0, w, h)
        ctx.strokeStyle = colors.edge
        ctx.lineWidth = 5
        ctx.strokeRect(2, 2, w - 4, h - 4)

        text(ctx, PAGE_URL, 60, 62, { size: 32, color: colors.muted })
        text(ctx, version.day, w - 60, 62, { size: 34, weight: 650, color: colors.ink, align: 'right' })
        ctx.fillStyle = colors.line
        ctx.fillRect(0, 118, w, 3)

        if (version.marked !== 'title') title(ctx, version, TITLE_LINE.y, colors.ink)
        version.plans.forEach((item, index) => {
          const { y } = planLine(index)
          ctx.fillStyle = colors.line
          ctx.fillRect(60, y - 95, w - 120, 3)
          if (version.marked !== item.id) plan(ctx, item, y, colors)
        })
      }),

    // The new line sits on its own yellow slab, which lifts off the page.
    slab: (version, line) =>
      drawTexture(WIDTH * PX, line.height, (ctx) => {
        ctx.fillStyle = colors.mark
        ctx.fillRect(0, 0, WIDTH * PX, line.height)
        const y = line.height / 2
        if (version.marked === 'title') {
          title(ctx, version, y, colors.markInk)
        } else {
          const item = version.plans.find(({ id }) => id === version.marked)
          plan(ctx, item, y, { ink: colors.markInk, muted: colors.markInk })
        }
      }),

    shadow: () =>
      drawTexture(256, 256, (ctx) => {
        ctx.filter = 'blur(18px)'
        ctx.fillStyle = 'rgba(0, 0, 0, 0.3)'
        ctx.fillRect(48, 48, 160, 160)
      }),
  }
}

function buildSheet(version, index, painter, colors) {
  const group = new Group()

  const face = new MeshBasicMaterial({ map: painter.sheet(version), transparent: true })
  const side = new MeshBasicMaterial({ color: colors.edge, transparent: true })
  const sheet = new Mesh(new BoxGeometry(WIDTH, HEIGHT, THICKNESS), [side, side, side, side, face, side])
  sheet.userData = { pick: true, index }

  const shade = new MeshBasicMaterial({ map: painter.shadow(), transparent: true, depthWrite: false })
  const shadow = new Mesh(new PlaneGeometry(WIDTH * 1.55, HEIGHT * 1.55), shade)
  shadow.position.set(0.12, -0.16, -0.12)
  group.add(shadow, sheet)

  const materials = [face, side, shade]
  let slab = null

  if (version.marked) {
    const line =
      version.marked === 'title'
        ? TITLE_LINE
        : planLine(version.plans.findIndex(({ id }) => id === version.marked))
    const front = new MeshBasicMaterial({ map: painter.slab(version, line), transparent: true })
    const rim = new MeshBasicMaterial({ color: colors.markSide, transparent: true })
    slab = new Mesh(
      new BoxGeometry(WIDTH + 0.16, line.height / PX, 0.09),
      [rim, rim, rim, rim, front, rim]
    )
    slab.position.y = HEIGHT / 2 - line.y / PX
    slab.userData = { pick: true, index }
    group.add(slab)
    materials.push(front, rim)
  }

  return { group, slab, materials }
}

/** Builds the stack. Returns { select(index), dispose() }. */
export function createPageStack(canvas, { fontFamily, initial, onSelect }) {
  const colors = {
    paper: themeColor('paper'),
    ink: themeColor('ink'),
    muted: themeColor('muted'),
    line: themeColor('line'),
    edge: themeColor('edge'),
    mark: themeColor('mark'),
    markInk: themeColor('mark-ink'),
    markSide: 'rgb(200, 166, 20)',
  }
  let selected = initial

  const stage = createStage(canvas, {
    rest: { yaw: -0.52, pitch: 0.16 },
    width: 6,
    height: 5.6,
    sway: 0.07,
    onFrame: (dt) => sheets.forEach((sheet, index) => place(sheet, index, dt)),
    onPoint: (object) => {
      canvas.style.cursor = object && object.userData.index !== selected ? 'pointer' : 'grab'
    },
    onTap: (object) => object && onSelect(object.userData.index),
  })

  // Older copies wait behind the chosen one. Newer ones drop out of the way.
  const place = ({ group, slab, materials, state }, index, dt) => {
    const depth = selected - index
    const isNewer = depth < 0
    const target = isNewer
      ? { x: -0.6, y: -4.6, z: 1.6, tilt: -0.9, opacity: 0 }
      : { x: depth * 0.36, y: depth * 0.17, z: -depth * 0.62, tilt: 0, opacity: 1 }

    for (const key of Object.keys(target)) state[key] = ease(state[key], target[key], dt, 6)
    group.position.set(state.x - 0.7, state.y - 0.15, state.z + 0.6)
    group.rotation.x = state.tilt
    group.visible = state.opacity > 0.02
    for (const material of materials) material.opacity = state.opacity

    if (slab) {
      state.lift = ease(state.lift, depth === 0 ? 0.42 : 0.05, dt, 4)
      slab.position.z = state.lift
    }
  }

  const painter = createPainter(colors, fontFamily)
  const sheets = PAGE_VERSIONS.map((version, index) => {
    const sheet = buildSheet(version, index, painter, colors)
    stage.root.add(sheet.group)
    // Starts spread out behind, so the stack gathers itself on load.
    return { ...sheet, state: { x: 1.5, y: 1, z: -4 - index, tilt: 0, opacity: 0, lift: 0.05 } }
  })
  stage.request()

  return {
    select(index) {
      selected = index
      stage.request()
    },
    dispose: stage.dispose,
  }
}
