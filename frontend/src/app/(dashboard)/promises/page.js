'use client'

import { useState } from 'react'
import Link from 'next/link'
import AppStoreModal from '@/components/promises/AppStoreModal'
import PromiseRow from '@/components/promises/PromiseRow'
import Button from '@/components/ui/Button'
import EmptyState from '@/components/ui/EmptyState'
import ErrorComponent from '@/components/ui/ErrorComponent'
import PageHeader from '@/components/ui/PageHeader'
import Section from '@/components/ui/Section'
import SkeletonLoader from '@/components/ui/SkeletonLoader'
import { useLoad } from '@/hooks/useLoad'
import { useRefreshWhile } from '@/hooks/useRefreshWhile'
import { promisesApi } from '@/services/api'
import { formatDate, pluralize } from '@/utils/helpers'

const ORDER = ['broken', 'mixed', 'kept', 'not_enough_reviews']

export default function PromisesPage() {
  const { data, error, loading, reload } = useLoad(promisesApi.getAll)
  const [chosenId, setChosenId] = useState(null)
  const [asking, setAsking] = useState(null)

  const companies = data?.items ?? []
  useRefreshWhile(companies.some(({ status }) => status === 'running'), reload)
  const company =
    companies.find(({ competitor_id }) => competitor_id === chosenId) ??
    companies.find(({ checked_at }) => checked_at) ??
    companies[0]

  return (
    <>
      <PageHeader title="Promise check" description="What each company claims, next to what its app reviews say." />

      {loading && !data ? (
        <SkeletonLoader count={5} height="84px" />
      ) : error && !data ? (
        <ErrorComponent title="Promises could not be loaded" message={error} onRetry={reload} />
      ) : !company ? (
        <EmptyState
          title="No competitors yet"
          description="Add a competitor with an app to compare its claims with its reviews."
          action={
            <Link href="/competitors" className="link">
              Go to Competitors
            </Link>
          }
        />
      ) : (
        <>
          <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
            <select
              aria-label="Company"
              value={company.competitor_id}
              onChange={(e) => setChosenId(e.target.value)}
              className="field w-auto"
            >
              {companies.map(({ competitor_id, company_name, is_own_company }) => (
                <option key={competitor_id} value={competitor_id}>
                  {company_name}
                  {is_own_company ? ' (you)' : ''}
                </option>
              ))}
            </select>
            <Button loading={company.status === 'running'} onClick={() => setAsking(company)}>
              {company.checked_at ? 'Check again' : 'Check promises'}
            </Button>
          </div>
          <CompanyPromises company={company} />
        </>
      )}

      <AppStoreModal company={asking} onClose={() => setAsking(null)} onStarted={reload} />
    </>
  )
}

function CompanyPromises({ company }) {
  const promises = [...company.promises].sort((a, b) => ORDER.indexOf(a.verdict) - ORDER.indexOf(b.verdict))
  const isRunning = company.status === 'running'

  return (
    <Section title={company.company_name}>
      {isRunning && (
        <p role="status" className="pb-4 text-muted">
          Reading the website and the reviews. This takes about a minute.
        </p>
      )}
      {company.status === 'failed' && (
        <p role="alert" className="pb-4 text-danger">
          {company.error || 'The last check did not finish. Please try again.'}
        </p>
      )}
      {company.checked_at ? (
        <>
          <p className="pb-2 text-sm text-muted">
            {pluralize(company.reviews_read, 'App Store review')}
            {company.reviews_from &&
              ` from ${formatDate(company.reviews_from)} to ${formatDate(company.reviews_to)}`}
            {company.app_name && ` of ${company.app_name}`}. Checked {formatDate(company.checked_at)}.
            {company.rating !== null && ` Its overall App Store rating is ${company.rating} out of 5.`}
          </p>
          {promises.length ? (
            <ul>
              {promises.map((promise) => (
                <PromiseRow key={promise.id} promise={promise} reviewsRead={company.reviews_read} />
              ))}
            </ul>
          ) : (
            <p className="text-muted">The homepage makes no claim that reviews could confirm.</p>
          )}
          <p className="pt-4 text-sm text-muted">
            People often review an app when something went wrong, and AI matched the reviews to each claim. Treat this as a lead, not proof.
          </p>
        </>
      ) : (
        !isRunning && <p className="text-muted">Not checked yet. You need the link to its App Store page.</p>
      )}
    </Section>
  )
}
