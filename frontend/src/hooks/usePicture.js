'use client'

import { useEffect, useState } from 'react'
import { monitoringApi } from '@/services/api'

/**
 * Loads a page picture. An <img> cannot send the sign-in token, so it is fetched
 * first. Returns { url, failed }; both are empty while it loads.
 */
export function usePicture(reference) {
  const [picture, setPicture] = useState({ url: null, failed: false })
  const snapshotId = reference?.snapshot_id
  const page = reference?.page

  useEffect(() => {
    setPicture({ url: null, failed: false })
    if (!snapshotId) return

    let current = true
    let url = null
    monitoringApi
      .getPicture({ snapshot_id: snapshotId, page })
      .then((response) => {
        if (!current) return
        url = URL.createObjectURL(response.data)
        setPicture({ url, failed: false })
      })
      .catch(() => {
        if (current) setPicture({ url: null, failed: true })
      })
    return () => {
      current = false
      if (url) URL.revokeObjectURL(url)
    }
  }, [snapshotId, page])

  return picture
}
