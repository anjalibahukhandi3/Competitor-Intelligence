'use client'

import { Moon, Sun } from 'lucide-react'
import { useTheme } from '@/contexts/ThemeContext'
import { useThemeChange } from '@/hooks/useThemeChange'

const OPTIONS = [
  { id: 'light', label: 'Light', Icon: Sun },
  { id: 'dark', label: 'Dark', Icon: Moon },
]

/** Light and dark, side by side, for the settings page. */
export default function ThemeSwitch() {
  const { resolvedTheme } = useTheme()
  const changeTheme = useThemeChange()

  return (
    <div role="group" aria-label="Theme" className="relative grid shrink-0 grid-cols-2 rounded-[3px] border border-edge bg-paper p-0.5">
      <span
        aria-hidden="true"
        className="absolute inset-y-0.5 left-0.5 w-[calc(50%-2px)] rounded-[2px] bg-ink transition-transform duration-200 dark:translate-x-full"
      />
      {OPTIONS.map(({ id, label, Icon }) => (
        <button
          key={id}
          type="button"
          aria-label={`${label} theme`}
          aria-pressed={resolvedTheme === id}
          onClick={(event) => changeTheme(event, id)}
          className={`relative flex min-h-9 items-center justify-center gap-1.5 px-2.5 text-sm font-medium transition-colors ${
            id === 'light' ? 'text-paper dark:text-muted dark:hover:text-ink' : 'text-muted hover:text-ink dark:text-paper dark:hover:text-paper'
          }`}
        >
          <Icon className="h-4 w-4" />
          <span className="hidden sm:inline">{label}</span>
        </button>
      ))}
    </div>
  )
}
