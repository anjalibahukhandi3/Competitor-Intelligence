export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL || 'http://127.0.0.1:8000'

export const APP_NAME =
  process.env.NEXT_PUBLIC_APP_NAME || 'Competitor Intelligence'

/** Where people can ask for help. Without it, no support link is shown. */
export const SUPPORT_EMAIL = process.env.NEXT_PUBLIC_SUPPORT_EMAIL || ''

export const EMAIL_PATTERN = /^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$/i

// The backend's limits, for react-hook-form
export const NAME_LIMIT = { value: 100, message: 'Use at most 100 characters' }
export const COMPANY_LIMIT = { value: 200, message: 'Use at most 200 characters' }

export const PASSWORD_HINT = 'At least 8 characters, with upper and lower case letters and a number.'

/** For react-hook-form, next to a required message. */
export const PASSWORD_RULES = {
  minLength: { value: 8, message: 'Password must be at least 8 characters' },
  pattern: {
    value: /^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)/,
    message: 'Include an upper case letter, a lower case letter and a number',
  },
}

// Values the backend accepts; keep in sync with src/domains/snapshots/schemas.py
export const CHANGE_CATEGORIES = [
  'Pricing',
  'Features',
  'Homepage',
  'Hiring',
  'Marketing',
  'Product',
  'Documentation',
]

// Page types a user can choose; keep in sync with src/domains/competitors/watching.py
export const PAGE_KINDS = [
  { id: 'homepage', label: 'Homepage' },
  { id: 'pricing', label: 'Pricing' },
  { id: 'features', label: 'Features' },
  { id: 'product', label: 'Product' },
  { id: 'careers', label: 'Jobs' },
  { id: 'blog', label: 'Blog or news' },
  { id: 'docs', label: 'Help or docs' },
  { id: 'fees', label: 'Fees and charges' },
  { id: 'terms', label: 'Terms' },
]

export const MAX_WATCHED_PAGES = 8

export const CHECK_INTERVALS = [
  { hours: 6, label: 'Every 6 hours' },
  { hours: 12, label: 'Twice a day' },
  { hours: 24, label: 'Once a day' },
  { hours: 72, label: 'Every 3 days' },
  { hours: 168, label: 'Once a week' },
]

export const IMPACT_LEVELS = ['High', 'Medium', 'Low']

// localStorage / cookie keys. The backend has no refresh token.
export const STORAGE_KEYS = {
  ACCESS_TOKEN: 'access_token',
  THEME: 'theme',
}

export const THEMES = {
  LIGHT: 'light',
  DARK: 'dark',
  SYSTEM: 'system',
}
