'use client'

import Link from 'next/link'
import DeleteAccount from '@/components/settings/DeleteAccount'
import PasswordForm from '@/components/settings/PasswordForm'
import ProfileForm from '@/components/settings/ProfileForm'
import PageHeader from '@/components/ui/PageHeader'
import Section from '@/components/ui/Section'
import ThemeSwitch from '@/components/ui/ThemeSwitch'
import { useAuth } from '@/contexts/AuthContext'
import { useTheme } from '@/contexts/ThemeContext'

export default function SettingsPage() {
  const { user } = useAuth()
  const { isDark } = useTheme()

  return (
    <div className="max-w-2xl">
      <PageHeader title="Settings" description={user?.email && `Signed in as ${user.email}`} />

      <ProfileForm />
      <PasswordForm />

      <Section title="Appearance" className="mt-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <p>{isDark ? 'Dark' : 'Light'} theme</p>
          <ThemeSwitch />
        </div>
      </Section>

      <Section title="Notifications" className="mt-5">
        <ul>
          <li className="row flex justify-between gap-4">
            <span>Alerts</span>
            <Link href="/alerts" className="link">
              Choose what to be told
            </Link>
          </li>
        </ul>
      </Section>

      <DeleteAccount />
    </div>
  )
}
