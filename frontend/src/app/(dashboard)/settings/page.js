'use client'

import PageHeader from '@/components/ui/PageHeader'
import Section from '@/components/ui/Section'
import ThemeSwitch from '@/components/ui/ThemeSwitch'
import { useAuth } from '@/contexts/AuthContext'
import { useTheme } from '@/contexts/ThemeContext'

const UNAVAILABLE = ['Profile', 'Notification preferences', 'Password and security']

export default function SettingsPage() {
  const { user } = useAuth()
  const { isDark } = useTheme()

  return (
    <div className="max-w-2xl">
      <PageHeader title="Settings" description={user?.email && `Signed in as ${user.email}`} />

      <Section title="Appearance">
        <div className="flex flex-wrap items-center justify-between gap-4 py-4">
          <p>{isDark ? 'Dark' : 'Light'} theme</p>
          <ThemeSwitch />
        </div>
      </Section>

      <Section title="Account" className="mt-10">
        <ul>
          {UNAVAILABLE.map((name) => (
            <li key={name} className="flex justify-between gap-4 border-b border-line py-4">
              <span>{name}</span>
              <span className="text-muted">Not available yet</span>
            </li>
          ))}
        </ul>
      </Section>
    </div>
  )
}
