'use client'

import { Moon, Sun } from 'lucide-react'
import { useTheme } from '@/contexts/ThemeContext'
import { useThemeChange } from '@/hooks/useThemeChange'

/** One button for page headers. It shows the theme you would switch to. */
export default function ThemeToggle() {
  const { isDark } = useTheme()
  const changeTheme = useThemeChange()
  const label = isDark ? 'Light theme' : 'Dark theme'

  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      onClick={(event) => changeTheme(event, isDark ? 'light' : 'dark')}
      className="shrink-0 rounded-[3px] p-2.5 text-muted hover:bg-panel hover:text-ink"
    >
      <Moon className="h-5 w-5 dark:hidden" />
      <Sun className="hidden h-5 w-5 dark:block" />
    </button>
  )
}
