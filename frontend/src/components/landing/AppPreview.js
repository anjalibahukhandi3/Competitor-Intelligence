'use client'

import { useState } from 'react'
import Image from 'next/image'
import dashboardDark from '@/assets/preview/dashboard-dark.webp'
import dashboardLight from '@/assets/preview/dashboard-light.webp'
import monitoringDark from '@/assets/preview/monitoring-dark.webp'
import monitoringLight from '@/assets/preview/monitoring-light.webp'
import compareDark from '@/assets/preview/compare-dark.webp'
import compareLight from '@/assets/preview/compare-light.webp'
import pricesDark from '@/assets/preview/prices-dark.webp'
import pricesLight from '@/assets/preview/prices-light.webp'
import analyticsDark from '@/assets/preview/analytics-dark.webp'
import analyticsLight from '@/assets/preview/analytics-light.webp'

const SCREENS = [
  {
    id: 'dashboard',
    label: 'Dashboard',
    text: 'Every competitor as a tower, over a year of prices.',
    light: dashboardLight,
    dark: dashboardDark,
  },
  {
    id: 'monitoring',
    label: 'Monitoring',
    text: 'Each change with the old and the new wording.',
    light: monitoringLight,
    dark: monitoringDark,
  },
  {
    id: 'compare',
    label: 'Compare',
    text: 'Prices, plans, features and hiring, side by side.',
    light: compareLight,
    dark: compareDark,
  },
  {
    id: 'prices',
    label: 'Price history',
    text: 'What every plan cost, and when it changed.',
    light: pricesLight,
    dark: pricesDark,
  },
  {
    id: 'analytics',
    label: 'Analytics',
    text: 'Who changes most, and what they change.',
    light: analyticsLight,
    dark: analyticsDark,
  },
]

/** A list of app screens and the chosen one, with a divider to drag between the light and dark themes. */
export default function AppPreview() {
  const [active, setActive] = useState(SCREENS[0].id)
  const [split, setSplit] = useState(58)
  const screen = SCREENS.find(({ id }) => id === active)

  return (
    <figure className="grid items-start gap-8 lg:grid-cols-[19rem_minmax(0,1fr)] lg:gap-12">
      <ul className="flex gap-1 overflow-x-auto lg:block lg:space-y-1" aria-label="Screens">
        {SCREENS.map(({ id, label, text }) => {
          const isActive = id === active
          return (
            <li key={id} className="shrink-0">
              <button
                type="button"
                aria-pressed={isActive}
                onClick={() => setActive(id)}
                className={`w-full rounded-control px-4 py-3 text-left transition-colors lg:px-5 lg:py-4 ${
                  isActive ? 'brand' : 'hover:bg-panel'
                }`}
              >
                <span className="block font-display text-lg font-bold tracking-[-0.03em] lg:text-xl">
                  {label}
                </span>
                <span className="mt-0.5 hidden lg:block">{text}</span>
              </button>
            </li>
          )
        })}
      </ul>

      <div>
        <div key={active} className="pop group relative overflow-hidden rounded-sheet ring-1 ring-line">
          <Image
            src={screen.light}
            alt={`${screen.label} in the light theme`}
            unoptimized
            className="w-full"
          />
          <Image
            src={screen.dark}
            alt={`${screen.label} in the dark theme`}
            unoptimized
            className="absolute inset-0 w-full"
            style={{ clipPath: `inset(0 0 0 ${split}%)` }}
          />
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-y-0 w-1 -translate-x-1/2 bg-key"
            style={{ left: `${split}%` }}
          >
            <span className="absolute left-1/2 top-1/2 flex h-11 w-11 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-key text-lg font-bold text-on-key shadow-lg transition-transform group-hover:scale-110">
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
      </div>
    </figure>
  )
}
