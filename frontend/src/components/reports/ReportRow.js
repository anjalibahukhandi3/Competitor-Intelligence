import Button from '@/components/ui/Button'
import ReportStatus from './ReportStatus'
import { formatDate } from '@/utils/helpers'

export default function ReportRow({ report, onView, onDownload, downloading }) {
  return (
    <li className="row grid gap-x-6 gap-y-3 md:grid-cols-[minmax(0,1fr)_9rem_9.5rem] md:items-center">
      <div>
        <h3 className="text-base">
          <button type="button" onClick={() => onView(report)} className="text-left hover:underline">
            {report.competitor_name}
          </button>
        </h3>
        {report.summary && (
          <p className="mt-1 line-clamp-2 max-w-prose text-sm text-muted">{report.summary}</p>
        )}
      </div>

      <div className="flex gap-4 md:flex-col md:gap-0">
        <ReportStatus status={report.status} />
        <span className="text-sm text-muted">{formatDate(report.created_at)}</span>
      </div>

      <div className="flex gap-2 md:justify-end">
        <Button variant="secondary" size="sm" onClick={() => onView(report)}>
          View
        </Button>
        {report.status === 'completed' && report.downloadable !== false && (
          <Button
            variant="secondary"
            size="sm"
            aria-label={`Download PDF for ${report.competitor_name}`}
            loading={downloading}
            onClick={() => onDownload(report.id, report.competitor_name)}
          >
            PDF
          </Button>
        )}
      </div>
    </li>
  )
}
