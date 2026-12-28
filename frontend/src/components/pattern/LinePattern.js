'use client'

import { useEffect, useRef } from 'react'
import { useTheme } from '@/contexts/ThemeContext'

const ROW = 26
const BAR = 9
const FADE_SECONDS = 1.6
const REACH = 46

/** Rows of bars, like lines of text on a page. */
function layOut(width, height) {
  const bars = []
  let seed = 7
  const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647
  for (let y = 12; y < height; y += ROW) {
    let x = 14
    while (x < width) {
      const w = 18 + random() * 74
      if (random() > 0.14) bars.push({ x, y, w, heat: 0 })
      x += w + 9
    }
  }
  return bars
}

/**
 * Background of faint text lines. Moving over it works like a highlighter, and
 * now and then a line lights up by itself. Fills its parent, which must be
 * positioned.
 */
export default function LinePattern() {
  const canvasRef = useRef(null)
  const { resolvedTheme } = useTheme()

  useEffect(() => {
    const canvas = canvasRef.current
    const host = canvas.parentElement
    const ctx = canvas.getContext('2d')
    const styles = getComputedStyle(document.documentElement)
    const token = (name) => styles.getPropertyValue(`--${name}`).trim()
    const base = `rgb(${token('line')} / 0.6)`
    const mark = token('mark')
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches

    let bars = []
    let frame = 0
    let last = 0
    let timer = 0
    let onScreen = false

    const draw = (now) => {
      frame = 0
      const dt = Math.min((now - last) / 1000, 0.05)
      last = now
      let warm = false

      ctx.clearRect(0, 0, canvas.clientWidth, canvas.clientHeight)
      for (const bar of bars) {
        ctx.fillStyle = base
        ctx.fillRect(bar.x, bar.y, bar.w, BAR)
        if (bar.heat > 0) {
          ctx.fillStyle = `rgb(${mark} / ${Math.min(1, bar.heat)})`
          ctx.fillRect(bar.x, bar.y, bar.w, BAR)
          bar.heat -= dt / FADE_SECONDS
          warm = true
        }
      }
      if (warm) request()
    }
    const request = () => {
      if (!frame) frame = requestAnimationFrame(draw)
    }

    const resize = () => {
      const ratio = Math.min(window.devicePixelRatio, 2)
      canvas.width = canvas.clientWidth * ratio
      canvas.height = canvas.clientHeight * ratio
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0)
      bars = layOut(canvas.clientWidth, canvas.clientHeight)
      request()
    }

    const handleMove = (event) => {
      const box = canvas.getBoundingClientRect()
      const x = event.clientX - box.left
      const y = event.clientY - box.top
      for (const bar of bars) {
        const dx = Math.max(bar.x - x, 0, x - bar.x - bar.w)
        if (dx < REACH / 2 && Math.abs(bar.y + BAR / 2 - y) < REACH / 2) bar.heat = 1.25
      }
      request()
    }

    const resizeObserver = new ResizeObserver(resize)
    resizeObserver.observe(canvas)
    const visibilityObserver = new IntersectionObserver(([entry]) => {
      onScreen = entry.isIntersecting
    })
    visibilityObserver.observe(canvas)

    if (!reducedMotion) {
      host.addEventListener('pointermove', handleMove)
      timer = setInterval(() => {
        if (!onScreen || document.hidden || !bars.length) return
        bars[Math.floor(Math.random() * bars.length)].heat = 1.25
        request()
      }, 700)
    }

    return () => {
      cancelAnimationFrame(frame)
      clearInterval(timer)
      host.removeEventListener('pointermove', handleMove)
      resizeObserver.disconnect()
      visibilityObserver.disconnect()
    }
  }, [resolvedTheme])

  return (
    <canvas ref={canvasRef} aria-hidden="true" className="pointer-events-none absolute inset-0 h-full w-full" />
  )
}
