import {
  Group,
  PCFSoftShadowMap,
  PMREMGenerator,
  PerspectiveCamera,
  Raycaster,
  Scene,
  Vector2,
  WebGLRenderer,
} from 'three'
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js'
import { prefersReducedMotion } from '@/utils/motion'

const clamp = (value, min, max) => Math.min(max, Math.max(min, value))

/** Moves a value towards its target at the same speed on any frame rate. */
export const ease = (current, target, dt, speed = 7) =>
  current + (target - current) * (1 - Math.exp(-speed * dt))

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
 * follow:   how far, in radians, it turns towards the pointer anywhere on the page
 * camera:   an own camera, which onResize(width, height) then has to fit
 * shadows:  true to draw shadows
 * onFrame:  (dt, time) => void, in seconds
 * onPoint:  (object | null, instanceId) => void, the object under the pointer
 * onTap:    (object | null) => void
 */
export function createStage(canvas, options) {
  const { rest, width, height, sway = 0, follow = 0, shadows = false } = options
  const { onResize, onFrame, onPoint, onTap } = options
  const renderer = new WebGLRenderer({ canvas, alpha: true, antialias: true })
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))

  renderer.shadowMap.enabled = shadows
  renderer.shadowMap.type = PCFSoftShadowMap

  const scene = new Scene()
  const root = new Group()
  // A plain lit room, so glossy materials have something to reflect.
  const generator = new PMREMGenerator(renderer)
  const reflections = generator.fromScene(new RoomEnvironment(), 0.04)
  scene.environment = reflections.texture
  generator.dispose()
  scene.add(root)

  const camera = options.camera ?? new PerspectiveCamera(30, 1, 0.1, 100)
  const raycaster = new Raycaster()
  const reducedMotion = prefersReducedMotion()

  const turn = { yaw: rest.yaw, pitch: rest.pitch }
  const drag = { active: false, moved: false, x: 0, y: 0, yaw: 0, pitch: 0 }
  const gaze = { x: 0, y: 0 }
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
    turn.yaw = ease(turn.yaw, rest.yaw + drag.yaw + idle + gaze.x * follow, dt, 8)
    turn.pitch = ease(turn.pitch, rest.pitch + drag.pitch + gaze.y * follow * 0.6, dt, 8)
    root.rotation.set(turn.pitch, turn.yaw, 0)

    onFrame?.(dt, reducedMotion ? 0 : time)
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
    if (onResize) {
      onResize(w, h)
    } else {
      camera.aspect = w / h
      const halfTan = Math.tan((camera.fov * Math.PI) / 360)
      camera.position.z = Math.max(height / 2 / halfTan, width / 2 / (halfTan * camera.aspect))
      camera.updateProjectionMatrix()
    }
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
      const hit = pick(event)
      onPoint?.(hit?.object ?? null, hit?.instanceId)
    }
    request()
  }
  const handleUp = (event) => {
    if (drag.active && !drag.moved && event.type === 'pointerup') onTap?.(pick(event)?.object ?? null)
    Object.assign(drag, { active: false, yaw: 0, pitch: 0 })
    request()
  }
  const handleLeave = () => {
    onPoint?.(null)
    request()
  }

  const handleGaze = (event) => {
    gaze.x = (event.clientX / window.innerWidth) * 2 - 1
    gaze.y = (event.clientY / window.innerHeight) * 2 - 1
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
  if (follow && !reducedMotion) window.addEventListener('pointermove', handleGaze)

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
    camera,
    request,
    dispose() {
      cancelAnimationFrame(frame)
      onScreen = false
      resizeObserver.disconnect()
      visibilityObserver.disconnect()
      document.removeEventListener('visibilitychange', request)
      window.removeEventListener('pointermove', handleGaze)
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
      reflections.dispose()
      renderer.dispose()
      renderer.forceContextLoss()
    },
  }
}
