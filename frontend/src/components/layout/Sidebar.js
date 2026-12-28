'use client'

import { usePathname } from 'next/navigation'
import Link from 'next/link'
import { motion, AnimatePresence } from 'framer-motion'
import { X } from 'lucide-react'
import toast from 'react-hot-toast'
import Wordmark from './Wordmark'

const NAVIGATION = [
  { name: 'Dashboard', href: '/dashboard' },
  { name: 'Competitors', href: '/competitors' },
  { name: 'Monitoring', href: '/monitoring' },
  { name: 'Reports', href: '/reports' },
  { name: 'Analytics', href: '/analytics' },
  { name: 'Settings', href: '/settings' },
]

export default function Sidebar({ isOpen, onClose }) {
  return (
    <>
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-56 border-r border-line bg-paper lg:block">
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

      <nav className="mt-9 flex-1" aria-label="Main">
        <ul>
          {NAVIGATION.map(({ name, href }) => {
            const isActive = pathname.startsWith(href)
            return (
              <li key={href}>
                <Link
                  href={href}
                  onClick={onNavigate}
                  aria-current={isActive ? 'page' : undefined}
                  className={`block py-2 ${isActive ? 'font-semibold' : 'text-muted hover:text-ink'}`}
                >
                  <span className={isActive ? 'marked' : ''}>{name}</span>
                </Link>
              </li>
            )
          })}
        </ul>
      </nav>

      <button
        type="button"
        onClick={() => toast('The support contact form is not available yet.')}
        className="self-start py-2 text-sm text-muted hover:text-ink"
      >
        Contact support
      </button>
    </div>
  )
}
