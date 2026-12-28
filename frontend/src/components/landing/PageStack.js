'use client'

import { useEffect, useRef, useState } from 'react'
import { useTheme } from '@/contexts/ThemeContext'
import PageChange from './PageChange'
import { PAGE_VERSIONS } from './pageVersions'

const LAST = PAGE_VERSIONS.length - 1

/**
 * A week of saved copies of one page, as a 3D stack. Drag to turn it, pick a day
 * to bring that copy forward. Shows a flat example where WebGL is unavailable.
 */
export default function PageStack({ className = '' }) {
  const canvasRef = useRef(null)
  const stackRef = useRef(null)
  const [selected, setSelected] = useState(LAST)
  const selectedRef = useRef(LAST)
  const [failed, setFailed] = useState(false)
  const { resolvedTheme } = useTheme()

  useEffect(() => {
    let cancelled = false

    const start = async () => {
      try {
        // three.js is large, so it loads after the page is readable.
        const [{ createPageStack }] = await Promise.all([
          import('./pageStackScene'),
          document.fonts.ready,
        ])
        if (cancelled) return
        stackRef.current = createPageStack(canvasRef.current, {
          fontFamily: getComputedStyle(document.body).fontFamily,
          initial: selectedRef.current,
          onSelect: setSelected,
        })
      } catch (err) {
        console.warn('3D view unavailable:', err)
        if (!cancelled) setFailed(true)
      }
    }

    start()
    return () => {
      cancelled = true
      stackRef.current?.dispose()
      stackRef.current = null
    }
  }, [resolvedTheme])

  useEffect(() => {
    selectedRef.current = selected
    stackRef.current?.select(selected)
  }, [selected])

  if (failed) {
    return (
      <div className={`flex items-center justify-center p-6 ${className}`}>
        <PageChange />
      </div>
    )
  }

  return (
    <div className={`flex flex-col ${className}`}>
      {/* The key gives each theme a fresh canvas, since a disposed one can't be reused. */}
      <canvas
        key={resolvedTheme}
        ref={canvasRef}
        role="img"
        aria-label="Saved copies of a competitor's pricing page, stacked by day"
        className="min-h-0 w-full flex-1 cursor-grab touch-pan-y active:cursor-grabbing"
      />

      <div className="mx-auto w-full max-w-md px-5 pb-8">
        <div role="group" aria-label="Day" className="grid grid-cols-5 border border-edge bg-paper">
          {PAGE_VERSIONS.map(({ day }, index) => (
            <button
              key={day}
              type="button"
              aria-pressed={selected === index}
              onClick={() => setSelected(index)}
              className={`min-h-11 text-sm font-medium transition-colors ${
                selected === index ? 'bg-ink text-paper' : 'hover:bg-panel'
              }`}
            >
              {day}
            </button>
          ))}
        </div>
        <p aria-live="polite" className="mt-2 bg-panel px-2 py-1 text-center">
          {PAGE_VERSIONS[selected].found}
          <span className="block text-[13px] text-muted">Example page. Drag to turn it.</span>
        </p>
      </div>
    </div>
  )
}
