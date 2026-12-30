'use client'

import { useId } from 'react'
import { motion } from 'framer-motion'

const SIZES = {
  sm: 'px-3 py-1 text-sm',
  md: 'px-4 py-1.5',
}

/** Two or more views to choose from. tabs: [{ id, label, name }], name being an optional spoken label. */
export default function Tabs({ tabs, active, onChange, label, size = 'md' }) {
  const groupId = useId()

  return (
    <div role="group" aria-label={label} className="inline-flex shrink-0 whitespace-nowrap rounded-control bg-panel p-1">
      {tabs.map((tab) => (
        <button
          key={tab.id}
          type="button"
          aria-label={tab.name}
          aria-pressed={active === tab.id}
          onClick={() => onChange(tab.id)}
          className={`relative rounded-[6px] font-semibold transition-colors ${SIZES[size]} ${
            active === tab.id ? 'text-on-key' : 'text-muted hover:text-ink'
          }`}
        >
          {active === tab.id && (
            <motion.span
              layoutId={groupId}
              transition={{ type: 'spring', stiffness: 420, damping: 32 }}
              className="brand absolute inset-0 rounded-[6px]"
            />
          )}
          <span className="relative">{tab.label}</span>
        </button>
      ))}
    </div>
  )
}
