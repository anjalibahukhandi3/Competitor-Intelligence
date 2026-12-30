'use client'

import { useState } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { Bell, Menu as MenuIcon } from 'lucide-react'
import Menu from '@/components/ui/Menu'
import ThemeToggle from '@/components/ui/ThemeToggle'
import { useAuth } from '@/contexts/AuthContext'

const ICON_BUTTON = 'press rounded-control p-2.5 hover:bg-ink/10'

export default function Navbar({ onMenuClick }) {
  const router = useRouter()
  const { user, logout } = useAuth()
  const [searchQuery, setSearchQuery] = useState('')

  const handleSearch = (e) => {
    e.preventDefault()
    const query = searchQuery.trim()
    if (query) router.push(`/competitors?q=${encodeURIComponent(query)}`)
  }

  const displayName = user?.email ? user.email.split('@')[0] : 'Account'

  return (
    <header className="sticky top-0 z-30 bg-ground/90 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-[1200px] items-center gap-2 px-4 sm:px-8">
        <button
          type="button"
          onClick={onMenuClick}
          aria-label="Open menu"
          className={`${ICON_BUTTON} lg:hidden`}
        >
          <MenuIcon className="h-5 w-5" />
        </button>

        <form onSubmit={handleSearch} role="search" className="min-w-0 max-w-sm flex-1">
          <input
            type="search"
            aria-label="Find a competitor"
            placeholder="Find a competitor"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="field"
          />
        </form>

        <div className="ml-auto flex items-center gap-2">
          <ThemeToggle />
          <Link href="/alerts" aria-label="Alerts" title="Alerts" className={`${ICON_BUTTON} hidden sm:block`}>
            <Bell className="h-5 w-5" />
          </Link>

          <Menu
            label={`Account menu for ${displayName}`}
            trigger={<span className="block max-w-[6rem] truncate sm:max-w-[12rem]">{displayName}</span>}
            triggerClassName="press rounded-control px-3 py-2 hover:bg-ink/10 font-semibold"
          >
            {(close) => (
              <>
                {user?.email && (
                  <p className="truncate px-3 pb-2 pt-1.5 text-sm text-muted">
                    {user.email}
                  </p>
                )}
                <button
                  type="button"
                  className="menu-item"
                  onClick={() => {
                    close()
                    router.push('/settings')
                  }}
                >
                  Settings
                </button>
                <button type="button" className="menu-item" onClick={logout}>
                  Sign out
                </button>
              </>
            )}
          </Menu>
        </div>
      </div>
    </header>
  )
}
