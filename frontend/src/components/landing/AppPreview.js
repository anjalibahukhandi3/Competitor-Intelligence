'use client'

import { useState } from 'react'
import Image from 'next/image'
import Tabs from '@/components/ui/Tabs'
import dashboardDark from '@/assets/preview/dashboard-dark.webp'
import dashboardLight from '@/assets/preview/dashboard-light.webp'
import monitoringDark from '@/assets/preview/monitoring-dark.webp'
import monitoringLight from '@/assets/preview/monitoring-light.webp'
import analyticsDark from '@/assets/preview/analytics-dark.webp'
import analyticsLight from '@/assets/preview/analytics-light.webp'

const SCREENS = [
  { id: 'dashboard', label: 'Dashboard', light: dashboardLight, dark: dashboardDark },
  { id: 'monitoring', label: 'Monitoring', light: monitoringLight, dark: monitoringDark },
  { id: 'analytics', label: 'Analytics', light: analyticsLight, dark: analyticsDark },
]

/** App screens with a divider to drag between the light and dark themes. */
export default function AppPreview() {
  const [active, setActive] = useState(SCREENS[0].id)
  const [split, setSplit] = useState(58)
  const screen = SCREENS.find(({ id }) => id === active)

  return (
    <figure>
      <Tabs tabs={SCREENS} active={active} onChange={setActive} label="Screen" />

      <div className="group relative mt-6 overflow-hidden rounded-[4px] border border-edge">
        <Image src={screen.light} alt={`${screen.label} in the light theme`} unoptimized className="w-full" />
        <Image
          src={screen.dark}
          alt={`${screen.label} in the dark theme`}
          unoptimized
          className="absolute inset-0 w-full"
          style={{ clipPath: `inset(0 0 0 ${split}%)` }}
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-y-0 w-1 -translate-x-1/2 bg-mark"
          style={{ left: `${split}%` }}
        >
          <span className="absolute left-1/2 top-1/2 flex h-11 w-11 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-mark text-lg font-bold text-mark-ink shadow-lg transition-transform group-hover:scale-110">
            ↔
          </span>
        </div>
        <input
          type="range"
          min="0"
          max="100"
          value={split}
          onChange={(e) => setSplit(Number(e.target.value))}
          aria-label="Compare the light and dark themes"
          className="absolute inset-0 h-full w-full cursor-ew-resize touch-pan-y opacity-0"
        />
      </div>
      <figcaption className="mt-3 text-sm text-muted">
        Drag across the picture to compare light and dark. The companies shown are examples.
      </figcaption>
    </figure>
  )
}
