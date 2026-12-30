'use client'

import { useState, useEffect, useCallback, useMemo } from 'react'
import { useRouter } from 'next/navigation'
import Link from 'next/link'
import ChangeEntry from '@/components/changes/ChangeEntry'
import CompetitorModal from '@/components/competitors/CompetitorModal'
import ChangesByMonth from '@/components/dashboard/ChangesByMonth'
import ReportRow from '@/components/reports/ReportRow'
import ReportTriggerModal from '@/components/reports/ReportTriggerModal'
import ReportViewModal from '@/components/reports/ReportViewModal'
import CompetitorTowers from '@/components/dashboard/CompetitorTowers'
import Button from '@/components/ui/Button'
import EmptyState from '@/components/ui/EmptyState'
import Figures from '@/components/ui/Figures'
import Section from '@/components/ui/Section'
import SkeletonLoader from '@/components/ui/SkeletonLoader'
import { useReportDownload } from '@/hooks/useReportDownload'
import { competitorsApi, monitoringApi, pricesApi, reportsApi } from '@/services/api'
import { formatDay, formatTime, pluralize, stripProtocol } from '@/utils/helpers'

const CHANGE_LIMIT = 200 // the most the API returns
const WEEK_MS = 7 * 24 * 60 * 60 * 1000
const EMPTY_LIST = { items: [], total: 0 }

export default function DashboardPage() {
  const router = useRouter()
  const { downloadingId, downloadReport } = useReportDownload()

  const [loading, setLoading] = useState(true)
  const [competitors, setCompetitors] = useState(EMPTY_LIST)
  const [changes, setChanges] = useState(EMPTY_LIST)
  const [reports, setReports] = useState(EMPTY_LIST)
  const [prices, setPrices] = useState(null)

  const [isAddModalOpen, setIsAddModalOpen] = useState(false)
  const [isReportModalOpen, setIsReportModalOpen] = useState(false)
  const [viewingReport, setViewingReport] = useState(null)

  const fetchDashboard = useCallback(async () => {
    const [competitorList, changeList, priceList, reportList] = await Promise.all([
      competitorsApi.getAll(1, 100).then((res) => res.data).catch(() => EMPTY_LIST),
      monitoringApi.getChanges(CHANGE_LIMIT).then((res) => res.data).catch(() => EMPTY_LIST),
      pricesApi.getHistory().then((res) => res.data.items).catch(() => null),
      reportsApi.list(undefined, 1, 4).then((res) => res.data).catch(() => EMPTY_LIST),
    ])

    setCompetitors(competitorList)
    setChanges(changeList)
    setReports(reportList)
    setPrices(priceList)
    setLoading(false)
  }, [])

  useEffect(() => {
    fetchDashboard()
  }, [fetchDashboard])

  const nameById = Object.fromEntries(competitors.items.map((c) => [c.id, c.company_name]))
  const thisWeek = useMemo(
    () => changes.items.filter((c) => Date.now() - new Date(c.created_at) < WEEK_MS),
    [changes]
  )
  const highImpact = thisWeek.filter((c) => c.impact_score === 'High').length

  const summary = loading
    ? 'Loading your competitors…'
    : `${pluralize(thisWeek.length, 'change')} in the last 7 days${
        highImpact ? `, ${highImpact} with high impact` : ''
      }.`

  const figures = [
    { label: 'Competitors', value: competitors.total },
    {
      label: 'Being monitored',
      value: competitors.items.filter((c) => c.is_active !== false).length,
    },
    {
      label: 'Changes found',
      value: changes.total >= CHANGE_LIMIT ? `${CHANGE_LIMIT}+` : changes.total,
    },
    { label: 'Reports', value: reports.total },
  ]

  return (
    <>
      <header className="stage mb-5 overflow-hidden">
        <div className="flex flex-wrap items-start justify-between gap-x-8 gap-y-4 px-5 pt-6 sm:px-7">
          <div>
            <h1 className="text-[28px] sm:text-[32px]">Dashboard</h1>
            <p className="mt-1 text-white/90">{summary}</p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Button variant="glass" onClick={() => setIsReportModalOpen(true)}>
              Generate report
            </Button>
            <Button variant="light" onClick={() => setIsAddModalOpen(true)}>Add competitor</Button>
          </div>
        </div>
        <div className="h-[380px] sm:h-[400px]">
          {!loading && (
            <CompetitorTowers
              competitors={competitors.items}
              prices={prices}
              changes={thisWeek}
              onAdd={() => setIsAddModalOpen(true)}
              className="h-full"
            />
          )}
        </div>
      </header>

      {loading ? (
        <SkeletonLoader count={6} height="88px" />
      ) : competitors.items.length === 0 ? (
        <EmptyState
          title="No competitors yet"
          description="Add a company and its homepage and pricing page will be checked for changes. What moves shows up here."
          action={<Button onClick={() => setIsAddModalOpen(true)}>Add your first competitor</Button>}
        />
      ) : (
        <>
          <Figures items={figures} />

          <div className="mt-5 grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_20rem]">
            <Section
              title="Latest changes"
              action={<Link href="/monitoring" className="link text-sm">All changes</Link>}
            >
              {changes.items.length === 0 ? (
                <p className="py-5 text-muted">
                  Nothing has changed yet. Run a check from Monitoring to compare pages now.
                </p>
              ) : (
                <div>
                  {changes.items.slice(0, 4).map((change) => (
                    <ChangeEntry
                      key={change.id}
                      change={change}
                      competitorName={nameById[change.competitor_id]}
                      when={`${formatDay(change.created_at)}, ${formatTime(change.created_at)}`}
                    />
                  ))}
                </div>
              )}
            </Section>

            <div className="space-y-5">
              <Section
                title="Competitors"
                action={<Link href="/competitors" className="link text-sm">See all</Link>}
              >
                <ul>
                  {competitors.items.slice(0, 5).map((competitor) => (
                    <li key={competitor.id} className="row py-3">
                      <Link href="/competitors" className="group block">
                        <span className="block font-medium group-hover:underline">
                          {competitor.company_name}
                        </span>
                        <span className="block truncate text-sm text-muted">
                          {stripProtocol(competitor.website)}
                        </span>
                      </Link>
                    </li>
                  ))}
                </ul>
              </Section>

              <ChangesByMonth changes={changes.items} />
            </div>
          </div>

          <Section
            title="Recent reports"
            action={<Link href="/reports" className="link text-sm">All reports</Link>}
            className="mt-5"
          >
            {reports.items.length === 0 ? (
              <p className="py-5 text-muted">No reports yet. Generate one for any competitor.</p>
            ) : (
              <ul>
                {reports.items.map((report) => (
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
          </Section>
        </>
      )}

      <CompetitorModal
        isOpen={isAddModalOpen}
        onClose={() => setIsAddModalOpen(false)}
        onSuccess={() => router.push('/competitors')}
      />
      <ReportTriggerModal
        isOpen={isReportModalOpen}
        onClose={() => setIsReportModalOpen(false)}
        onSuccess={() => router.push('/reports')}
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
