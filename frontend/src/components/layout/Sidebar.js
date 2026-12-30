'use client'

import { usePathname } from 'next/navigation'
import Link from 'next/link'
import { motion, AnimatePresence } from 'framer-motion'
import {
  BadgeCheck,
  Bell,
  ChartColumn,
  ChartLine,
  FileText,
  House,
  MessageCircleQuestion,
  Radar,
  Receipt,
  Scale,
  Settings,
  Store,
  X,
} from 'lucide-react'
import Wordmark from './Wordmark'
import { SUPPORT_EMAIL } from '@/utils/constants'

const NAVIGATION = [
  { name: 'Dashboard', href: '/dashboard', Icon: House },
  { name: 'Competitors', href: '/competitors', Icon: Store },
  { name: 'Monitoring', href: '/monitoring', Icon: Radar },
  { name: 'Compare', href: '/compare', Icon: Scale },
  { name: 'Price history', href: '/prices', Icon: ChartLine },
  { name: 'True cost', href: '/true-cost', Icon: Receipt },
  { name: 'Promise check', href: '/promises', Icon: BadgeCheck },
  { name: 'Ask your data', href: '/ask', Icon: MessageCircleQuestion },
  { name: 'Reports', href: '/reports', Icon: FileText },
  { name: 'Analytics', href: '/analytics', Icon: ChartColumn },
  { name: 'Alerts', href: '/alerts', Icon: Bell },
  { name: 'Settings', href: '/settings', Icon: Settings },
]

export default function Sidebar({ isOpen, onClose }) {
  return (
    <>
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-60 border-r border-line bg-paper lg:block">
        <SidebarContent />
      </aside>

      <AnimatePresence>
        {isOpen && (
          <div className="fixed inset-0 z-50 lg:hidden">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.15 }}
              className="absolute inset-0 bg-black/55"
              onClick={onClose}
            />
            <motion.aside
              initial={{ x: '-100%' }}
              animate={{ x: 0 }}
              exit={{ x: '-100%' }}
              transition={{ type: 'tween', duration: 0.18 }}
              className="absolute inset-y-0 left-0 w-64 bg-paper"
            >
              <SidebarContent onNavigate={onClose} />
              <button
                type="button"
                onClick={onClose}
                aria-label="Close menu"
                className="absolute right-3 top-5 p-2 text-muted hover:text-ink"
              >
                <X className="h-5 w-5" />
              </button>
            </motion.aside>
          </div>
        )}
      </AnimatePresence>
    </>
  )
}

function SidebarContent({ onNavigate }) {
  const pathname = usePathname()

  return (
    <div className="flex h-full flex-col px-6 py-5">
      <div className="pr-8">
        <Wordmark href="/dashboard" />
      </div>

      <nav className="-mx-3 mt-8 min-h-0 flex-1 overflow-y-auto" aria-label="Main">
        <ul className="space-y-0.5">
          {NAVIGATION.map(({ name, href, Icon }) => {
            const isActive = pathname.startsWith(href)
            return (
              <li key={href}>
                <Link
                  href={href}
                  onClick={onNavigate}
                  aria-current={isActive ? 'page' : undefined}
                  className={`group relative flex items-center gap-3 rounded-control px-3 py-2 text-[15px] font-medium transition-colors ${
                    isActive ? 'text-key dark:text-ink' : 'text-muted hover:text-ink'
                  }`}
                >
                  {isActive && (
                    <motion.span
                      layoutId={onNavigate ? 'menu-current' : 'sidebar-current'}
                      transition={{ type: 'spring', stiffness: 380, damping: 32 }}
                      className="absolute inset-0 rounded-control bg-panel"
                    />
                  )}
                  <Icon aria-hidden="true" className="relative h-5 w-5" />
                  <span className="relative">{name}</span>
                </Link>
              </li>
            )
          })}
        </ul>
      </nav>

      {SUPPORT_EMAIL && (
        <a href={`mailto:${SUPPORT_EMAIL}`} className="self-start py-2 text-sm text-muted hover:text-ink">
          Contact support
        </a>
      )}
    </div>
  )
}
