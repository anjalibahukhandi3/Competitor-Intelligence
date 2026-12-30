'use client'

import { useState, useEffect } from 'react'
import Link from 'next/link'
import ActivityBlocks from '@/components/analytics/ActivityBlocks'
import Figures from '@/components/ui/Figures'
import PageHeader from '@/components/ui/PageHeader'
import Section from '@/components/ui/Section'
import SkeletonLoader from '@/components/ui/SkeletonLoader'
import { competitorsApi, monitoringApi } from '@/services/api'
import { IMPACT_LEVELS } from '@/utils/constants'
import { companyColour } from '@/utils/companyColours'

/** Returns [name, count] pairs, largest first. */
function countBy(items, getName) {
  const counts = {}
  for (const item of items) {
    const name = getName(item)
    counts[name] = (counts[name] || 0) + 1
  }
  return Object.entries(counts).sort((a, b) => b[1] - a[1])
}

export default function AnalyticsPage() {
  const [loading, setLoading] = useState(true)
  const [competitors, setCompetitors] = useState([])
  const [changes, setChanges] = useState([])

  useEffect(() => {
    const fetchAnalytics = async () => {
      const [competitorItems, changeItems] = await Promise.all([
        competitorsApi.getAll(1, 100).then((res) => res.data.items).catch(() => []),
        monitoringApi.getChanges(100).then((res) => res.data.items).catch(() => []),
      ])
      setCompetitors(competitorItems)
      setChanges(changeItems)
      setLoading(false)
    }

    fetchAnalytics()
  }, [])

  const nameById = Object.fromEntries(competitors.map((c) => [c.id, c.company_name]))
  const colourByName = Object.fromEntries(
    competitors.map((c, index) => [c.company_name, companyColour(index)])
  )
  const industries = countBy(competitors, (c) => c.industry?.trim() || 'Not set')
  const namedIndustries = industries.filter(([name]) => name !== 'Not set')
  // Impact is an ordered scale, so it keeps its order instead of sorting by count.
  const impacts = countBy(changes, (c) => c.impact_score || 'Medium').sort(
    ([a], [b]) => IMPACT_LEVELS.indexOf(a) - IMPACT_LEVELS.indexOf(b)
  )

  return (
    <>
      <PageHeader
        title="Analytics"
        description="Based on your competitor list and up to 100 of the latest changes."
      />

      {loading ? (
        <SkeletonLoader count={6} height="88px" />
      ) : (
        <>
          <Figures
            items={[
              { label: 'Competitors', value: competitors.length },
              {
                label: 'Being monitored',
                value: competitors.filter((c) => c.is_active !== false).length,
              },
              { label: 'Changes', value: changes.length },
              { label: 'Industries', value: namedIndustries.length },
            ]}
          />

          <div className="mt-5">
            <ActivityBlocks changes={changes} competitors={competitors} />
          </div>

          <div className="mt-5 grid gap-5 md:grid-cols-2">
            <Breakdown
              title="Changes by competitor"
              rows={countBy(changes, (c) => nameById[c.competitor_id] || 'Other')}
              colours={colourByName}
              total={changes.length}
              emptyText="No changes found yet."
            />
            <Breakdown
              title="Changes by category"
              rows={countBy(changes, (c) => c.category)}
              hrefFor={(name) => `/monitoring?category=${encodeURIComponent(name)}`}
              total={changes.length}
              emptyText="No changes found yet."
            />
            <Breakdown
              title="Changes by impact"
              rows={impacts}
              hrefFor={(name) => `/monitoring?impact=${encodeURIComponent(name)}`}
              total={changes.length}
              emptyText="No changes found yet."
            />
            <Breakdown
              title="Competitors by industry"
              rows={industries}
              total={competitors.length}
              emptyText="No competitors yet."
            />
          </div>
        </>
      )}
    </>
  )
}

/** Bars with counts. With hrefFor, each row opens the changes behind it. colours: { [name]: colour } */
function Breakdown({ title, rows, total, emptyText, hrefFor, colours }) {
  const max = Math.max(1, ...rows.map(([, count]) => count))

  return (
    <Section title={title}>
      {rows.length === 0 ? (
        <p className="py-5 text-muted">{emptyText}</p>
      ) : (
        <ul className="space-y-3.5">
          {rows.map(([name, count], index) => (
            <li key={name} className="group">
              <div className="flex justify-between gap-4 text-sm">
                {hrefFor ? (
                  <Link href={hrefFor(name)} className="link">{name}</Link>
                ) : (
                  <span>{name}</span>
                )}
                <span className="whitespace-nowrap tabular-nums">
                  {count}
                  <span className="ml-2 inline-block w-10 text-right text-muted">
                    {Math.round((count / total) * 100)}%
                  </span>
                </span>
              </div>
              <div
                className="grow-x mt-1.5 h-3 rounded-full bg-key"
                style={{ background: colours?.[name], width: `${(count / max) * 100}%`, animationDelay: `${index * 60}ms` }}
              />
            </li>
          ))}
        </ul>
      )}
    </Section>
  )
}
