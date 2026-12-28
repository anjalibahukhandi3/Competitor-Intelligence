'use client'

import { useEffect, useRef } from 'react'

/** Slides its content up the first time it scrolls into view. */
export default function Reveal({ children, className = '' }) {
  const ref = useRef(null)

  useEffect(() => {
    const element = ref.current
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    // Content already on screen stays put, and it is never hidden without JavaScript.
    if (reducedMotion || element.getBoundingClientRect().top < window.innerHeight) return

    element.classList.add('reveal-waiting')
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (!entry.isIntersecting) return
        element.classList.remove('reveal-waiting')
        observer.disconnect()
      },
      { rootMargin: '0px 0px -12% 0px' }
    )
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  return (
    <div ref={ref} className={`reveal ${className}`}>
      {children}
    </div>
  )
}
