export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL || 'http://127.0.0.1:8000'

export const APP_NAME =
  process.env.NEXT_PUBLIC_APP_NAME || 'Competitor Intelligence'

export const EMAIL_PATTERN = /^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$/i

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
