'use client'

import { Suspense, useState, useEffect, useCallback } from 'react'
import Link from 'next/link'
import { useSearchParams } from 'next/navigation'
import toast from 'react-hot-toast'
import ChangeEntry from '@/components/changes/ChangeEntry'
import UnreadPages from '@/components/competitors/UnreadPages'
import BeforeAfterModal from '@/components/monitoring/BeforeAfterModal'
import SnapshotViewModal from '@/components/monitoring/SnapshotViewModal'
import Button from '@/components/ui/Button'
import EmptyState from '@/components/ui/EmptyState'
import PageHeader from '@/components/ui/PageHeader'
import SkeletonLoader from '@/components/ui/SkeletonLoader'
import Tabs from '@/components/ui/Tabs'
import { competitorsApi, monitoringApi } from '@/services/api'
import { CHANGE_CATEGORIES, IMPACT_LEVELS } from '@/utils/constants'
import { formatDateTime, formatDay, formatTime, pluralize } from '@/utils/helpers'

const TABS = [
  { id: 'changes', label: 'Changes' },
  { id: 'timeline', label: 'Timeline' },
]

const TIMELINE_LABELS = {
  snapshot: 'Snapshot',
  change: 'Change',
  report: 'Report',
}

/** Groups changes, already newest first, under the day they were found. */
function groupByDay(changes) {
  const groups = []
  for (const change of changes) {
    const day = formatDay(change.created_at)
    if (groups.at(-1)?.day !== day) groups.push({ day, changes: [] })
    groups.at(-1).changes.push(change)
  }
  return groups
}

export default function MonitoringPage() {
  // useSearchParams needs a Suspense boundary for the page to prerender.
  return (
    <Suspense fallback={<SkeletonLoader count={5} height="96px" />}>
      <MonitoringView />
    </Suspense>
  )
}

function MonitoringView() {
  // Analytics links here with a filter already chosen.
  const searchParams = useSearchParams()
  const [activeTab, setActiveTab] = useState('changes')
  const [competitors, setCompetitors] = useState([])

  const [changes, setChanges] = useState([])
  const [loadingChanges, setLoadingChanges] = useState(true)
  const [categoryFilter, setCategoryFilter] = useState(searchParams.get('category') || '')
  const [impactFilter, setImpactFilter] = useState(searchParams.get('impact') || '')

  const [selectedCompetitorId, setSelectedCompetitorId] = useState('')
  const [timelineItems, setTimelineItems] = useState([])
  const [loadingTimeline, setLoadingTimeline] = useState(false)

  const [selectedSnapshotId, setSelectedSnapshotId] = useState(null)
  const [comparedSnapshotId, setComparedSnapshotId] = useState(null)
  const [runningMonitoring, setRunningMonitoring] = useState(false)

  const fetchCompetitors = useCallback(async () => {
    try {
      const res = await competitorsApi.getAll(1, 100)
      setCompetitors(res.data.items)
      setSelectedCompetitorId((current) => current || res.data.items[0]?.id || '')
    } catch (err) {
      console.error('Error fetching competitors:', err)
    }
  }, [])

  useEffect(() => {
    fetchCompetitors()
  }, [fetchCompetitors])

  const fetchChanges = useCallback(async () => {
    setLoadingChanges(true)
    try {
      const res = await monitoringApi.getChanges(50, categoryFilter || null, impactFilter || null)
      setChanges(res.data.items)
    } catch (err) {
      console.error('Error fetching changes:', err)
    } finally {
      setLoadingChanges(false)
    }
  }, [categoryFilter, impactFilter])

  const fetchTimeline = useCallback(async () => {
    if (!selectedCompetitorId) return
    setLoadingTimeline(true)
    try {
      const res = await monitoringApi.getTimeline(selectedCompetitorId, 50)
      setTimelineItems(res.data.items)
    } catch (err) {
      console.error('Error fetching timeline:', err)
      setTimelineItems([])
    } finally {
      setLoadingTimeline(false)
    }
  }, [selectedCompetitorId])

  const refresh = activeTab === 'changes' ? fetchChanges : fetchTimeline

  useEffect(() => {
    refresh()
  }, [refresh])

  // Checks every active competitor on the signed-in user's list
  const handleRunMonitoring = async () => {
    setRunningMonitoring(true)
    try {
      const res = await monitoringApi.runMonitoring()
      toast.success(`Checking ${pluralize(res.data.enqueued, 'competitor')} for changes`)
      refresh()
    } catch (err) {
      console.error('Error running monitoring:', err)
    } finally {
      setRunningMonitoring(false)
    }
  }

  const nameById = Object.fromEntries(competitors.map((c) => [c.id, c.company_name]))
  const unreadable = competitors.filter((c) => c.is_active !== false && c.unread_pages?.length > 0)
  const isFiltered = Boolean(categoryFilter || impactFilter)

  return (
    <>
      <PageHeader
        title="Monitoring"
        description="What changed on the pages you watch."
        actions={
          <>
            <Button
              variant="secondary"
              onClick={() => {
                fetchCompetitors()
                refresh()
              }}
            >
              Refresh
            </Button>
            <Button loading={runningMonitoring} onClick={handleRunMonitoring}>
              Check all now
            </Button>
          </>
        }
      />

      {unreadable.length > 0 && (
        <section className="surface mb-7" aria-labelledby="unreadable-title">
          <h2 id="unreadable-title" className="text-base text-danger">
            Some pages could not be read
          </h2>
          <p className="mt-1 text-sm text-muted">Changes on these pages are not noticed.</p>
          <div className="mt-4 space-y-4">
            {unreadable.map((c) => (
              <div key={c.id}>
                <h3 className="mb-1 text-sm">
                  <Link href={`/competitors?q=${encodeURIComponent(c.company_name)}`} className="link">
                    {c.company_name}
                  </Link>
                </h3>
                <UnreadPages pages={c.unread_pages} />
              </div>
            ))}
          </div>
        </section>
      )}

      <Tabs tabs={TABS} active={activeTab} onChange={setActiveTab} label="View" />

      {activeTab === 'changes' && (
        <div className="mt-6">
          <div className="flex flex-wrap items-center gap-3">
            <FilterSelect
              label="Category"
              allLabel="All categories"
              options={CHANGE_CATEGORIES}
              value={categoryFilter}
              onChange={setCategoryFilter}
            />
            <FilterSelect
              label="Impact"
              allLabel="Any impact"
              options={IMPACT_LEVELS}
              value={impactFilter}
              onChange={setImpactFilter}
            />
            {!loadingChanges && (
              <p className="ml-2 text-sm text-muted">{pluralize(changes.length, 'change')}</p>
            )}
          </div>

          <div className="mt-8">
            {loadingChanges ? (
              <SkeletonLoader count={5} height="96px" />
            ) : changes.length === 0 ? (
              isFiltered ? (
                <EmptyState
                  title="No changes match these filters"
                  description="Widen the category or impact to see more."
                  action={
                    <Button
                      variant="secondary"
                      onClick={() => {
                        setCategoryFilter('')
                        setImpactFilter('')
                      }}
                    >
                      Clear filters
                    </Button>
                  }
                />
              ) : (
                <EmptyState
                  title="No changes found yet"
                  description="Pages are compared with their last snapshot, so the first check only records a starting point."
                  action={
                    <Button loading={runningMonitoring} onClick={handleRunMonitoring}>
                      Check all now
                    </Button>
                  }
                />
              )
            ) : (
              <div className="space-y-6">
                {groupByDay(changes).map((group) => (
                  <section key={group.day} className="md:grid md:grid-cols-[9rem_minmax(0,1fr)] md:gap-4">
                    <h2 className="pb-3 text-base md:pt-6">
                      {group.day}
                    </h2>
                    <div className="surface">
                      {group.changes.map((change) => (
                        <ChangeEntry
                          key={change.id}
                          change={change}
                          competitorName={nameById[change.competitor_id]}
                          when={formatTime(change.created_at)}
                          onCompare={setComparedSnapshotId}
                        />
                      ))}
                    </div>
                  </section>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {activeTab === 'timeline' && (
        <div className="mt-6">
          {competitors.length > 0 && (
            <select
              aria-label="Competitor"
              value={selectedCompetitorId}
              onChange={(e) => setSelectedCompetitorId(e.target.value)}
              className="field max-w-xs"
            >
              {competitors.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.company_name}
                </option>
              ))}
            </select>
          )}

          <div className="mt-8">
            {loadingTimeline ? (
              <SkeletonLoader count={5} height="76px" />
            ) : timelineItems.length === 0 ? (
              <EmptyState
                title="Nothing recorded yet"
                description="Snapshots, changes and reports for this competitor are listed here as they happen."
              />
            ) : (
              <ol className="surface">
                {timelineItems.map((item) => (
                  <li
                    key={`${item.event_type}-${item.event_id}`}
                    className="row grid gap-x-8 gap-y-2 md:grid-cols-[11rem_minmax(0,1fr)_auto] md:items-baseline"
                  >
                    <time dateTime={item.created_at} className="text-sm text-muted">
                      {formatDateTime(item.created_at)}
                    </time>
                    <div>
                      <h3 className="text-base">
                        {item.event_type === 'change'
                          ? item.description
                          : TIMELINE_LABELS[item.event_type]}
                      </h3>
                      <p className="mt-0.5 text-sm text-muted">
                        {item.event_type === 'change'
                          ? `${item.category}, ${(item.impact_score || 'Medium').toLowerCase()} impact`
                          : item.description}
                      </p>
                    </div>
                    {item.event_type === 'snapshot' && (
                      <Button
                        variant="secondary"
                        size="sm"
                        className="justify-self-start"
                        onClick={() => setSelectedSnapshotId(item.event_id)}
                      >
                        View snapshot
                      </Button>
                    )}
                  </li>
                ))}
              </ol>
            )}
          </div>
        </div>
      )}

      <SnapshotViewModal
        isOpen={Boolean(selectedSnapshotId)}
        onClose={() => setSelectedSnapshotId(null)}
        snapshotId={selectedSnapshotId}
        onCompare={(snapshotId) => {
          setSelectedSnapshotId(null)
          setComparedSnapshotId(snapshotId)
        }}
      />
      <BeforeAfterModal
        snapshotId={comparedSnapshotId}
        onClose={() => setComparedSnapshotId(null)}
      />
    </>
  )
}

function FilterSelect({ label, allLabel, options, value, onChange }) {
  return (
    <select
      aria-label={label}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className="field w-auto"
    >
      <option value="">{allLabel}</option>
      {options.map((option) => (
        <option key={option} value={option}>
          {option}
        </option>
      ))}
    </select>
  )
}
