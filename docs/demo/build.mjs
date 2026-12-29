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
edit('src/app/page.js', s => s.replaceAll('/auth/register', '/dashboard')
  .replaceAll('/auth/login', '/dashboard').replace('Log in', 'Open demo')
  .replace('Sign in', 'Open demo').replace('Get started', 'Try demo')
  .replace('Create your workspace', 'Explore sample data'))
edit('src/components/layout/DashboardLayout.js', s => s.replace('<main className="p-6">',
  '<main className="p-6"><p className="mb-4 text-sm font-medium text-teal-700 dark:text-teal-300">Demo · Sample data only. Scans and reports are simulated. Reload to reset.</p>'))
writeFileSync('src/services/examples.json', JSON.stringify(examples))
const root = fileURLToPath(new URL('../../', import.meta.url))
execFileSync('uv', ['run','--frozen','--no-sync','python','-m','docs.demo.render', stage],
  {cwd:root,stdio:'inherit'})
execFileSync(process.execPath, ['../node_modules/next/dist/bin/next', 'build'], {stdio:'inherit'})
writeFileSync('out/.nojekyll', '')
console.log(stage + '/out')
