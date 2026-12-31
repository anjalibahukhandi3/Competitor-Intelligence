export const formatDate = (date) => {
  if (!date) return ''
  return new Date(date).toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric'
  })
}

export const formatDateTime = (date) => {
  if (!date) return ''
  return new Date(date).toLocaleString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  })
}

export const formatTime = (date) => {
  if (!date) return ''
  return new Date(date).toLocaleTimeString('en-US', {
    hour: 'numeric',
    minute: '2-digit',
  })
}

/** "Today", "Yesterday", or a date. */
export const formatDay = (date) => {
  const day = new Date(date)
  const yesterday = new Date()
  yesterday.setDate(yesterday.getDate() - 1)

  if (day.toDateString() === new Date().toDateString()) return 'Today'
  if (day.toDateString() === yesterday.toDateString()) return 'Yesterday'
  return formatDate(date)
}

export const pluralize = (count, singular, plural = `${singular}s`) =>
  `${count} ${count === 1 ? singular : plural}`

export const stripProtocol = (url) =>
  (url || '').replace(/^https?:\/\//, '').replace(/\/$/, '')

/** Splits AI-written text into lines, without the bullets it arrives with. */
export const toLines = (text) =>
  (text || '')
    .split('\n')
    .map((line) => line.replace(/^\s*[•*-]\s+/, '').trim())
    .filter(Boolean)

/** Readable message from an API error. FastAPI sends `detail` as text or a list. */
export const getErrorMessage = (error, fallback = 'Something went wrong') => {
  const detail = error.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail[0]?.msg) return detail[0].msg
  // Rejected input: the reason a validator gave, without its prefix
  const invalid = error.response?.data?.details?.[0]?.msg
  if (invalid) return invalid.replace(/^Value error, /, '')
  return error.message || fallback
}
