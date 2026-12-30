'use client'

import { useState, useEffect, useCallback, useRef } from 'react'
import ReportRow from '@/components/reports/ReportRow'
import ReportTriggerModal from '@/components/reports/ReportTriggerModal'
import ReportViewModal from '@/components/reports/ReportViewModal'
import Button from '@/components/ui/Button'
import EmptyState from '@/components/ui/EmptyState'
import ErrorComponent from '@/components/ui/ErrorComponent'
import PageHeader from '@/components/ui/PageHeader'
import SkeletonLoader from '@/components/ui/SkeletonLoader'
import { useReportDownload } from '@/hooks/useReportDownload'
import { competitorsApi, reportsApi } from '@/services/api'
import { getErrorMessage, pluralize } from '@/utils/helpers'

const PAGE_SIZE = 12

export default function ReportsPage() {
  const { downloadingId, downloadReport } = useReportDownload()

  const [competitors, setCompetitors] = useState([])
  const [reports, setReports] = useState([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [selectedCompetitorId, setSelectedCompetitorId] = useState('all')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const [isTriggerModalOpen, setIsTriggerModalOpen] = useState(false)
  const [viewingReport, setViewingReport] = useState(null)

  // Only the newest request may fill the list, so a slow answer can't replace a later one.
  const latestRequest = useRef(0)

  const loadReports = useCallback(async () => {
    const request = ++latestRequest.current
    const isLatest = () => request === latestRequest.current
    try {
      const competitorId = selectedCompetitorId === 'all' ? undefined : selectedCompetitorId
      const { data } = await reportsApi.list(competitorId, page, PAGE_SIZE)
      if (!isLatest()) return
      setReports(data.items)
      setTotal(data.total)
      setError(null)
    } catch (err) {
      console.error('Error listing reports:', err)
      if (isLatest()) setError(getErrorMessage(err))
    } finally {
      if (isLatest()) setLoading(false)
    }
  }, [selectedCompetitorId, page])

  const fetchReports = useCallback(() => {
    setLoading(true)
    setError(null)
    return loadReports()
  }, [loadReports])

  useEffect(() => {
    fetchReports()
  }, [fetchReports])

  useEffect(() => {
    competitorsApi
      .getAll(1, 100)
      .then((res) => setCompetitors(res.data.items))
      .catch((err) => console.error('Failed to load the competitor filter:', err))
  }, [])

  const showCompetitor = (id) => {
    setSelectedCompetitorId(id)
    setPage(1)
  }

  // A new report is the newest of all, so go to where it is listed.
  const handleQueued = () => {
    if (selectedCompetitorId === 'all' && page === 1) fetchReports()
    else showCompetitor('all')
  }

  // While a report is being written, look again every 10 seconds.
  useEffect(() => {
    if (!reports.some(({ status }) => status === 'pending' || status === 'processing')) return
    const timer = setTimeout(loadReports, 10000)
    return () => clearTimeout(timer)
  }, [reports, loadReports])

  const pageCount = Math.ceil(total / PAGE_SIZE)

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
            onChange={(e) => showCompetitor(e.target.value)}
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
            <p className="text-sm text-muted">{pluralize(total, 'report')}</p>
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
      ) : reports.length === 0 ? (
        <EmptyState
          title="No reports yet"
          description="A report covers a competitor's strengths, weaknesses, pricing, features and market position."
          action={<Button onClick={() => setIsTriggerModalOpen(true)}>Generate a report</Button>}
        />
      ) : (
        <ul className="surface">
          {reports.map((report) => (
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

      {!loading && !error && pageCount > 1 && (
        <nav aria-label="Report pages" className="mt-6 flex items-center justify-between gap-4">
          <Button variant="secondary" size="sm" disabled={page === 1} onClick={() => setPage(page - 1)}>
            Previous
          </Button>
          <span className="text-sm text-muted">
            Page {page} of {pageCount}
          </span>
          <Button variant="secondary" size="sm" disabled={page >= pageCount} onClick={() => setPage(page + 1)}>
            Next
          </Button>
        </nav>
      )}

      <ReportTriggerModal
        isOpen={isTriggerModalOpen}
        onClose={() => setIsTriggerModalOpen(false)}
        onSuccess={handleQueued}
      />
      <ReportViewModal
        isOpen={Boolean(viewingReport)}
        onClose={() => setViewingReport(null)}
        reportId={viewingReport?.id}
        competitorName={viewingReport?.competitor_name}
        downloadable={viewingReport?.downloadable}
      />
    </>
  )
}
