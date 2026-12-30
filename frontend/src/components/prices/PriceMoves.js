import { ArrowDown, ArrowUp, Minus, Plus } from 'lucide-react'
import { formatDate } from '@/utils/helpers'

const KINDS = {
  raised: { Icon: ArrowUp, text: 'went up' },
  lowered: { Icon: ArrowDown, text: 'went down' },
  added: { Icon: Plus, text: 'is new' },
  removed: { Icon: Minus, text: 'is gone' },
}

/** Price changes, newest first. moves: from GET /prices, with company_name */
export default function PriceMoves({ moves }) {
  return (
    <ul>
      {moves.map((move) => {
        const { Icon, text } = KINDS[move.kind]
        return (
          <li
            key={`${move.company_name}-${move.plan}-${move.kind}-${move.at}`}
            className="flex items-start gap-4 row"
          >
            <span className="mt-0.5 rounded-control bg-panel p-2" aria-hidden="true">
              <Icon className="h-4 w-4" />
            </span>
            <div className="min-w-0 flex-1">
              <p>
                <span className="font-semibold">{move.company_name}</span> {move.plan} {text}
              </p>
              <p className="mt-0.5">
                {move.before && <span className="text-muted line-through">{move.before}</span>}
                {move.before && move.after && ' '}
                {move.after && <span className="marked font-semibold">{move.after}</span>}
                {move.percent !== null && (
                  <span className="ml-2 whitespace-nowrap text-sm text-muted">
                    {move.percent > 0 ? '+' : ''}
                    {move.percent}%
                  </span>
                )}
              </p>
            </div>
            <time dateTime={move.at} className="shrink-0 text-sm text-muted">
              {formatDate(move.at)}
            </time>
          </li>
        )
      })}
    </ul>
  )
}
