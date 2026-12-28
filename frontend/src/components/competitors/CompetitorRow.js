import { MoreHorizontal } from 'lucide-react'
import Menu from '@/components/ui/Menu'
import { formatDate, stripProtocol } from '@/utils/helpers'

export const COMPETITOR_COLUMNS =
  'md:grid-cols-[minmax(0,2.4fr)_minmax(0,1.2fr)_minmax(0,1.2fr)_7rem_4.5rem_2.5rem]'

export default function CompetitorRow({
  competitor,
  onView,
  onEdit,
  onDelete,
  onGenerateReport,
  onMonitorNow,
}) {
  const actions = [
    ['View', onView],
    ['Edit', onEdit],
    ['Generate report', onGenerateReport],
    ['Check for changes now', onMonitorNow],
  ]
  const isActive = competitor.is_active !== false

  return (
    <li
      className={`relative grid gap-x-5 gap-y-1 border-b border-line py-4 pr-12 md:items-center md:pr-0 ${COMPETITOR_COLUMNS}`}
    >
      <div>
        <h3 className="text-base">
          <button type="button" onClick={() => onView(competitor)} className="text-left hover:underline">
            {competitor.company_name}
          </button>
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
      <p className={`text-sm ${isActive ? '' : 'text-muted'}`}>{isActive ? 'Active' : 'Paused'}</p>

      <div className="absolute right-0 top-3 md:static">
        <Menu
          label={`Actions for ${competitor.company_name}`}
          trigger={<MoreHorizontal className="h-5 w-5" />}
          triggerClassName="rounded-[3px] p-2.5 text-muted hover:bg-panel hover:text-ink"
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
                className="menu-item mt-1.5 border-t border-line text-danger"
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
