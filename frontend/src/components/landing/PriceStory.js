'use client'

import { useEffect, useRef, useState } from 'react'
import { motion, useMotionValueEvent, useReducedMotion, useScroll, useTransform } from 'framer-motion'
import { useTheme } from '@/contexts/ThemeContext'
import { COMPANIES, amountIn } from './storyPrices'

/** shown: marks along the scroll for hidden, hidden, full, full, hidden, hidden. */
const CHAPTERS = [
  {
    shown: [0, 0.2, 0.26, 0.38, 0.44, 1],
    title: 'Fernhill adds $10 a seat',
    text: 'The glass grows to the new price. The solid core stays at the old one.',
    was: 'Team: $29 per seat',
    is: 'Team: $39 per seat',
  },
  {
    shown: [0, 0.46, 0.52, 0.64, 0.7, 1],
    side: 'right',
    title: 'Ledgerly comes down to $52',
    text: 'When a price drops, the old one sticks out at the top.',
    was: 'Pro: $60 per month',
    is: 'Pro: $52 per month',
  },
  {
    shown: [0, 0.8, 0.88, 1],
    title: 'A whole year, one row a month',
    text: 'Orange is a rise, green is a cut. Point at any block to read it.',
  },
]

function noteFor({ company, monthsAgo }) {
  const { name, plan } = COMPANIES[company]
  const now = new Date()
  const month = new Date(now.getFullYear(), now.getMonth() - monthsAgo)
  return `${name} ${plan} $${amountIn(COMPANIES[company], monthsAgo)}, ${month.toLocaleDateString('en-US', { month: 'long', year: 'numeric' })}`
}

/**
 * The top of the home page. The 3D towers stay in place while the page scrolls
 * past, and the camera moves from one price change to the next.
 * children: what stands beside the towers at the start
 */
export default function PriceStory({ children }) {
  const sectionRef = useRef(null)
  const holderRef = useRef(null)
  const noteRef = useRef(null)
  const sceneRef = useRef(null)
  const [pointed, setPointed] = useState(null)
  const { resolvedTheme } = useTheme()
  const isDark = resolvedTheme === 'dark'
  // Without motion the picture stands still and the chapters follow as text.
  const isStill = useReducedMotion()

  const { scrollYProgress } = useScroll({ target: sectionRef, offset: ['start start', 'end end'] })
  const introOpacity = useTransform(scrollYProgress, [0, 0.06, 0.16, 1], [1, 1, 0, 0])
  const introY = useTransform(scrollYProgress, [0, 0.06, 0.16, 1], [0, 0, -60, -60])
  const introEvents = useTransform(scrollYProgress, (value) => (value > 0.14 ? 'none' : 'auto'))

  useMotionValueEvent(scrollYProgress, 'change', (value) => {
    if (!isStill) sceneRef.current?.setProgress(value)
  })

  const latest = useRef({})
  useEffect(() => {
    latest.current = { isDark, isStill }
  })
  useEffect(() => sceneRef.current?.setTheme(isDark), [isDark])

  useEffect(() => {
    let cancelled = false
    const canvas = document.createElement('canvas')
    canvas.className = 'h-full w-full cursor-grab touch-pan-y active:cursor-grabbing'
    const holder = holderRef.current

    const start = async () => {
      try {
        // three.js is large, so it loads after the page is readable.
        const [{ createPriceStory }] = await Promise.all([import('./storyScene'), document.fonts.ready])
        if (cancelled) return
        holder.append(canvas)
        const scene = createPriceStory(canvas, {
          fontFamily: getComputedStyle(holder).fontFamily,
          onPoint: setPointed,
          onMove: (x, y) => {
            const note = noteRef.current
            if (!note) return
            const half = note.offsetWidth / 2 + 12
            const left = Math.min(Math.max(x, half), canvas.clientWidth - half)
            note.style.transform = `translate(${left}px, ${Math.max(y, note.offsetHeight + 90)}px) translate(-50%, -100%)`
          },
        })
        sceneRef.current = scene
        scene.setTheme(latest.current.isDark)
        scene.setProgress(latest.current.isStill ? 0 : scrollYProgress.get())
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
  }, [scrollYProgress])

  return (
    <section ref={sectionRef} className={`relative -mt-[4.75rem] bg-stage text-white ${isStill ? '' : 'h-[400svh]'}`}>
      <div className="stage sticky top-0 h-[100svh] min-h-[640px] overflow-hidden !rounded-none">
        <div
          ref={holderRef}
          role="img"
          aria-label="Glass towers for five example companies, as tall as their prices"
          className="absolute inset-0 font-sans"
        />
        <motion.div
          style={isStill ? undefined : { opacity: introOpacity, y: introY }}
          className="pointer-events-none relative mx-auto flex h-full max-w-[1440px] flex-col justify-start px-5 pt-28 sm:px-12 md:justify-center md:pt-16"
        >
          <motion.div style={{ '--events': isStill ? 'auto' : introEvents }} className="page [&_a]:[pointer-events:var(--events)]">
            {children}
          </motion.div>
        </motion.div>
        {!isStill &&
          CHAPTERS.map((chapter) => <Chapter key={chapter.title} chapter={chapter} progress={scrollYProgress} />)}
        <p className="pointer-events-none absolute bottom-4 right-4 rounded-control bg-stage px-3 py-1 text-sm sm:right-10">
          Example companies
        </p>
        <p
          ref={noteRef}
          aria-hidden="true"
          className={`pointer-events-none absolute left-0 top-0 w-max max-w-[17rem] rounded-control bg-white px-4 py-2 text-center text-[15px] font-semibold leading-snug text-mark-ink shadow-lg transition-opacity ${
            pointed ? 'opacity-100' : 'opacity-0'
          }`}
        >
          {pointed && noteFor(pointed)}
        </p>
      </div>
      {isStill && (
        <div className="mx-auto grid max-w-[1440px] gap-10 px-5 py-16 sm:px-12 md:grid-cols-3">
          {CHAPTERS.map((chapter) => (
            <ChapterText key={chapter.title} {...chapter} titleClass="text-3xl" />
          ))}
        </div>
      )}
    </section>
  )
}

function Chapter({ chapter, progress }) {
  // The last chapter has no end, so it stays.
  const steps = chapter.shown.length
  const opacity = useTransform(progress, chapter.shown, [0, 0, 1, 1, 0, 0].slice(0, steps))
  const y = useTransform(progress, chapter.shown, [70, 70, 0, 0, -50, -50].slice(0, steps))
  return (
    <div className={`pointer-events-none absolute inset-0 mx-auto flex max-w-[1440px] items-end px-5 pb-16 sm:px-12 md:items-center md:pb-0 ${
        chapter.side === 'right' ? 'md:justify-end' : ''
      }`}>
      <motion.div style={{ opacity, y }} className="max-w-[25rem]">
        <ChapterText {...chapter} titleClass="text-[30px] sm:text-[44px]" />
      </motion.div>
    </div>
  )
}

function ChapterText({ title, text, was, is, titleClass }) {
  return (
    <div>
      <h2 className={titleClass}>{title}</h2>
      <p className="mt-4 text-lg leading-relaxed">{text}</p>
      {was && (
        <p className="mt-5 flex flex-wrap items-center gap-3 font-medium">
          <s className="decoration-2 opacity-85">{was}</s>
          <span className="rounded-control bg-mark px-3 py-1 text-mark-ink">{is}</span>
        </p>
      )}
    </div>
  )
}
