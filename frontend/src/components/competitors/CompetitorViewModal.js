import Modal from '@/components/ui/Modal'
import Button from '@/components/ui/Button'
import { CHECK_INTERVALS } from '@/utils/constants'
import { formatDate, formatDateTime, stripProtocol } from '@/utils/helpers'

export default function CompetitorViewModal({
  isOpen,
  onClose,
  competitor,
  onEdit,
  onGenerateReport,
  onMonitorNow,
  onWatch,
}) {
  if (!competitor) return null

  const details = [
    ['Industry', competitor.industry || 'Not set'],
    ['Country', competitor.country || 'Not set'],
    ['Added', formatDate(competitor.created_at)],
    ['Monitoring', competitor.is_active !== false ? 'Active' : 'Paused'],
  ]

  const interval = CHECK_INTERVALS.find(({ hours }) => hours === competitor.check_every_hours)
  if (interval) details.push(['Checked', interval.label])
  if (competitor.last_checked_at) details.push(['Last check', formatDateTime(competitor.last_checked_at)])

  const closeThen = (action) => () => {
    onClose()
    action(competitor)
  }

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={competitor.company_name}
      subtitle={
        <a href={competitor.website} target="_blank" rel="noopener noreferrer" className="link break-all">
          {stripProtocol(competitor.website)}
        </a>
      }
      maxWidth="max-w-xl"
    >
      <dl className="grid grid-cols-2 gap-x-8 gap-y-4 rounded-control bg-panel p-5">
        {details.map(([label, value]) => (
          <div key={label}>
            <dt className="text-sm text-muted">{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>

      {competitor.description && (
        <div className="mt-5">
          <h3 className="text-sm">Notes</h3>
          <p className="mt-1 whitespace-pre-line">{competitor.description}</p>
        </div>
      )}

      <div className="mt-7 flex flex-wrap gap-3">
        <Button onClick={closeThen(onGenerateReport)}>Generate report</Button>
        <Button variant="secondary" onClick={closeThen(onMonitorNow)}>
          Check for changes now
        </Button>
        <Button variant="secondary" onClick={closeThen(onWatch)}>
          Choose what to watch
        </Button>
        <Button variant="secondary" onClick={closeThen(onEdit)}>
          Edit
        </Button>
      </div>
    </Modal>
  )
}
