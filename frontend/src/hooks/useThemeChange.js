import { useTheme } from '@/contexts/ThemeContext'

/** Changes the theme from a click. The new one spreads out from the clicked button. */
export function useThemeChange() {
  const { resolvedTheme, changeTheme } = useTheme()

  return (event, theme) => {
    if (theme === resolvedTheme) return
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    if (!document.startViewTransition || reducedMotion) {
      changeTheme(theme)
      return
    }

    const box = event.currentTarget.getBoundingClientRect()
    const root = document.documentElement
    root.style.setProperty('--switch-x', `${box.left + box.width / 2}px`)
    root.style.setProperty('--switch-y', `${box.top + box.height / 2}px`)
    document.startViewTransition(() => changeTheme(theme))
  }
}
