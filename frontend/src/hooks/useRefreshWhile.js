import { useEffect } from 'react'

/** Calls `reload` every few seconds while something is being worked on. */
export function useRefreshWhile(isRunning, reload, seconds = 5) {
  useEffect(() => {
    if (!isRunning) return
    const timer = setInterval(reload, seconds * 1000)
    return () => clearInterval(timer)
  }, [isRunning, reload, seconds])
}
