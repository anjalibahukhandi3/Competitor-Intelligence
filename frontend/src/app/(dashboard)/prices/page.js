'use client'

import { useState } from 'react'
import Link from 'next/link'
import PriceChart, { MAX_LINES, amountAt, formatAmount, lineColor } from '@/components/prices/PriceChart'
import PriceMoves from '@/components/prices/PriceMoves'
import EmptyState from '@/components/ui/EmptyState'
import ErrorComponent from '@/components/ui/ErrorComponent'
import PageHeader from '@/components/ui/PageHeader'
import Section from '@/components/ui/Section'
import SkeletonLoader from '@/components/ui/SkeletonLoader'
import Tabs from '@/components/ui/Tabs'
import { useLoad } from '@/hooks/useLoad'
import { pricesApi } from '@/services/api'
import { formatDate } from '@/utils/helpers'

const DAY = 86400000
const RANGES = [
  { id: 91, label: '3 months' },
  { id: 183, label: '6 months' },
  { id: 365, label: '1 year' },
  { id: 0, label: 'All' },
]

export default function PricesPage() {
  const { data, error, loading, reload } = useLoad(pricesApi.getHistory)
  const [chosenId, setChosenId] = useState(null)
  const [range, setRange] = useState(183)

  const companies = data?.items ?? []
  const known = companies.filter((company) => company.plans.some((plan) => plan.points.length))
  const moves = companies
    .flatMap(({ company_name, moves: list }) => list.map((move) => ({ ...move, company_name })))
    .sort((a, b) => new Date(b.at) - new Date(a.at))
  // Opens on the company whose prices moved last.
  const company =
    known.find(({ competitor_id }) => competitor_id === chosenId) ??
    known.find(({ company_name }) => company_name === moves[0]?.company_name) ??
    known[0]

  return (
    <>
      <PageHeader title="Price history" description="What every plan cost, and when it changed." />
      {loading ? (
        <SkeletonLoader count={5} height="72px" />
      ) : error ? (
        <ErrorComponent title="Prices could not be loaded" message={error} onRetry={reload} />
      ) : !company ? (
        <EmptyState
          title="No prices yet"
          description="Prices are read each time a competitor’s pricing page is checked or a report is made. The first check sets the starting point."
          action={
            <Link href="/monitoring" className="link">
              Go to Monitoring
            </Link>
          }
        />
      ) : (
        <>
          <div className="mb-6 flex flex-wrap items-center gap-4">
            <Tabs tabs={RANGES} active={range} onChange={setRange} label="Period" />
            <select
              aria-label="Company"
              value={company.competitor_id}
              onChange={(e) => setChosenId(e.target.value)}
              className="field w-auto"
            >
              {known.map(({ competitor_id, company_name, is_own_company }) => (
                <option key={competitor_id} value={competitor_id}>
                  {company_name}
                  {is_own_company ? ' (you)' : ''}
                </option>
              ))}
            </select>
          </div>
          <CompanyPrices key={company.competitor_id} company={company} range={range} />
          <Section title="All price changes" className="mt-8">
            {moves.length ? (
              <PriceMoves moves={moves} />
            ) : (
              <p className="text-muted">No price has changed since the first check.</p>
            )}
          </Section>
        </>
      )}
    </>
  )
}

function CompanyPrices({ company, range }) {
  const [hidden, setHidden] = useState([])
  const charted = company.plans
    .filter((plan) => plan.points.length)
    .slice(0, MAX_LINES)
    // The colour belongs to the plan, so hiding one does not repaint the others.
    .map((plan, index) => ({ ...plan, color: lineColor(index) }))
  const uncharted = company.plans.filter((plan) => !charted.some(({ key }) => key === plan.key))
  const plans = charted.filter(({ key }) => !hidden.includes(key))

  const to = Date.now()
  const first = new Date(company.first_read_at).getTime()
  // A single day would have no width.
  const from = range ? to - range * DAY : Math.min(first, to - 7 * DAY)
  const readings = [...new Set(charted.flatMap((plan) => plan.points.map(({ at }) => at)))].sort().reverse()

  return (
    <Section title={`${company.company_name}, price per month`}>
      <ul className="flex flex-wrap gap-2 pb-4" aria-label="Plans in the chart">
        {charted.map((plan) => {
          const isShown = !hidden.includes(plan.key)
          return (
            <li key={plan.key}>
              <button
                type="button"
                aria-pressed={isShown}
                onClick={() =>
                  setHidden((keys) => (isShown ? [...keys, plan.key] : keys.filter((key) => key !== plan.key)))
                }
                className={`flex min-h-9 items-center gap-2 rounded-control border px-3.5 text-sm ${
                  isShown ? 'border-edge' : 'border-line text-muted'
                }`}
              >
                <span
                  aria-hidden="true"
                  className="h-[3px] w-4 rounded-full"
                  style={{ background: isShown ? plan.color : 'rgb(var(--line))' }}
                />
                {plan.name}
                <span className={isShown ? 'font-semibold' : ''}>{plan.current_price ?? 'gone'}</span>
              </button>
            </li>
          )
        })}
      </ul>

      {plans.length ? (
        <PriceChart
          plans={plans}
          from={from}
          to={to}
          label={`Prices of ${plans.map(({ name }) => name).join(', ')} over time. The table below has the same numbers.`}
        />
      ) : (
        <p className="py-10 text-center text-muted">Choose a plan above to see its price.</p>
      )}

      {uncharted.length > 0 && (
        <p className="pt-4 text-sm text-muted">
          Without a monthly price: {uncharted.map(({ name, current_price }) => (current_price ? `${name} (${current_price})` : name)).join(', ')}
        </p>
      )}

      <details className="pt-4 text-sm">
        <summary className="cursor-pointer text-muted hover:text-ink">Show the numbers</summary>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left tabular-nums">
            <thead className="text-muted">
              <tr>
                <th className="py-2 pr-6 font-normal">Checked</th>
                {charted.map((plan) => (
                  <th key={plan.key} className="py-2 pr-6 font-normal">
                    {plan.name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {readings.map((at) => (
                <tr key={at} className="border-t border-line">
                  <th className="whitespace-nowrap py-2 pr-6 font-normal">{formatDate(at)}</th>
                  {charted.map((plan) => {
                    const amount = amountAt(plan, new Date(at).getTime())
                    return (
                      <td key={plan.key} className="py-2 pr-6">
                        {amount === null ? '–' : amount === 0 ? 'Free' : formatAmount(amount, plan.currency)}
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </Section>
  )
}
