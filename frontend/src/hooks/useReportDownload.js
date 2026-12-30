'use client'

import { useState } from 'react'
import toast from 'react-hot-toast'
import { reportsApi } from '@/services/api'

/** Downloads report PDFs. downloadingId is the report being fetched, or null. */
export function useReportDownload() {
  const [downloadingId, setDownloadingId] = useState(null)

  const downloadReport = async (reportId, competitorName) => {
    setDownloadingId(reportId)
    try {
      const response = await reportsApi.download(reportId)
      const blob = new Blob([response.data], { type: 'application/pdf' })
      if ((await blob.slice(0, 5).text()) !== '%PDF-') throw new Error('The server did not send a PDF')
      const url = window.URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = `${competitorName.replace(/[^\p{L}\p{N}_-]+/gu, '_')}_report_${reportId}.pdf`
      document.body.appendChild(link)
      link.click()
      link.remove()
      setTimeout(() => window.URL.revokeObjectURL(url), 30000)
      toast.success('Report downloaded')
    } catch (err) {
      console.error('Download failed:', err)
      // A 401 is already sending the user to the login page.
      if (err.response?.status !== 401) {
        toast.error(
          err.response?.status === 404
            ? 'This report has no PDF yet'
            : 'The PDF could not be downloaded'
        )
      }
    } finally {
      setDownloadingId(null)
    }
  }

  return { downloadingId, downloadReport }
}
