'use client'

import { useId, useState } from 'react'
import Link from 'next/link'
import WatchModal from '@/components/competitors/WatchModal'
import CompanyPages from '@/components/costs/CompanyPages'
import CostRow from '@/components/costs/CostRow'
import EmptyState from '@/components/ui/EmptyState'
import ErrorComponent from '@/components/ui/ErrorComponent'
import PageHeader from '@/components/ui/PageHeader'
import Section from '@/components/ui/Section'
import SkeletonLoader from '@/components/ui/SkeletonLoader'
import Tabs from '@/components/ui/Tabs'
import { useLoad } from '@/hooks/useLoad'
import { useRefreshWhile } from '@/hooks/useRefreshWhile'
import { competitorsApi, feesApi } from '@/services/api'
import { USES, formatMoney, trueCosts } from '@/utils/trueCost'

/** Also reads the competitors, for the pages each one is watched on. */
async function loadFees() {
  const [fees, list] = await Promise.all([feesApi.getAll(), competitorsApi.getAll(1, 100)])
  return { data: { companies: fees.data.items, competitors: list.data.items } }
}

const startValues = ({ inputs }) => Object.fromEntries(Object.entries(inputs).map(([key, { start }]) => [key, start]))

export default function TrueCostPage() {
  const { data, error, loading, reload } = useLoad(loadFees)
  const [chosenUse, setChosenUse] = useState(null)
  const [values, setValues] = useState(() => Object.fromEntries(USES.map((use) => [use.id, startValues(use)])))
  const [included, setIncluded] = useState([])
  const [choosingPages, setChoosingPages] = useState(null)

  const companies = data?.companies ?? []
  useRefreshWhile(companies.some(({ status }) => status === 'running'), reload)

  const usesWithFees = USES.filter(({ id }) => companies.some(({ fees }) => fees.some((fee) => fee.use === id)))
  const use = usesWithFees.find(({ id }) => id === chosenUse) ?? usesWithFees[0]
  const inputs = use && values[use.id]

  const costs = use
    ? companies.flatMap((company) =>
        trueCosts(company.fees, use.id, inputs, included).map((cost) => ({ company, cost }))
      )
    : []
  // Totals in different currencies can't be ranked, so only the most common one is.
  const known = costs.filter(({ cost }) => cost.lines.length)
  const count = (currency) => known.filter(({ cost }) => cost.currency === currency).length
  const currency = known.map(({ cost }) => cost.currency).sort((a, b) => count(b) - count(a))[0] ?? 'INR'
  const ranked = known
    .filter(({ cost }) => cost.currency === currency)
    .sort((a, b) => a.cost.lacksInterest - b.cost.lacksInterest || a.cost.low + a.cost.high - b.cost.low - b.cost.high)
  const longest = Math.max(0, ...ranked.map(({ cost }) => cost.high))
  const undecided = costs.filter(({ cost }) => !cost.lines.length && cost.conditional.length)
  const shown = [...ranked, ...undecided]
  const absent = companies.filter((company) => !shown.some((entry) => entry.company === company))

  const include = (id, isIncluded) =>
    setIncluded((ids) => (isIncluded ? [...ids, id] : ids.filter((other) => other !== id)))

  const readFees = async ({ competitor_id }) => {
    try {
      await feesApi.read(competitor_id)
      reload()
    } catch (err) {
      console.error('Failed to start reading fees:', err)
    }
  }

  return (
    <>
      <PageHeader title="True cost" description="What a customer really pays, with every fee added up." />

      {loading && !data ? (
        <SkeletonLoader count={5} height="84px" />
      ) : error && !data ? (
        <ErrorComponent title="Fees could not be loaded" message={error} onRetry={reload} />
      ) : companies.length === 0 ? (
        <EmptyState
          title="No competitors yet"
          description="Add a competitor, then choose the pages that list its fees."
          action={
            <Link href="/competitors" className="link">
              Go to Competitors
            </Link>
          }
        />
      ) : (
        <>
          {use && (
            <>
              <div className="mb-6 max-w-full overflow-x-auto">
                <Tabs tabs={usesWithFees} active={use.id} onChange={setChosenUse} label="What the customer wants to do" />
              </div>
              <Section title={use.question}>
                {Object.keys(use.inputs).length > 0 && (
                  <div className="mb-4 grid gap-x-10 gap-y-5 sm:grid-cols-2">
                    {Object.entries(use.inputs).map(([key, input]) => (
                      <Slider
                        key={`${use.id}-${key}`}
                        {...input}
                        value={inputs[key]}
                        text={key === 'months' ? String(inputs[key]) : formatMoney(inputs[key], currency)}
                        onChange={(value) => setValues((all) => ({ ...all, [use.id]: { ...all[use.id], [key]: value } }))}
                      />
                    ))}
                  </div>
                )}
                <ol>
                  {shown.map(({ company, cost }) => (
                    <CostRow
                      key={`${company.competitor_id}|${cost.key}`}
                      company={company}
                      cost={cost}
                      longest={longest}
                      period={use.period}
                      included={included}
                      onInclude={include}
                    />
                  ))}
                </ol>
                {absent.length > 0 && (
                  <p className="pt-4 text-sm text-muted">
                    No comparable fee found for {absent.map(({ company_name }) => company_name).join(', ')}. That does not mean it is free.
                  </p>
                )}
                <p className="pt-4 text-sm text-muted">
                  A guide, not a quote. Loan interest assumes equal monthly payments, and GST is counted at 18%.
                </p>
              </Section>
            </>
          )}

          <Section title="Pages the fees come from" className={use ? 'mt-8' : ''}>
            <CompanyPages
              companies={companies}
              competitors={data.competitors}
              onRead={readFees}
              onChoosePages={setChoosingPages}
            />
          </Section>
        </>
      )}

      <WatchModal competitor={choosingPages} onClose={() => setChoosingPages(null)} onSuccess={reload} />
    </>
  )
}

function Slider({ label, text, value, onChange, min, max, step }) {
  const id = useId()
  return (
    <div>
      <div className="flex justify-between gap-4 text-sm">
        <label htmlFor={id} className="font-medium">
          {label}
        </label>
        <output htmlFor={id} className="font-semibold tabular-nums">
          {text}
        </output>
      </div>
      <input
        id={id}
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        aria-valuetext={text}
        onChange={(e) => onChange(Number(e.target.value))}
        className="mt-2 h-6 w-full accent-key"
      />
    </div>
  )
}
