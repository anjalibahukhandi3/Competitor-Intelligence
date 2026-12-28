'use client'

import { useState, useEffect } from 'react'
import Modal from '@/components/ui/Modal'
import Button from '@/components/ui/Button'
import LoadingSpinner from '@/components/ui/LoadingSpinner'
import ReportStatus from './ReportStatus'
import { useReportDownload } from '@/hooks/useReportDownload'
import { reportsApi } from '@/services/api'
import { formatDateTime, toLines } from '@/utils/helpers'

const SWOT = [
  ['strengths', 'Strengths'],
  ['weaknesses', 'Weaknesses'],
  ['opportunities', 'Opportunities'],
  ['threats', 'Threats'],
]

const ANALYSIS = [
  ['pricing_analysis', 'Pricing'],
  ['feature_analysis', 'Features'],
  ['market_position', 'Market position'],
]

const EMPTY_MESSAGES = {
  failed: 'This report could not be written. Generate a new one to try again.',
  completed: 'This report has no written sections.',
}

export default function ReportViewModal({ isOpen, onClose, reportId, competitorName = 'Competitor' }) {
  const [report, setReport] = useState(null)
  const [loading, setLoading] = useState(true)
  const { downloadingId, downloadReport } = useReportDownload()

  useEffect(() => {
    if (!isOpen || !reportId) return

    let current = true
    const fetchReport = async () => {
      setLoading(true)
      setReport(null)
      try {
        const res = await reportsApi.getById(reportId)
        if (current) setReport(res.data)
      } catch (err) {
        console.error('Failed to load report:', err)
      } finally {
        if (current) setLoading(false)
      }
    }

    fetchReport()
    return () => {
      current = false
    }
  }, [isOpen, reportId])

  const swot = SWOT.filter(([key]) => report?.[key])
  const analysis = ANALYSIS.filter(([key]) => report?.[key])
  const isEmpty = !report?.summary && swot.length === 0 && analysis.length === 0

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={competitorName}
      subtitle={report ? `Report from ${formatDateTime(report.created_at)}` : 'Report'}
      maxWidth="max-w-3xl"
    >
      {loading ? (
        <LoadingSpinner className="py-16" />
      ) : !report ? (
        <p className="py-8 text-muted">This report could not be loaded.</p>
      ) : (
        <div className="space-y-8">
          <div className="flex items-center justify-between gap-4 border-y border-line py-3">
            <ReportStatus status={report.status} />
            {report.status === 'completed' && (
              <Button
                size="sm"
                loading={downloadingId === report.id}
                onClick={() => downloadReport(report.id, competitorName)}
              >
                Download PDF
              </Button>
            )}
          </div>

          {isEmpty && (
            <p className="text-muted">
              {EMPTY_MESSAGES[report.status] || 'This report is still being written. Check back shortly.'}
            </p>
          )}

          {report.summary && (
            <p className="max-w-prose whitespace-pre-line text-lg leading-relaxed">{report.summary}</p>
          )}

          {swot.length > 0 && (
            <div className="grid gap-x-10 gap-y-7 sm:grid-cols-2">
              {swot.map(([key, label]) => (
                <section key={key}>
                  <h3 className="border-b border-ink pb-1.5">{label}</h3>
                  <ul className="mt-3 list-disc space-y-1.5 pl-4 marker:text-muted">
                    {toLines(report[key]).map((line, index) => (
                      <li key={index}>{line}</li>
                    ))}
                  </ul>
                </section>
              ))}
            </div>
          )}

          {analysis.map(([key, label]) => (
            <section key={key}>
              <h3 className="border-b border-ink pb-1.5">{label}</h3>
              <p className="mt-3 max-w-prose whitespace-pre-line">{report[key]}</p>
            </section>
          ))}
        </div>
      )}
    </Modal>
  )
}
