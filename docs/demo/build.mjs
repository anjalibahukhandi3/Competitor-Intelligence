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
// Fail when a screen no longer has the text to replace, instead of publishing a half-edited demo.
const swap = (file, pairs) => edit(file, s => pairs.reduce((text, [from, to]) => {
  if (!text.includes(from)) throw new Error(`${file} no longer contains: ${from}`)
  return text.replaceAll(from, to)
}, s))
swap('src/app/page.js', [
  ['/auth/register', '/dashboard'],
  ['/auth/login', '/dashboard'],
  ['Create an account', 'Open the demo'],
  ['>Sign in<', '>Open the demo<']
])
swap('src/components/layout/DashboardLayout.js', [['>{children}</main>',
  '><p className="mb-6 text-sm text-muted">Demo with sample data. Checks and reports are simulated. Reload to reset.</p>{children}</main>']])
for (const file of ['ReportRow.js', 'ReportViewModal.js']) {
  swap('src/components/reports/' + file, [["report.status === 'completed' && (", 'false && (']])
}
execFileSync(process.execPath, ['../node_modules/next/dist/bin/next', 'build'], {stdio:'inherit'})
writeFileSync('out/.nojekyll', '')
console.log(stage + '/out')
