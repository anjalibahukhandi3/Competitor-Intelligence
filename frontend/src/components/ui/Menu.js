'use client'

import { useEffect, useRef, useState } from 'react'

/**
 * Button that opens a small list of actions.
 * children receives a function that closes the menu.
 */
export default function Menu({ label, trigger, triggerClassName = '', children }) {
  const [open, setOpen] = useState(false)
  const rootRef = useRef(null)
  const triggerRef = useRef(null)

  useEffect(() => {
    if (!open) return

    const handlePointerDown = (e) => {
      if (!rootRef.current?.contains(e.target)) setOpen(false)
    }
    const handleKeyDown = (e) => {
      if (e.key !== 'Escape') return
      setOpen(false)
      triggerRef.current?.focus()
    }

    document.addEventListener('mousedown', handlePointerDown)
    document.addEventListener('keydown', handleKeyDown)
    return () => {
      document.removeEventListener('mousedown', handlePointerDown)
      document.removeEventListener('keydown', handleKeyDown)
    }
  }, [open])

  return (
    <div className="relative" ref={rootRef}>
      <button
        ref={triggerRef}
        type="button"
        aria-label={label}
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className={triggerClassName}
      >
        {trigger}
      </button>
      {open && (
        <div className="absolute right-0 z-30 mt-1 w-52 pop rounded-control bg-ground p-2 shadow-xl ring-1 ring-line">
          {children(() => setOpen(false))}
        </div>
      )}
    </div>
  )
}
