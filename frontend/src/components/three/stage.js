import {
  Group,
  PerspectiveCamera,
  Raycaster,
  Scene,
  Vector2,
  WebGLRenderer,
} from 'three'

const clamp = (value, min, max) => Math.min(max, Math.max(min, value))

/** Moves a value towards its target at the same speed on any frame rate. */
export const ease = (current, target, dt, speed = 7) =>
  current + (target - current) * (1 - Math.exp(-speed * dt))

export const prefersReducedMotion = () =>
  window.matchMedia('(prefers-reduced-motion: reduce)').matches

/** Reads a colour token from globals.css, e.g. themeColor('ink'). */
export const themeColor = (name) =>
  `rgb(${getComputedStyle(document.documentElement)
    .getPropertyValue(`--${name}`)
    .trim()
    .split(/\s+/)
    .join(', ')})`

/**
 * A small WebGL scene that can be turned by dragging.
 *
 * Draws only while on screen. With reduced motion it draws only after input.
 * Throws if WebGL is unavailable, so callers can keep their plain version.
 *
 * rest:     { yaw, pitch } the angle it returns to when let go
 * width:    scene units that must fit across, so narrow canvases move back
 * onFrame:  (dt) => void, dt in seconds
 * onPoint:  (object | null, event) => void, the object under the pointer
 * onTap:    (object | null) => void
 */
export function createStage(canvas, { rest, width, height, sway = 0, onFrame, onPoint, onTap }) {
  const renderer = new WebGLRenderer({ canvas, alpha: true, antialias: true })
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))

  const scene = new Scene()
  const root = new Group()
  scene.add(root)

  const camera = new PerspectiveCamera(30, 1, 0.1, 100)
  const raycaster = new Raycaster()
  const reducedMotion = prefersReducedMotion()

  const turn = { yaw: rest.yaw, pitch: rest.pitch }
  const drag = { active: false, moved: false, x: 0, y: 0, yaw: 0, pitch: 0 }
  let frame = 0
  let last = 0
  let time = 0
  let onScreen = false

  const draw = (now) => {
    frame = 0
    const dt = reducedMotion ? 10 : Math.min((now - last) / 1000 || 0, 0.05)
    last = now
    time += dt

    const idle = reducedMotion ? 0 : Math.sin(time * 0.6) * sway
    turn.yaw = ease(turn.yaw, rest.yaw + drag.yaw + idle, dt, 8)
    turn.pitch = ease(turn.pitch, rest.pitch + drag.pitch, dt, 8)
    root.rotation.set(turn.pitch, turn.yaw, 0)

    onFrame?.(dt)
    renderer.render(scene, camera)
    if (!reducedMotion) request()
  }

  const request = () => {
    if (!frame && onScreen && !document.hidden) frame = requestAnimationFrame(draw)
  }

  const resize = () => {
    const { clientWidth: w, clientHeight: h } = canvas
    if (!w || !h) return
    renderer.setSize(w, h, false)
    camera.aspect = w / h
    const halfTan = Math.tan((camera.fov * Math.PI) / 360)
    camera.position.z = Math.max(height / 2 / halfTan, width / 2 / (halfTan * camera.aspect))
    camera.updateProjectionMatrix()
    request()
  }

  const pick = (event) => {
    const box = canvas.getBoundingClientRect()
    const point = new Vector2(
      ((event.clientX - box.left) / box.width) * 2 - 1,
      -((event.clientY - box.top) / box.height) * 2 + 1
    )
    raycaster.setFromCamera(point, camera)
    return raycaster.intersectObjects(root.children, true).find((hit) => hit.object.userData.pick)
      ?.object ?? null
  }

  const handleDown = (event) => {
    Object.assign(drag, { active: true, moved: false, x: event.clientX, y: event.clientY })
    canvas.setPointerCapture(event.pointerId)
  }
  const handleMove = (event) => {
    if (drag.active) {
      const dx = event.clientX - drag.x
      const dy = event.clientY - drag.y
      if (Math.abs(dx) + Math.abs(dy) > 5) drag.moved = true
      drag.yaw = clamp(dx * 0.008, -1.1, 1.1)
      drag.pitch = clamp(dy * 0.005, -0.45, 0.45)
    } else {
      onPoint?.(pick(event), event)
    }
    request()
  }
  const handleUp = (event) => {
    if (drag.active && !drag.moved && event.type === 'pointerup') onTap?.(pick(event))
    Object.assign(drag, { active: false, yaw: 0, pitch: 0 })
    request()
  }
  const handleLeave = () => {
    onPoint?.(null)
    request()
  }

  const listeners = {
    pointerdown: handleDown,
    pointermove: handleMove,
    pointerup: handleUp,
    pointercancel: handleUp,
    pointerleave: handleLeave,
  }
  for (const [type, handler] of Object.entries(listeners)) canvas.addEventListener(type, handler)
  document.addEventListener('visibilitychange', request)

  const resizeObserver = new ResizeObserver(resize)
  resizeObserver.observe(canvas)
  const visibilityObserver = new IntersectionObserver(([entry]) => {
    onScreen = entry.isIntersecting
    request()
  })
  visibilityObserver.observe(canvas)

  return {
    scene,
    root,
    request,
    dispose() {
      cancelAnimationFrame(frame)
      onScreen = false
      resizeObserver.disconnect()
      visibilityObserver.disconnect()
      document.removeEventListener('visibilitychange', request)
      for (const [type, handler] of Object.entries(listeners)) {
        canvas.removeEventListener(type, handler)
      }
      scene.traverse((object) => {
        object.geometry?.dispose()
        for (const material of [object.material ?? []].flat()) {
          material.map?.dispose()
          material.dispose()
        }
      })
      renderer.dispose()
      renderer.forceContextLoss()
    },
  }
}
