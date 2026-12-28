'use client'

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import { Bell, Menu as MenuIcon } from 'lucide-react'
import toast from 'react-hot-toast'
import Menu from '@/components/ui/Menu'
import ThemeToggle from '@/components/ui/ThemeToggle'
import { useAuth } from '@/contexts/AuthContext'

const ICON_BUTTON = 'rounded-[3px] p-2.5 text-muted hover:bg-panel hover:text-ink'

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
    <header className="sticky top-0 z-30 border-b border-line bg-paper">
      <div className="mx-auto flex h-16 max-w-[1200px] items-center gap-2 px-4 sm:px-8">
        <button
          type="button"
          onClick={onMenuClick}
          aria-label="Open menu"
          className={`${ICON_BUTTON} -ml-2.5 lg:hidden`}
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

        <div className="ml-auto flex items-center">
          <ThemeToggle />
          <button
            type="button"
            onClick={() => toast('No new notifications')}
            aria-label="Notifications"
            className={`${ICON_BUTTON} ml-1 hidden sm:block`}
          >
            <Bell className="h-5 w-5" />
          </button>

          <Menu
            label={`Account menu for ${displayName}`}
            trigger={<span className="block max-w-[6rem] truncate sm:max-w-[12rem]">{displayName}</span>}
            triggerClassName="ml-1 rounded-[3px] px-2.5 py-2 text-sm font-medium hover:bg-panel"
          >
            {(close) => (
              <>
                {user?.email && (
                  <p className="truncate border-b border-line px-4 pb-2.5 pt-1 text-sm text-muted">
                    {user.email}
                  </p>
                )}
                <button
                  type="button"
                  className="menu-item mt-1"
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
