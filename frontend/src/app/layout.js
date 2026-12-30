import './globals.css'
import localFont from 'next/font/local'
import { Toaster } from 'react-hot-toast'
import { AuthProvider } from '@/contexts/AuthContext'
import { ThemeProvider } from '@/contexts/ThemeContext'
import { APP_NAME, STORAGE_KEYS } from '@/utils/constants'

// Bundled with the app so builds need no network access to a font service.
const archivo = localFont({
  src: './fonts/archivo-latin.woff2',
  weight: '100 900',
  declarations: [{ prop: 'font-stretch', value: '62% 125%' }],
  variable: '--font-archivo',
  display: 'swap',
})
const figtree = localFont({
  src: './fonts/figtree-latin.woff2',
  weight: '300 900',
  variable: '--font-figtree',
  display: 'swap',
})

// Runs before the first paint, so a saved or system dark theme doesn't flash white.
const APPLY_THEME = `try {
  var saved = localStorage.getItem('${STORAGE_KEYS.THEME}')
  var dark = saved === 'dark' || (saved !== 'light' && matchMedia('(prefers-color-scheme: dark)').matches)
  document.documentElement.classList.add(dark ? 'dark' : 'light')
} catch (e) {}`

export const metadata = {
  title: APP_NAME,
  description: 'Tracks changes on competitor websites and turns them into reports.',
}

export default function RootLayout({ children }) {
  return (
    <html lang="en" data-scroll-behavior="smooth" className={`${archivo.variable} ${figtree.variable}`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: APPLY_THEME }} />
      </head>
      <body suppressHydrationWarning>
        <ThemeProvider>
          <AuthProvider>
            {children}
            <Toaster
              position="bottom-right"
              toastOptions={{
                duration: 4000,
                style: {
                  background: 'rgb(var(--ink))',
                  color: 'rgb(var(--paper))',
                  borderRadius: '9px',
                  fontWeight: 600,
                },
              }}
            />
          </AuthProvider>
        </ThemeProvider>
      </body>
    </html>
  )
}
