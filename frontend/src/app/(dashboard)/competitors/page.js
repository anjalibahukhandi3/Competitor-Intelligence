'use client'

import { Suspense, useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'next/navigation'
import toast from 'react-hot-toast'
import CompetitorModal from '@/components/competitors/CompetitorModal'
import CompetitorRow, { COMPETITOR_COLUMNS } from '@/components/competitors/CompetitorRow'
import CompetitorViewModal from '@/components/competitors/CompetitorViewModal'
import WatchModal from '@/components/competitors/WatchModal'
import Button from '@/components/ui/Button'
import ConfirmModal from '@/components/ui/ConfirmModal'
import EmptyState from '@/components/ui/EmptyState'
import ErrorComponent from '@/components/ui/ErrorComponent'
import PageHeader from '@/components/ui/PageHeader'
import SkeletonLoader from '@/components/ui/SkeletonLoader'
import { competitorsApi, monitoringApi, reportsApi } from '@/services/api'
import { getErrorMessage, pluralize } from '@/utils/helpers'

export default function CompetitorsPage() {
  // useSearchParams needs a Suspense boundary for the page to prerender.
  return (
    <Suspense fallback={<SkeletonLoader count={6} />}>
      <CompetitorsView />
    </Suspense>
  )
}

function CompetitorsView() {
  const searchParams = useSearchParams()
  const linkedQuery = searchParams.get('q') || ''

  const [competitors, setCompetitors] = useState([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [searchQuery, setSearchQuery] = useState(linkedQuery)

  // Modal States
  const [isModalOpen, setIsModalOpen] = useState(false)
  const [editingCompetitor, setEditingCompetitor] = useState(null)

  const [viewingCompetitor, setViewingCompetitor] = useState(null)

  const [watchingCompetitor, setWatchingCompetitor] = useState(null)

  const [deletingCompetitor, setDeletingCompetitor] = useState(null)
  const [deleteLoading, setDeleteLoading] = useState(false)

  // Fetch competitors from backend
  const fetchCompetitors = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const response = await competitorsApi.getAll(1, 100)
      const data = response.data
      const items = data.items || (Array.isArray(data) ? data : [])
      setCompetitors(items)
      setTotal(data.total ?? items.length)
    } catch (err) {
      console.error('Failed to load competitors:', err)
      setError(getErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchCompetitors()
  }, [fetchCompetitors])

  // The search box in the top bar lands here with ?q=
  useEffect(() => {
    setSearchQuery(linkedQuery)
  }, [linkedQuery])

  // Open modal to add a new competitor
  const handleOpenAddModal = () => {
    setEditingCompetitor(null)
    setIsModalOpen(true)
  }

  // Open modal to edit an existing competitor
  const handleOpenEditModal = (competitor) => {
    setEditingCompetitor(competitor)
    setIsModalOpen(true)
  }

  const handleConfirmDelete = async () => {
    if (!deletingCompetitor) return
    setDeleteLoading(true)
    try {
      await competitorsApi.delete(deletingCompetitor.id)
      toast.success(`${deletingCompetitor.company_name} deleted`)
      setDeletingCompetitor(null)
      fetchCompetitors()
    } catch (err) {
      console.error('Failed to delete competitor:', err)
    } finally {
      setDeleteLoading(false)
    }
  }

  // Handle Generate Report
  const handleGenerateReport = async (competitor) => {
    try {
      await reportsApi.triggerReport(competitor.id)
      toast.success(`Report on ${competitor.company_name} queued`)
    } catch (err) {
      console.error('Failed to trigger report:', err)
    }
  }

  // Handle Monitor Now
  const handleMonitorNow = async (competitor) => {
    try {
      await monitoringApi.triggerForCompetitor(competitor.id)
      toast.success(`Checking ${competitor.company_name} for changes`)
    } catch (err) {
      console.error('Failed to trigger monitoring scan:', err)
    }
  }

  const handleToggleOwn = async (competitor) => {
    try {
      const isOwn = !competitor.is_own_company
      await competitorsApi.update(competitor.id, { is_own_company: isOwn })
      toast.success(
        isOwn
          ? `${competitor.company_name} is now your company in comparisons`
          : `${competitor.company_name} is a competitor again`
      )
      fetchCompetitors()
    } catch (err) {
      console.error('Failed to mark own company:', err)
    }
  }

  const handleToggleActive = async (competitor) => {
    try {
      const isActive = competitor.is_active === false
      await competitorsApi.update(competitor.id, { is_active: isActive })
      toast.success(
        isActive
          ? `${competitor.company_name} is checked again`
          : `${competitor.company_name} is paused and will not be checked`
      )
      fetchCompetitors()
    } catch (err) {
      console.error('Failed to pause or resume:', err)
    }
  }

  // Filter competitors by search query
  const filteredCompetitors = competitors.filter((c) => {
    if (!searchQuery.trim()) return true
    const q = searchQuery.toLowerCase()
    return (
      c.company_name?.toLowerCase().includes(q) ||
      c.website?.toLowerCase().includes(q) ||
      c.industry?.toLowerCase().includes(q) ||
      c.country?.toLowerCase().includes(q)
    )
  })

  return (
    <>
      <PageHeader
        title="Competitors"
        description={
          loading ? 'Loading…' : error ? undefined : `${pluralize(total, 'company', 'companies')} on your list.`
        }
        actions={
          <>
            <Button variant="secondary" onClick={fetchCompetitors} disabled={loading}>
              Refresh
            </Button>
            <Button onClick={handleOpenAddModal}>Add competitor</Button>
          </>
        }
      />

      {competitors.length > 0 && (
        <div className="mb-7 flex flex-wrap items-center gap-x-5 gap-y-2">
          <input
            type="search"
            aria-label="Filter competitors"
            placeholder="Filter by name, website, industry or country"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="field max-w-sm"
          />
          {searchQuery.trim() && (
            <p className="text-sm text-muted">
              {filteredCompetitors.length} of {competitors.length}
            </p>
          )}
        </div>
      )}

      {loading ? (
        <SkeletonLoader count={6} height="76px" />
      ) : error ? (
        <ErrorComponent
          title="Competitors could not be loaded"
          message={error}
          onRetry={fetchCompetitors}
        />
      ) : competitors.length === 0 ? (
        <EmptyState
          title="No competitors yet"
          description="Add a company and its homepage and pricing page will be checked for changes."
          action={<Button onClick={handleOpenAddModal}>Add your first competitor</Button>}
        />
      ) : filteredCompetitors.length === 0 ? (
        <EmptyState
          title={`Nothing matches “${searchQuery}”`}
          description="Try part of the company name or its web address."
          action={
            <Button variant="secondary" onClick={() => setSearchQuery('')}>
              Clear filter
            </Button>
          }
        />
      ) : (
        <div className="surface">
          <div className={`row-head gap-x-5 ${COMPETITOR_COLUMNS}`} aria-hidden="true">
            <span>Company</span>
            <span>Industry</span>
            <span>Country</span>
            <span>Added</span>
            <span>Status</span>
          </div>
          <ul>
            {filteredCompetitors.map((competitor) => (
              <CompetitorRow
                key={competitor.id}
                competitor={competitor}
                onView={setViewingCompetitor}
                onEdit={handleOpenEditModal}
                onDelete={setDeletingCompetitor}
                onGenerateReport={handleGenerateReport}
                onMonitorNow={handleMonitorNow}
                onWatch={setWatchingCompetitor}
                onToggleOwn={handleToggleOwn}
                onToggleActive={handleToggleActive}
              />
            ))}
          </ul>
        </div>
      )}

      <CompetitorModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        competitor={editingCompetitor}
        onSuccess={fetchCompetitors}
      />
      <CompetitorViewModal
        isOpen={Boolean(viewingCompetitor)}
        onClose={() => setViewingCompetitor(null)}
        competitor={viewingCompetitor}
        onEdit={handleOpenEditModal}
        onGenerateReport={handleGenerateReport}
        onMonitorNow={handleMonitorNow}
        onWatch={setWatchingCompetitor}
      />
      <WatchModal
        competitor={watchingCompetitor}
        onClose={() => setWatchingCompetitor(null)}
        onSuccess={fetchCompetitors}
      />
      <ConfirmModal
        isOpen={Boolean(deletingCompetitor)}
        onClose={() => setDeletingCompetitor(null)}
        onConfirm={handleConfirmDelete}
        title={`Delete ${deletingCompetitor?.company_name}?`}
        message="Its snapshots, changes and reports are deleted too. This cannot be undone."
        confirmText="Delete competitor"
        loading={deleteLoading}
      />
    </>
  )
}
