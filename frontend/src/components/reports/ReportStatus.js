const LABELS = {
  completed: 'Ready',
  processing: 'Being written',
  pending: 'Queued',
  failed: 'Failed',
}

export default function ReportStatus({ status }) {
  const key = LABELS[status?.toLowerCase()] ? status.toLowerCase() : 'pending'
  const tone = {
    completed: 'text-ink',
    failed: 'font-semibold text-danger',
  }

  return <span className={`text-sm ${tone[key] || 'text-muted'}`}>{LABELS[key]}</span>
}
