'use client'

import { useState, useEffect, useCallback } from 'react'
import ReportRow from '@/components/reports/ReportRow'
import ReportTriggerModal from '@/components/reports/ReportTriggerModal'
import ReportViewModal from '@/components/reports/ReportViewModal'
import Button from '@/components/ui/Button'
import EmptyState from '@/components/ui/EmptyState'
import ErrorComponent from '@/components/ui/ErrorComponent'
import PageHeader from '@/components/ui/PageHeader'
import SkeletonLoader from '@/components/ui/SkeletonLoader'
import { useReportDownload } from '@/hooks/useReportDownload'
import { competitorsApi } from '@/services/api'
import { fetchReportsFor } from '@/services/reports'
import { getErrorMessage, pluralize } from '@/utils/helpers'

export default function ReportsPage() {
  const { downloadingId, downloadReport } = useReportDownload()

  const [competitors, setCompetitors] = useState([])
  const [reports, setReports] = useState([])
  const [selectedCompetitorId, setSelectedCompetitorId] = useState('all')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const [isTriggerModalOpen, setIsTriggerModalOpen] = useState(false)
  const [viewingReport, setViewingReport] = useState(null)

  const loadReports = useCallback(async () => {
    try {
      const res = await competitorsApi.getAll(1, 100)
      const { items } = await fetchReportsFor(res.data.items)
      setCompetitors(res.data.items)
      setReports(items)
    } catch (err) {
      console.error('Error listing reports:', err)
      setError(getErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }, [])

  const fetchReports = useCallback(() => {
    setLoading(true)
    setError(null)
    return loadReports()
  }, [loadReports])

  useEffect(() => {
    fetchReports()
  }, [fetchReports])

  // While a report is being written, look again every 10 seconds.
  useEffect(() => {
    if (!reports.some(({ status }) => status === 'pending' || status === 'processing')) return
    const timer = setTimeout(loadReports, 10000)
    return () => clearTimeout(timer)
  }, [reports, loadReports])

  const visibleReports =
    selectedCompetitorId === 'all'
      ? reports
      : reports.filter((report) => report.competitor_id === selectedCompetitorId)

  return (
    <>
      <PageHeader
        title="Reports"
        description="Written analysis of one competitor at a time, to read here or download as a PDF."
        actions={
          <>
            <Button variant="secondary" onClick={fetchReports} disabled={loading}>
              Refresh
            </Button>
            <Button onClick={() => setIsTriggerModalOpen(true)}>Generate report</Button>
          </>
        }
      />

      {competitors.length > 0 && (
        <div className="mb-7 flex flex-wrap items-center gap-x-5 gap-y-2">
          <select
            aria-label="Competitor"
            value={selectedCompetitorId}
            onChange={(e) => setSelectedCompetitorId(e.target.value)}
            className="field max-w-xs"
          >
            <option value="all">All competitors</option>
            {competitors.map((c) => (
              <option key={c.id} value={c.id}>
                {c.company_name}
              </option>
            ))}
          </select>
          {!loading && (
            <p className="text-sm text-muted">{pluralize(visibleReports.length, 'report')}</p>
          )}
        </div>
      )}

      {loading ? (
        <SkeletonLoader count={5} height="84px" />
      ) : error ? (
        <ErrorComponent
          title="Reports could not be loaded"
          message={error}
          onRetry={fetchReports}
        />
      ) : visibleReports.length === 0 ? (
        <EmptyState
          title="No reports yet"
          description="A report covers a competitor's strengths, weaknesses, pricing, features and market position."
          action={<Button onClick={() => setIsTriggerModalOpen(true)}>Generate a report</Button>}
        />
      ) : (
        <ul className="border-t border-ink">
          {visibleReports.map((report) => (
            <ReportRow
              key={report.id}
              report={report}
              onView={setViewingReport}
              onDownload={downloadReport}
              downloading={downloadingId === report.id}
            />
          ))}
        </ul>
      )}

      <ReportTriggerModal
        isOpen={isTriggerModalOpen}
        onClose={() => setIsTriggerModalOpen(false)}
        onSuccess={fetchReports}
      />
      <ReportViewModal
        isOpen={Boolean(viewingReport)}
        onClose={() => setViewingReport(null)}
        reportId={viewingReport?.id}
        competitorName={viewingReport?.competitor_name}
      />
    </>
  )
}
