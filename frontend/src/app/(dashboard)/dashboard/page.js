'use client'

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { FileText, Plus } from 'lucide-react'
import { competitorsApi, monitoringApi } from '@/services/api'
import RecentReports from '@/components/dashboard/RecentReports'
import LatestCompetitors from '@/components/dashboard/LatestCompetitors'
import RecentActivity from '@/components/dashboard/RecentActivity'
import Button from '@/components/ui/Button'
import CompetitorModal from '@/components/competitors/CompetitorModal'
import ReportTriggerModal from '@/components/reports/ReportTriggerModal'

export default function DashboardPage() {
  const router = useRouter()
  const [dialog, setDialog] = useState(null)
  const [stats, setStats] = useState(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let ignore = false
    async function load() {
      const [companies, events] = await Promise.all([
        competitorsApi.getAll(1, 100), monitoringApi.getChanges(100),
      ])
      if (ignore) return
      const changes = events.data.items
      setStats([
        ['Competitors', companies.data.total],
        [companies.data.total > 100 ? 'Active in first 100' : 'Active monitoring', companies.data.items.filter(c => c.is_active).length],
        ['Pricing changes', changes.filter(c => c.category === 'Pricing').length],
        ['High impact', changes.filter(c => c.impact_score === 'High').length],
      ])
    }
    load().catch(() => { if (!ignore) setFailed(true) })
    return () => { ignore = true }
  }, [])

  return (
    <div className="space-y-6 pb-10">
      <header className="flex flex-wrap gap-4 items-center justify-between">
        <div>
          <h1 className="font-semibold tracking-tight text-3xl">Market overview</h1>
          <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">Change counts cover the latest 100 events.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" icon={Plus} onClick={() => setDialog('company')}>Add competitor</Button>
          <Button icon={FileText} onClick={() => setDialog('report')}>Generate report</Button>
        </div>
      </header>
      {failed ? <p role="alert">Unable to load the overview. Refresh to retry.</p> :
        <dl className="card grid grid-cols-2 md:grid-cols-4">
          {stats?.map(([label,value]) => <div key={label} className="p-5 md:border-r last:border-0 dark:border-slate-700">
            <dt className="text-sm text-gray-500 dark:text-gray-400">{label}</dt>
            <dd className="mt-2 text-3xl font-semibold tabular-nums">{value}</dd>
          </div>)}
        </dl>}
      <div className="grid gap-6 xl:grid-cols-5 items-start">
        <div className="xl:col-span-3 space-y-6 min-w-0"><RecentActivity/><RecentReports/></div>
        <div className="xl:col-span-2 min-w-0"><LatestCompetitors/></div>
      </div>
      <CompetitorModal isOpen={dialog === 'company'} onClose={() => setDialog(null)}
        onSuccess={() => router.push('/competitors')} />
      <ReportTriggerModal isOpen={dialog === 'report'} onClose={() => setDialog(null)}
        onSuccess={() => router.push('/reports')} />
    </div>
  )
}
