'use client'

import ProtectedRoute from '@/components/auth/ProtectedRoute'
import Wordmark from '@/components/layout/Wordmark'
import SampleTowers from '@/components/towers/SampleTowers'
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
          <main className="page mx-auto max-w-sm pb-16 pt-14 sm:pt-20">{children}</main>
        </div>
        <aside className="sticky top-4 m-4 ml-0 stage hidden h-[calc(100vh-2rem)] overflow-hidden lg:block">
          <SampleTowers count={3} className="h-full pt-10" />
        </aside>
      </div>
    </ProtectedRoute>
  )
}
