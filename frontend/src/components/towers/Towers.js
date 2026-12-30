'use client'

import { useEffect, useRef } from 'react'
import { useTheme } from '@/contexts/ThemeContext'

/**
 * The 3D glass towers. Fills its parent, which must be positioned.
 *
 * It is a picture of prices the page also has in text, so nothing is lost where
 * WebGL is unavailable. towers and add rebuild it, so keep them stable.
 *
 * towers: [{ name, start }], prices: [{ amount, text }] in the same order
 * note:   { index, text } shown over a tower, or null
 */
export default function Towers({ towers, add = null, highest, prices, note, isLive = true, label, onPoint, onPick }) {
  const holderRef = useRef(null)
  const noteRef = useRef(null)
  const sceneRef = useRef(null)
  const { resolvedTheme } = useTheme()
  const isDark = resolvedTheme === 'dark'

  // Read when something happens, so new handlers don't rebuild the scene.
  const latest = useRef({})
  useEffect(() => {
    latest.current = { isDark, prices, onPoint, onPick }
    sceneRef.current?.setDark(isDark)
  })
  useEffect(() => sceneRef.current?.show(prices), [prices])
  useEffect(() => {
    if (note) sceneRef.current?.watch(note.index)
  }, [note])

  useEffect(() => {
    let cancelled = false
    const canvas = document.createElement('canvas')
    canvas.className = 'h-full w-full cursor-grab touch-pan-y'
    const holder = holderRef.current

    const start = async () => {
      try {
        // three.js is large, so it loads after the page is readable.
        const [{ createTowers }] = await Promise.all([import('./towersScene'), document.fonts.ready])
        if (cancelled) return
        holder.append(canvas)
        sceneRef.current = createTowers(canvas, {
          towers,
          add,
          highest,
          dark: latest.current.isDark,
          fontFamily: getComputedStyle(holder).fontFamily,
          onPoint: (index) => {
            canvas.style.cursor = index === null ? 'grab' : 'pointer'
            latest.current.onPoint?.(index)
          },
          onPick: (index) => latest.current.onPick?.(index),
          onMove: (x, y) => {
            const bubble = noteRef.current
            if (!bubble) return
            const half = bubble.offsetWidth / 2 + 12
            const left = Math.min(Math.max(x, half), canvas.clientWidth - half)
            bubble.style.transform = `translate(${left}px, ${Math.max(y, bubble.offsetHeight)}px) translate(-50%, -100%)`
          },
        })
        sceneRef.current.show(latest.current.prices)
        canvas.classList.add('pop')
      } catch (err) {
        console.warn('3D view unavailable:', err)
        canvas.remove()
      }
    }

    start()
    return () => {
      cancelled = true
      sceneRef.current?.dispose()
      sceneRef.current = null
      canvas.remove()
    }
  }, [towers, add, highest])

  return (
    <div className="absolute inset-0">
      <div ref={holderRef} role="img" aria-label={label} className="h-full w-full font-sans" />
      <p
        ref={noteRef}
        aria-live={isLive ? 'polite' : 'off'}
        className={`pointer-events-none absolute left-0 top-0 w-max max-w-[17rem] rounded-control bg-white px-4 py-2 text-center text-[15px] font-semibold leading-snug text-mark-ink shadow-lg transition-opacity ${
          note ? 'opacity-100' : 'opacity-0'
        }`}
      >
        {note?.text}
      </p>
    </div>
  )
}
