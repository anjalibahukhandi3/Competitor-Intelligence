'use client'

import { useRef } from 'react'
import { motion, useReducedMotion, useScroll, useTransform } from 'framer-motion'

/** One large statement that fills in word by word while scrolling past. */
export default function ScrollStatement({ text }) {
  const ref = useRef(null)
  const { scrollYProgress } = useScroll({ target: ref, offset: ['start 0.85', 'end 0.55'] })
  const words = text.split(' ')

  return (
    <section className="mx-auto max-w-[1440px] px-5 py-24 sm:px-12 sm:py-36">
      <p ref={ref} className="max-w-4xl font-display text-[24px] font-semibold leading-snug tracking-[-0.022em] sm:text-[40px]">
        {words.map((word, index) => (
          <Word key={index} progress={scrollYProgress} from={index / words.length} to={(index + 1) / words.length}>
            {word}
          </Word>
        ))}
      </p>
    </section>
  )
}

function Word({ progress, from, to, children }) {
  const opacity = useTransform(progress, [from, to], [0.22, 1])
  return <motion.span style={useReducedMotion() ? undefined : { opacity }}>{children} </motion.span>
}
