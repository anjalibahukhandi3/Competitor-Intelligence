import { MoreHorizontal } from 'lucide-react'
import Menu from '@/components/ui/Menu'
import { formatDate, stripProtocol } from '@/utils/helpers'

export const COMPETITOR_COLUMNS =
  'md:grid-cols-[minmax(0,2.4fr)_minmax(0,1.2fr)_minmax(0,1.2fr)_7rem_6.5rem_2.5rem]'

export default function CompetitorRow({
  competitor,
  onView,
  onEdit,
  onDelete,
  onGenerateReport,
  onMonitorNow,
  onWatch,
  onToggleOwn,
  onToggleActive,
}) {
  const isActive = competitor.is_active !== false
  const hasUnreadPages = isActive && competitor.unread_pages?.length > 0
  const actions = [
    ['View', onView],
    ['Edit', onEdit],
    ['Generate report', onGenerateReport],
    ['Check for changes now', onMonitorNow],
    ['Choose what to watch', onWatch],
    [isActive ? 'Pause checks' : 'Resume checks', onToggleActive],
    [competitor.is_own_company ? 'This is not my company' : 'This is my company', onToggleOwn],
  ]

  return (
    <li
      className={`row group relative grid gap-x-5 gap-y-1 pr-12 md:first:pt-4 md:items-center md:pr-0 ${COMPETITOR_COLUMNS}`}
    >
      <div>
        <h3 className="text-base">
          <button type="button" onClick={() => onView(competitor)} className="text-left hover:underline">
            {competitor.company_name}
          </button>
          {competitor.is_own_company && <span className="marked ml-2 text-xs font-semibold">You</span>}
        </h3>
        <a
          href={competitor.website}
          target="_blank"
          rel="noopener noreferrer"
          className="block truncate text-sm text-muted hover:text-ink hover:underline"
        >
          {stripProtocol(competitor.website)}
        </a>
      </div>

      <p className="text-sm empty:hidden md:empty:block">{competitor.industry}</p>
      <p className="text-sm empty:hidden md:empty:block">{competitor.country}</p>
      <p className="text-sm text-muted">
        <span className="md:hidden">Added </span>
        {formatDate(competitor.created_at)}
      </p>
      {hasUnreadPages ? (
        <button
          type="button"
          onClick={() => onView(competitor)}
          className="justify-self-start text-left text-sm text-danger hover:underline"
        >
          {competitor.unread_pages.length < competitor.watched_pages.length ? 'Partly read' : 'Not readable'}
        </button>
      ) : (
        <p className={`text-sm ${isActive ? '' : 'text-muted'}`}>{isActive ? 'Active' : 'Paused'}</p>
      )}

      <div className="absolute right-0 top-3 group-first:-top-1 md:static">
        <Menu
          label={`Actions for ${competitor.company_name}`}
          trigger={<MoreHorizontal className="h-5 w-5" />}
          triggerClassName="rounded-control p-2.5 text-muted hover:bg-panel hover:text-ink"
        >
          {(close) => (
            <>
              {actions.map(([label, action]) => (
                <button
                  key={label}
                  type="button"
                  className="menu-item"
                  onClick={() => {
                    close()
                    action(competitor)
                  }}
                >
                  {label}
                </button>
              ))}
              <button
                type="button"
                className="menu-item text-danger"
                onClick={() => {
                  close()
                  onDelete(competitor)
                }}
              >
                Delete
              </button>
            </>
          )}
        </Menu>
      </div>
    </li>
  )
}
