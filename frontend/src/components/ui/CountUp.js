'use client'

import { useEffect, useRef } from 'react'

const DURATION = 700

/** Counts up to a number once. Anything that isn't a number shows as it is. */
export default function CountUp({ value }) {
  const ref = useRef(null)

  useEffect(() => {
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    if (typeof value !== 'number' || reducedMotion) return

    const start = performance.now()
    let frame = 0
    const step = (now) => {
      const progress = Math.min(1, Math.max(0, (now - start) / DURATION))
      if (ref.current) ref.current.textContent = Math.round(value * (1 - (1 - progress) ** 3))
      if (progress < 1) frame = requestAnimationFrame(step)
    }
    frame = requestAnimationFrame(step)
    return () => {
      cancelAnimationFrame(frame)
    }
  }, [value])

  return <span ref={ref}>{value}</span>
}
