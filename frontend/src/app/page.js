'use client'

import { useEffect } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { ArrowRight, ChartNoAxesColumn, FileText, ScanLine, BookOpen } from 'lucide-react'
import { useAuth } from '@/contexts/AuthContext'

const examples = [
  ['Orbitdesk', 'Pricing', 'Annual plan reduced by 20%', 'High'],
  ['Finchflow', 'Product', 'Ticket routing added to paid plans', 'Medium'],
  ['Northpaper', 'Homepage', 'New focus on enterprise buyers', 'Low'],
]
const sections = [
  [ScanLine, 'Monitor competitors', 'Track homepages and pricing pages. Run a check on demand or review the daily scan.'],
  [BookOpen, 'Review the evidence', 'Filter updates by impact and category. Compare a change with the original page snapshot.'],
  [FileText, 'Prepare a briefing', 'Review pricing, hiring, product features and market position in a single report.'],
]

export default function HomePage() {
  const router = useRouter()
  const { isAuthenticated, loading } = useAuth()
  useEffect(() => {
    if (isAuthenticated) router.replace('/dashboard')
  }, [isAuthenticated, router])
  if (loading || isAuthenticated) return null
  return (
    <main className="min-h-screen bg-[#f6f8fa] text-[#122e47]">
      <header className="bg-white border-b">
        <nav className="max-w-7xl mx-auto px-5 md:px-12 flex items-center justify-between gap-4 py-5">
          <div className="flex items-center gap-3 font-semibold tracking-tight leading-tight">
            <span className="brand-mark"><ChartNoAxesColumn size={21}/></span>Competitor Intelligence
          </div>
          <Link href="/auth/login" className="text-sm whitespace-nowrap font-semibold hover:underline">Log in</Link>
        </nav>
      </header>
      <div className="max-w-7xl mx-auto px-5 md:px-12">
        <section className="grid lg:grid-cols-2 gap-12 lg:gap-16 items-center py-16 lg:py-28">
          <div>
            <p className="text-xs tracking-[.17em] uppercase font-semibold text-[#11665f]">Market research</p>
            <h1 className="mt-6 text-[2.85rem] sm:text-6xl leading-[1.08] tracking-[-.04em] font-serif">Track what changes in your market.</h1>
            <p className="mt-6 text-lg leading-8 text-slate-600 max-w-md">See when competitors change their prices, launch features or shift their positioning. Review the evidence before your next decision.</p>
            <Link href="/auth/register" className="mt-8 inline-flex gap-4 items-center btn-primary py-3 px-5">Create your workspace <ArrowRight size={17}/></Link>
          </div>
          <article className="bg-white border border-slate-200 rounded-lg overflow-hidden shadow-sm">
            <div className="flex items-center justify-between bg-[#142f48] px-6 py-5 text-white"><h2 className="font-semibold">Market updates</h2><span className="text-xs text-slate-200">Sample data</span></div>
            <div className="px-6">
              {examples.map(([name, category, update, impact]) => (
                <div key={name} className="py-5 border-b last:border-0">
                  <div className="flex justify-between gap-2 items-center">
                    <strong className="font-semibold">{name}</strong>
                    <span className="text-xs font-semibold text-[#176c62]">{impact} impact</span>
                  </div>
                  <p className="mt-2 text-sm text-slate-600">{category} · {update}</p>
                </div>
              ))}
            </div>
          </article>
        </section>
        <section className="grid sm:grid-cols-3 gap-9 lg:gap-16 border-t border-slate-300 py-12">
          {sections.map(([Icon,title,body]) => <div key={title}>
            <Icon size={24} className="text-[#166b63] mb-4" />
            <h2 className="font-semibold text-lg">{title}</h2>
            <p className="text-sm mt-2 leading-6 text-slate-600">{body}</p>
          </div>)}
        </section>
      </div>
    </main>
  )
}
