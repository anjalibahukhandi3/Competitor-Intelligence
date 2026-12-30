import { ExternalLink } from 'lucide-react'
import { describeFee, formatRange } from '@/utils/trueCost'
import { stripProtocol } from '@/utils/helpers'

const WHEN = {
  late: 'Only if a payment is late or fails',
  early_repayment: 'Only if you end it early',
  optional: 'Only if you choose it',
}

/** The total for one product of a company, with the fees behind it. */
export default function CostRow({ company, cost, longest, period, included, onInclude }) {
  const { product, variant, lines, optional, extras, low, high, currency, isMinimum, lacksInterest } = cost
  const notCounted = [...optional.filter(({ id }) => !included.includes(id)), ...extras]
  const share = (amount) => `${longest ? Math.max((amount / longest) * 100, amount > 0 ? 1 : 0) : 0}%`

  return (
    <li className="row">
      <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
        <h3 className="text-base">
          {company.company_name}
          {company.is_own_company && <span className="font-normal text-muted"> (you)</span>}
          {(product || variant) && (
            <span className="block text-sm font-normal text-muted">{[product, variant].filter(Boolean).join(': ')}</span>
          )}
        </h3>
        {lines.length ? (
          <p className="tabular-nums">
            <span className="text-lg font-semibold">{formatRange(low, high, currency)}</span>{' '}
            <span className="text-sm text-muted">
              {isMinimum && 'or more '}
              {lacksInterest ? 'plus interest' : period}
            </span>
          </p>
        ) : (
          <p className="text-sm text-muted">Depends on what you choose below</p>
        )}
      </div>

      {lines.length > 0 && (
        <div aria-hidden="true" className="relative mt-3 h-3 overflow-hidden rounded-full bg-panel">
          <span className="absolute inset-y-0 left-0 rounded-full bg-key opacity-35 transition-[width] duration-300" style={{ width: share(high) }} />
          <span className="absolute inset-y-0 left-0 rounded-full bg-key transition-[width] duration-300" style={{ width: share(low) }} />
        </div>
      )}
      {lacksInterest && (
        <p className="mt-2 text-sm text-muted">No interest rate was found on the pages read, so only the fees are counted.</p>
      )}

      {optional.length > 0 && (
        <fieldset className="mt-3 text-sm">
          <legend className="text-muted">Count these if they apply</legend>
          {optional.map((fee) => (
            <label key={fee.id} className="mt-2 flex cursor-pointer items-start gap-2.5">
              <input
                type="checkbox"
                checked={included.includes(fee.id)}
                onChange={(e) => onInclude(fee.id, e.target.checked)}
                className="mt-0.5 h-4 w-4 accent-key"
              />
              <span>
                {fee.name}, {describeFee(fee)}{' '}
                {fee.condition && <span className="text-muted">({fee.condition})</span>}
              </span>
            </label>
          ))}
        </fieldset>
      )}

      <details className="mt-3 text-sm">
        <summary className="cursor-pointer text-muted hover:text-ink">What it is made of</summary>
        <ul className="mt-3 space-y-4">
          {lines.map((line) => (
            <Fee key={line.fee.id} fee={line.fee} amount={formatRange(line.low, line.high, currency)} hasTax={line.hasTax} />
          ))}
        </ul>
        {notCounted.length > 0 && (
          <>
            <h4 className="mt-6 font-semibold">Not counted above</h4>
            <ul className="mt-3 space-y-4">
              {notCounted.map((fee) => (
                <Fee key={fee.id} fee={fee} note={WHEN[fee.when] ?? 'Depends on how you use it'} />
              ))}
            </ul>
          </>
        )}
      </details>
    </li>
  )
}

function Fee({ fee, amount, hasTax, note }) {
  return (
    <li>
      <div className="flex justify-between gap-6">
        <p>
          <span className="font-medium">{fee.name}</span>
          <span className="text-muted">
            {' '}
            {describeFee(fee)}
          </span>
        </p>
        <p className="shrink-0 text-right tabular-nums">
          {amount ?? <span className="text-muted">{note}</span>}
          {hasTax && <span className="block text-muted">with GST</span>}
        </p>
      </div>
      {fee.condition && <p className="mt-1 text-muted">{fee.condition}</p>}
      {fee.note && <p className="mt-1 text-muted">{fee.note}</p>}
      <p className="mt-1 max-w-prose text-muted">
        “{fee.quote}”{' '}
        <a href={fee.source_url} target="_blank" rel="noopener noreferrer" className="link inline-flex items-center gap-1">
          {stripProtocol(fee.source_url)}
          <ExternalLink aria-hidden="true" className="h-3.5 w-3.5" />
        </a>
      </p>
    </li>
  )
}
