import { examples } from './fixtures.mjs'
import { cpSync, readFileSync, writeFileSync, mkdtempSync } from 'node:fs'
import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const frontend = fileURLToPath(new URL('../../frontend/', import.meta.url))
const stage = mkdtempSync(frontend + '.preview-')
process.chdir(stage)
for (const file of ['package.json', 'jsconfig.json', 'postcss.config.js', 'tailwind.config.js']) {
  cpSync('../' + file, file)
}
cpSync('../src', 'src', {
  recursive: true,
  filter: path => !/[\\/](middleware\.js|app[\\/]auth)$/.test(path)
})
const edit = (file, transform) => writeFileSync(file, transform(readFileSync(file, 'utf8')))
writeFileSync('next.config.js', `module.exports = {
  output: 'export', basePath: '/Competitor-Intelligence', trailingSlash: true,
  outputFileTracingRoot: __dirname, experimental: { cpus: 2 }
}`)
cpSync(new URL('./sample.js', import.meta.url), 'src/services/api.js')
cpSync(new URL('./features.mjs', import.meta.url), 'src/services/features.mjs')
writeFileSync('src/contexts/AuthContext.js', `
'use client'
import { useRouter, usePathname } from 'next/navigation'
export function AuthProvider({children}) { return children }
export function useAuth() {
  const router = useRouter()
  const path = usePathname()
  return { loading: false, isAuthenticated: path !== '/',
    user: {email: 'demo@example.com'}, logout: () => router.push('/') }
}`)
// Fails the build when the text to replace is gone, so the demo can't quietly lose an edit.
const swap = (file, pairs) => edit(file, source => pairs.reduce((s, [from, to]) => {
  if (!s.includes(from)) throw new Error(`${file} no longer contains: ${from}`)
  return s.replaceAll(from, to)
}, source))
swap('src/app/page.js', [
  ['/auth/register', '/dashboard'],
  ['/auth/login', '/dashboard'],
  ['Sign in', 'Open demo'],
  ['Create an account', 'Open the demo'],
])
swap('src/components/settings/DeleteAccount.js', [
  ["window.location.assign('/')", "window.location.assign('/Competitor-Intelligence/')"],
])
swap('src/components/layout/DashboardLayout.js', [['{children}</main>',
  `<p className="mb-6 text-sm text-muted">Demo with sample data. Checks and reports are simulated. Reload to reset.</p>
        {children}</main>`]])
// The example reports come with real PDFs, made by the same code that writes them in the app.
writeFileSync('src/services/examples.json', JSON.stringify(examples))
const root = fileURLToPath(new URL('../../', import.meta.url))
execFileSync('uv', ['run', '--frozen', '--no-sync', 'python', '-m', 'docs.demo.render', stage],
  {cwd: root, stdio: 'inherit'})
execFileSync(process.execPath, ['../node_modules/next/dist/bin/next', 'build'], {stdio:'inherit'})
writeFileSync('out/.nojekyll', '')
console.log(stage + '/out')
