'use client'

import { useState } from 'react'
import toast from 'react-hot-toast'
import ComparisonTable from '@/components/compare/ComparisonTable'
import CompetitorModal from '@/components/competitors/CompetitorModal'
import Button from '@/components/ui/Button'
import EmptyState from '@/components/ui/EmptyState'
import ErrorComponent from '@/components/ui/ErrorComponent'
import PageHeader from '@/components/ui/PageHeader'
import SkeletonLoader from '@/components/ui/SkeletonLoader'
import { useLoad } from '@/hooks/useLoad'
import { comparisonApi, competitorsApi, reportsApi } from '@/services/api'
import { companyColour } from '@/utils/companyColours'

/** Also reads the full list, whose order decides each company's colour. */
async function loadComparison() {
  const [comparison, list] = await Promise.all([comparisonApi.get(), competitorsApi.getAll(1, 100)])
  const colours = Object.fromEntries(list.data.items.map(({ id }, index) => [id, companyColour(index)]))
  return { data: { items: comparison.data.items, colours } }
}

/** Columns shown at first. The rest are one click away. */
const SHOWN_AT_FIRST = 4

export default function ComparePage() {
  const { data, error, loading, reload } = useLoad(loadComparison)
  const [chosen, setChosen] = useState(null)
  const [adding, setAdding] = useState(null) // 'own' | 'competitor'

  const companies = data?.items ?? []
  const shownIds = chosen ?? companies.slice(0, SHOWN_AT_FIRST).map(({ competitor_id }) => competitor_id)
  const shown = companies.filter(({ competitor_id }) => shownIds.includes(competitor_id))
  const hasOwn = companies.some(({ is_own_company }) => is_own_company)

  const requestReport = async (competitorId, name) => {
    try {
      await reportsApi.triggerReport(competitorId)
      toast.success(`Collecting facts about ${name}. This takes a few minutes.`)
    } catch (err) {
      console.error('Failed to request report:', err)
    }
  }

  return (
    <>
      <PageHeader
        title="Compare"
        description="Prices, plans, features and hiring, side by side."
        actions={
          <>
            <Button variant="secondary" onClick={reload} disabled={loading}>
              Refresh
            </Button>
            {!loading && !error && !hasOwn && companies.length > 0 && (
              <Button onClick={() => setAdding('own')}>Add your company</Button>
            )}
          </>
        }
      />

      {loading && !data ? (
        <SkeletonLoader count={6} height="76px" />
      ) : error ? (
        <ErrorComponent title="The comparison could not be loaded" message={error} onRetry={reload} />
      ) : companies.length === 0 ? (
        <EmptyState
          title="Nothing to compare yet"
          description="Add a competitor and your own company, and they appear here next to each other."
          action={<Button onClick={() => setAdding('competitor')}>Add a competitor</Button>}
        />
      ) : (
        <>
          {companies.length > 1 && (
            <div role="group" aria-label="Companies to compare" className="mb-6 flex flex-wrap gap-2">
              {companies.map(({ competitor_id, company_name }) => {
                const isShown = shownIds.includes(competitor_id)
                return (
                  <button
                    key={competitor_id}
                    type="button"
                    aria-pressed={isShown}
                    onClick={() =>
                      setChosen(
                        isShown ? shownIds.filter((id) => id !== competitor_id) : [...shownIds, competitor_id]
                      )
                    }
                    className={`min-h-9 rounded-control border px-4 text-sm font-medium transition-colors ${
                      isShown ? 'brand border-key' : 'border-ink/40 text-ink hover:border-ink'
                    }`}
                  >
                    {company_name}
                  </button>
                )
              })}
            </div>
          )}
          {shown.length ? (
            <ComparisonTable companies={shown} colours={data.colours} onReport={requestReport} />
          ) : (
            <p className="py-10 text-muted">Choose at least one company above.</p>
          )}
        </>
      )}

      <CompetitorModal
        isOpen={Boolean(adding)}
        onClose={() => setAdding(null)}
        ownCompany={adding === 'own'}
        onSuccess={() => {
          setChosen(null)
          reload()
        }}
      />
    </>
  )
}
