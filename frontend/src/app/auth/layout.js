'use client'

import ProtectedRoute from '@/components/auth/ProtectedRoute'
import PageStack from '@/components/landing/PageStack'
import Wordmark from '@/components/layout/Wordmark'
import LinePattern from '@/components/pattern/LinePattern'
import ThemeToggle from '@/components/ui/ThemeToggle'

export default function AuthLayout({ children }) {
  return (
    <ProtectedRoute requireAuth={false}>
      <div className="grid min-h-screen lg:grid-cols-2">
        <div className="px-5 py-6 sm:px-10">
          <div className="flex items-center justify-between gap-4">
            <Wordmark />
            <ThemeToggle />
          </div>
          <main className="mx-auto max-w-sm pb-16 pt-14 sm:pt-20">{children}</main>
        </div>
        <aside className="sticky top-0 hidden h-screen bg-panel lg:block">
          <LinePattern />
          <PageStack className="relative h-full pt-10" />
        </aside>
      </div>
    </ProtectedRoute>
  )
}
