import axios from 'axios'
import Cookies from 'js-cookie'
import toast from 'react-hot-toast'
import { API_BASE_URL, STORAGE_KEYS } from '@/utils/constants'
import { getErrorMessage } from '@/utils/helpers'

// ─────────────────────────────────────────────
// Axios Instance
// ─────────────────────────────────────────────

const api = axios.create({
  baseURL: API_BASE_URL,
  // Sends the sign-in cookie, which only the browser can read
  withCredentials: true,
  headers: {
    'Content-Type': 'application/json',
  },
})

// ─────────────────────────────────────────────
// Signed in or not. The API decides; this only spares a visitor who is not
// signed in a request that must fail, and tells the middleware where to send them.
// ─────────────────────────────────────────────

export const isSignedIn = () => Boolean(Cookies.get(STORAGE_KEYS.SIGNED_IN))

const markSignedIn = ({ expires_in }) =>
  Cookies.set(STORAGE_KEYS.SIGNED_IN, '1', {
    expires: new Date(Date.now() + expires_in * 1000),
    sameSite: 'lax',
  })

export const markSignedOut = () => Cookies.remove(STORAGE_KEYS.SIGNED_IN)

/** Older versions kept the sign-in where any script on the page could read it. */
export const removeOldToken = () => {
  localStorage.removeItem(STORAGE_KEYS.OLD_TOKEN)
  Cookies.remove(STORAGE_KEYS.OLD_TOKEN)
}

// ─────────────────────────────────────────────
// Response Interceptor — handle 401 globally
// ─────────────────────────────────────────────

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      markSignedOut()
      if (typeof window !== 'undefined') {
        window.location.href = '/auth/login'
      }
      return Promise.reject(error)
    }

    // Show a toast for all other errors, unless the caller reports its own
    if (typeof window !== 'undefined' && !error.config?.skipErrorToast) {
      toast.error(getErrorMessage(error))
    }

    return Promise.reject(error)
  }
)

// ─────────────────────────────────────────────
// Authentication API
// ─────────────────────────────────────────────

export const authApi = {
  /** The API sets the sign-in cookie. The token in its answer is for scripts and is not kept. */
  login: async (credentials) => {
    const response = await api.post('/auth/login', credentials, {
      skipErrorToast: true,
    })
    markSignedIn(response.data)
  },

  /**
   * POST /auth/register
   * Backend returns: { id, email, ..., confirm_email }. With confirm_email, a link was
   * emailed that has to be opened before the first sign-in.
   * userData: { email, password, first_name, last_name, company }
   */
  register: async (userData) => {
    const response = await api.post('/auth/register', userData, {
      skipErrorToast: true,
    })
    return response.data
  },

  /** The signed-in person: { id, email, first_name, last_name, company } */
  getProfile: () => api.get('/auth/me'),
  updateProfile: (data) => api.patch('/auth/me', data),

  // These forms show their own errors.
  /** Signs out every other device. This one goes on with a new cookie. */
  changePassword: async (current_password, new_password) => {
    const response = await api.post(
      '/auth/change-password',
      { current_password, new_password },
      { skipErrorToast: true }
    )
    markSignedIn(response.data)
  },
  /** Deletes the account and everything in it. */
  deleteAccount: async (password) => {
    await api.post('/auth/delete-account', { password }, { skipErrorToast: true })
    markSignedOut()
  },
  requestPasswordReset: (email) =>
    api.post('/auth/forgot-password', { email }, { skipErrorToast: true }),
  resetPassword: (token, new_password) =>
    api.post('/auth/reset-password', { token, new_password }, { skipErrorToast: true }),

  /** Needs the password too, so that nobody confirms an account that someone else made. Signs in. */
  verifyEmail: async (token, password) => {
    const response = await api.post('/auth/verify-email', { token, password }, { skipErrorToast: true })
    markSignedIn(response.data)
  },
  resendVerification: (email) =>
    api.post('/auth/resend-verification', { email }, { skipErrorToast: true }),

  /** Ends the sign-in on the server too. */
  logout: async () => {
    await api.post('/auth/logout', null, { skipErrorToast: true })
    markSignedOut()
  },
}

// ─────────────────────────────────────────────
// Competitors API
// Trailing slash required — backend routes: POST /competitors/, GET /competitors/
// ─────────────────────────────────────────────

export const competitorsApi = {
  getAll: (page = 1, size = 20) =>
    api.get('/competitors/', { params: { page, size } }),
  getById: (id) => api.get(`/competitors/${id}`),
  create: (data) => api.post('/competitors/', data),
  update: (id, data) => api.patch(`/competitors/${id}`, data), // backend uses PATCH
  delete: (id) => api.delete(`/competitors/${id}`),
}

// ─────────────────────────────────────────────
// Reports API
// Backend routes:
//   GET  /reports/
//   POST /reports/trigger/{competitor_id}
//   GET  /reports/{report_id}
//   GET  /reports/{report_id}/download
// ─────────────────────────────────────────────

export const reportsApi = {
  triggerReport: (competitorId) =>
    api.post(`/reports/trigger/${competitorId}`),
  getById: (reportId) => api.get(`/reports/${reportId}`),
  // Newest first, for one competitor or, without an id, for all of them.
  list: (competitorId, page = 1, size = 20) =>
    api.get('/reports/', { params: { competitor_id: competitorId, page, size } }),
  download: (reportId) =>
    api.get(`/reports/${reportId}/download`, {
      responseType: 'blob',
      skipErrorToast: true,
    }),
}

// ─────────────────────────────────────────────
// Monitoring API
// Backend routes (monitoring.py):
//   POST /monitoring/{competitor_id}/trigger
// Backend routes (snapshots/routes.py):
//   POST /monitor/run
//   GET  /competitors/{id}/timeline
//   GET  /snapshots/{id}
//   GET  /changes
// ─────────────────────────────────────────────

export const monitoringApi = {
  /** Trigger a manual run. An empty list means every active competitor; null is rejected. */
  runMonitoring: (competitorIds = []) =>
    api.post('/monitor/run', { competitor_ids: competitorIds }),

  /** Get the intelligence timeline for a competitor */
  getTimeline: (competitorId, limit = 50) =>
    api.get(`/competitors/${competitorId}/timeline`, { params: { limit } }),

  /** List recent change events for the caller's competitors */
  getChanges: (limit = 50, category = null, impact = null) =>
    api.get('/changes', { params: { limit, category, impact } }),

  /** Get a specific snapshot */
  getSnapshot: (snapshotId) => api.get(`/snapshots/${snapshotId}`),

  /** Pages of a check next to the check before, with the areas that changed */
  compareSnapshot: (snapshotId) => api.get(`/snapshots/${snapshotId}/comparison`),

  /** Picture of one page, from a `before` or `after` reference in a comparison */
  getPicture: ({ snapshot_id, page }) =>
    api.get(`/snapshots/${snapshot_id}/pages/${page}/picture`, {
      responseType: 'blob',
      skipErrorToast: true,
    }),

  /** Trigger manual monitoring for a single competitor */
  triggerForCompetitor: (competitorId) =>
    api.post(`/monitoring/${competitorId}/trigger`),
}

// ─────────────────────────────────────────────
// Comparison, prices, questions and alerts
// ─────────────────────────────────────────────

export const comparisonApi = {
  get: () => api.get('/comparison'),
}

export const pricesApi = {
  getHistory: () => api.get('/prices'),
}

/** What customers of each competitor pay, taken from their fee pages and terms. */
export const feesApi = {
  getAll: () => api.get('/fees'),
  read: (competitorId) => api.post(`/fees/${competitorId}/read`),
}

/** What each competitor claims, next to what its app reviews say. */
export const promisesApi = {
  getAll: () => api.get('/promises'),
  /** appStoreUrl can be left out once one is saved. */
  check: (competitorId, appStoreUrl) =>
    api.post(`/promises/${competitorId}/check`, appStoreUrl ? { app_store_url: appStoreUrl } : {}, {
      skipErrorToast: true,
    }),
}

export const askApi = {
  /** earlier: [{ question, answer }] of the same conversation, at most five */
  ask: (question, earlier = []) =>
    api.post(
      '/ask',
      { question, earlier, utc_offset_minutes: -new Date().getTimezoneOffset() },
      { skipErrorToast: true }
    ),
}

export const alertsApi = {
  get: () => api.get('/alerts'),
  update: (changes) => api.patch('/alerts', changes, { skipErrorToast: true }),
  sendTest: (channel) => api.post('/alerts/test', { channel }, { skipErrorToast: true }),
}

export default api
