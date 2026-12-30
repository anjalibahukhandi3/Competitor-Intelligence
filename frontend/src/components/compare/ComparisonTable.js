import Button from '@/components/ui/Button'
import { formatDate, stripProtocol } from '@/utils/helpers'

const HIRING = { hiring: 'Growing', stable: 'Steady', contracting: 'Shrinking' }

/**
 * Companies as columns, facts as rows.
 * companies: from GET /comparison. colours: competitor id to colour
 */
export default function ComparisonTable({ companies, colours, onReport }) {
  const paid = companies.map((company) => company.lowest_paid_plan).filter(Boolean)
  // Amounts in different currencies cannot be ranked.
  const comparable = paid.length > 1 && new Set(paid.map(({ currency }) => currency)).size === 1
  const amounts = paid.map(({ monthly_amount }) => monthly_amount)
  const cheapest = comparable ? Math.min(...amounts) : null
  const highest = comparable ? Math.max(...amounts) : null
  const mostRoles = Math.max(1, ...companies.map(({ open_roles }) => open_roles ?? 0))

  const rows = [
    [
      'Cheapest paid plan',
      ({ lowest_paid_plan: plan, competitor_id }) =>
        plan && (
          <>
            <span className={`font-display text-xl font-bold ${plan.monthly_amount === cheapest ? 'marked' : ''}`}>
              {plan.price}
            </span>
            <span className="mt-1 block text-sm text-muted">{plan.name}</span>
            {comparable && <Bar share={plan.monthly_amount / highest} colour={colours[competitor_id]} />}
          </>
        ),
    ],
    ['Free plan', ({ has_free_plan }) => (has_free_plan === null ? null : has_free_plan ? 'Yes' : 'No')],
    [
      'All plans',
      ({ plans }) =>
        plans.length > 0 && (
          <ul className="space-y-1.5">
            {plans.map((plan) => (
              <li key={plan.name} className="flex justify-between gap-4">
                <span>{plan.name}</span>
                <span className="text-right font-semibold">{plan.price}</span>
              </li>
            ))}
          </ul>
        ),
    ],
    ['Stands out for', ({ features }) => <List items={features} />],
    ['Made for', ({ target_customers }) => <List items={target_customers} />],
    [
      'Open jobs',
      ({ open_roles, hiring_departments, competitor_id }) =>
        open_roles !== null && (
          <>
            <span className="font-display text-xl font-bold">{open_roles}</span>
            {hiring_departments.length > 0 && (
              <span className="mt-1 block text-sm text-muted">{hiring_departments.join(', ')}</span>
            )}
            <Bar share={open_roles / mostRoles} colour={colours[competitor_id]} />
          </>
        ),
    ],
    ['Team size is', ({ hiring_trend }) => HIRING[hiring_trend]],
    ['Changes in 30 days', ({ changes_last_30_days }) => String(changes_last_30_days)],
    [
      'Information from',
      ({ report_created_at, prices_read_at, competitor_id, company_name }) => {
        const latest = [report_created_at, prices_read_at].filter(Boolean).sort().at(-1)
        return (
          <>
            {latest && <span className="block">{formatDate(latest)}</span>}
            <Button
              variant="quiet"
              size="sm"
              className="-ml-4 mt-1"
              aria-label={`${report_created_at ? 'Update' : 'Collect'} facts about ${company_name}`}
              onClick={() => onReport(competitor_id, company_name)}
            >
              {report_created_at ? 'Update' : 'Collect facts'}
            </Button>
          </>
        )
      },
    ],
  ]

  return (
    <div className="overflow-x-auto rounded-sheet border border-line bg-paper p-2" tabIndex={0} role="region" aria-label="Comparison table">
      <table className="w-full border-separate border-spacing-0 text-left align-top">
        <thead>
          <tr>
            <td className="sticky left-0 z-10 w-28 min-w-28 border-b border-line bg-paper p-4 sm:w-40 sm:min-w-40" />
            {companies.map((company) => (
              <th
                key={company.competitor_id}
                scope="col"
                className={`min-w-48 lg:min-w-44 border-b border-line p-4 align-top font-normal ${company.is_own_company ? 'bg-panel' : ''}`}
              >
                <span
                  aria-hidden="true"
                  className="mb-3 block h-2.5 w-10 rounded-full"
                  style={{ background: colours[company.competitor_id] }}
                />
                <span className="font-display text-lg font-semibold">{company.company_name}</span>
                {company.is_own_company && <span className="marked ml-2 text-xs font-semibold">You</span>}
                <a
                  href={company.website}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="block truncate text-sm text-muted hover:text-ink hover:underline"
                >
                  {stripProtocol(company.website)}
                </a>
                {company.tagline && <span className="mt-2 block text-sm">{company.tagline}</span>}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map(([label, render]) => (
            <tr key={label} className="group">
              <th
                scope="row"
                className="sticky left-0 z-10 border-b border-line bg-paper p-4 align-top text-sm font-semibold group-last:border-b-0"
              >
                {label}
              </th>
              {companies.map((company) => (
                <td
                  key={company.competitor_id}
                  className={`border-b border-line p-4 align-top group-last:border-b-0 ${company.is_own_company ? 'bg-panel' : ''}`}
                >
                  {render(company) || <span className="text-muted">Not known yet</span>}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function Bar({ share, colour }) {
  return (
    <span aria-hidden="true" className="mt-2 block h-2.5 overflow-hidden rounded-full bg-line/60">
      <span className="grow-x block h-full rounded-full" style={{ width: `${share * 100}%`, background: colour }} />
    </span>
  )
}

function List({ items }) {
  if (!items.length) return <span className="text-muted">Not known yet</span>
  return (
    <ul className="list-disc space-y-1 pl-4 marker:text-edge">
      {items.map((item) => (
        <li key={item}>{item}</li>
      ))}
    </ul>
  )
}
