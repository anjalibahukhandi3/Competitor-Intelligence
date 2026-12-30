import { Check, CircleHelp, Minus, X } from 'lucide-react'
import { formatDate, pluralize, stripProtocol } from '@/utils/helpers'

const VERDICTS = {
  broken: { label: 'Most reviews on this disagree', Icon: X, tone: 'text-danger' },
  mixed: { label: 'Reviews on this are split', Icon: Minus, tone: 'text-ink' },
  kept: { label: 'Most reviews on this agree', Icon: Check, tone: 'text-key dark:text-ink' },
  not_enough_reviews: { label: 'Too few reviews mention it', Icon: CircleHelp, tone: 'text-muted' },
}

/** One claim from a company's website and what reviewers say about it. */
export default function PromiseRow({ promise, reviewsRead }) {
  const { label, Icon, tone } = VERDICTS[promise.verdict] ?? VERDICTS.not_enough_reviews
  const total = promise.supporting + promise.against

  return (
    <li className="row">
      <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-2">
        <div className="max-w-prose">
          <h3 className="text-base">{promise.claim}</h3>
          <p className="mt-1 text-sm text-muted">
            “{promise.quote}”{' '}
            <a href={promise.source_url} target="_blank" rel="noopener noreferrer" className="link">
              {stripProtocol(promise.source_url)}
            </a>
          </p>
        </div>
        <p className={`flex items-center gap-1.5 text-sm font-semibold ${tone}`}>
          <Icon aria-hidden="true" className="h-4 w-4" />
          {label}
        </p>
      </div>

      {total > 0 && (
        <p className="mt-2 text-sm">
          {total} of {pluralize(reviewsRead, 'review')} {total === 1 ? 'mentions' : 'mention'} this:{' '}
          {promise.supporting} for, {promise.against} against
        </p>
      )}
      {promise.reviews.length > 0 && (
        <details className="mt-2 text-sm">
          <summary className="cursor-pointer text-muted hover:text-ink">Read examples</summary>
          <ul className="mt-3 space-y-3">
            {promise.reviews.map((review) => (
              <li key={review.id} className="max-w-prose">
                <p className="text-muted">
                  {review.agrees ? 'Agrees' : 'Disagrees'}, {pluralize(review.stars, 'star')}, {formatDate(review.date)}
                </p>
                <p className="mt-0.5">{review.text}</p>
              </li>
            ))}
          </ul>
        </details>
      )}
    </li>
  )
}
