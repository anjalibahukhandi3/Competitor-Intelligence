'use client'

import { useCallback, useEffect, useState } from 'react'
import { getErrorMessage } from '@/utils/helpers'

/**
 * Loads something once and again on request. `request` is an API function
 * without arguments, defined outside the component.
 */
export function useLoad(request) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)

  const reload = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const response = await request()
      setData(response.data)
    } catch (err) {
      console.error('Loading failed:', err)
      setError(getErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }, [request])

  useEffect(() => {
    reload()
  }, [reload])

  return { data, setData, error, loading, reload }
}
