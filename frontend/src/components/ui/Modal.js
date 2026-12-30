'use client'

import { useEffect, useId, useRef } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { X } from 'lucide-react'

export default function Modal({
  isOpen,
  onClose,
  title,
  subtitle,
  children,
  maxWidth = 'max-w-lg',
}) {
  const titleId = useId()
  const panelRef = useRef(null)

  // Callers pass a new onClose on every render. Reading it from a ref keeps the
  // effect below from re-running, which would move focus while someone types.
  const onCloseRef = useRef(onClose)
  useEffect(() => {
    onCloseRef.current = onClose
  })

  useEffect(() => {
    if (!isOpen) return

    const previouslyFocused = document.activeElement
    const handleKeyDown = (e) => {
      if (e.key === 'Escape') onCloseRef.current()
    }

    document.body.style.overflow = 'hidden'
    window.addEventListener('keydown', handleKeyDown)
    panelRef.current?.focus()

    return () => {
      document.body.style.overflow = ''
      window.removeEventListener('keydown', handleKeyDown)
      previouslyFocused?.focus?.()
    }
  }, [isOpen])

  return (
    <AnimatePresence>
      {isOpen && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.12 }}
          className="fixed inset-0 z-50 overflow-y-auto"
        >
          <div className="fixed inset-0 bg-black/55 backdrop-blur-sm" onClick={onClose} />

          <div className="pointer-events-none flex min-h-full items-start justify-center p-4 sm:py-16">
            <motion.div
              initial={{ y: 28, scale: 0.96 }}
              animate={{ y: 0, scale: 1 }}
              transition={{ type: 'spring', stiffness: 380, damping: 28 }}
              ref={panelRef}
              role="dialog"
              aria-modal="true"
              aria-labelledby={titleId}
              tabIndex={-1}
              className={`pointer-events-auto relative w-full ${maxWidth} rounded-sheet bg-ground ring-1 ring-line shadow-xl outline-none`}
            >
              <div className="flex items-start justify-between gap-4 px-5 pt-6 sm:px-8 sm:pt-7">
                <div className="min-w-0">
                  <h2 id={titleId} className="break-words text-xl">{title}</h2>
                  {subtitle && <p className="mt-1.5 text-sm text-muted">{subtitle}</p>}
                </div>
                <button
                  type="button"
                  onClick={onClose}
                  aria-label="Close"
                  className="-mr-2 -mt-1 rounded-control p-2 text-muted hover:bg-panel hover:text-ink"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>
              <div className="px-5 pb-6 pt-5 sm:px-8 sm:pb-8">{children}</div>
            </motion.div>
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}
