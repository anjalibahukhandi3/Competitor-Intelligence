import Button from '@/components/ui/Button'
import { toLines } from '@/utils/helpers'

/** One detected change: who, what kind, what happened, and the text that moved. */
export default function ChangeEntry({ change, competitorName, when, onCompare }) {
  const removed = toLines(change.removed_content)
  const added = toLines(change.added_content)
  const impact = change.impact_score || 'Medium'

  return (
    <article className="row py-5">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 text-sm text-muted">
        <p>
          {competitorName && (
            <>
              <span className="font-semibold text-ink">{competitorName}</span>,{' '}
            </>
          )}
          {change.category.toLowerCase()}
        </p>
        <p>
          <span className={impact === 'High' ? 'font-bold text-danger' : ''}>
            {impact} impact
          </span>
          <span className="ml-4">{when}</span>
        </p>
      </div>

      <h3 className="mt-1.5 max-w-prose text-[17px] leading-snug">{change.summary}</h3>

      {(removed.length > 0 || added.length > 0) && (
        <dl className="mt-3 grid grid-cols-[4.75rem_minmax(0,1fr)] gap-y-1.5 text-sm">
          {removed.length > 0 && (
            <DiffLines label="Removed" lines={removed} className="text-muted line-through" />
          )}
          {added.length > 0 && <DiffLines label="Added" lines={added} className="marked sweep" />}
        </dl>
      )}

      {onCompare && change.snapshot_id && (
        <Button variant="secondary" size="sm" className="mt-3" onClick={() => onCompare(change.snapshot_id)}>
          See before and after
        </Button>
      )}
    </article>
  )
}

function DiffLines({ label, lines, className }) {
  return (
    <>
      <dt className="text-muted">{label}</dt>
      <dd>
        <ul className="space-y-1">
          {lines.map((line, index) => (
            <li key={index}>
              <span className={className}>{line}</span>
            </li>
          ))}
        </ul>
      </dd>
    </>
  )
}
