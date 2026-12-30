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

export const parseJWT = (token) => {
  try {
    const base64Url = token.split('.')[1]
    const base64 = base64Url.replace(/-/g, '+').replace(/_/g, '/')
    const jsonPayload = decodeURIComponent(
      atob(base64)
        .split('')
        .map((c) => '%' + ('00' + c.charCodeAt(0).toString(16)).slice(-2))
        .join('')
    )
    return JSON.parse(jsonPayload)
  } catch (error) {
    return null
  }
}

export const isTokenExpired = (token) => {
  if (!token) return true
  const decoded = parseJWT(token)
  if (!decoded || !decoded.exp) return true
  return Date.now() >= decoded.exp * 1000
}
