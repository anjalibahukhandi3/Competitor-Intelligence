'use client'

import { useCallback, useEffect, useMemo, useState } from 'react'
import { useRouter } from 'next/navigation'
import PriceTowers from '@/components/towers/PriceTowers'
import { pluralize } from '@/utils/helpers'

const MAX_TOWERS = 6

/**
 * The person's own competitors as glass towers, those that changed most first.
 * Choosing a tower opens that competitor, the free place adds one.
 *
 * prices:  items of GET /prices, or null when they could not be loaded
 * changes: the ones to count, such as this week's
 */
export default function CompetitorTowers({ competitors, prices, changes, onAdd, className }) {
  const router = useRouter()
  const [limit, setLimit] = useState(null)

  // A phone has no room for more.
  useEffect(() => {
    setLimit(window.innerWidth < 768 ? 3 : MAX_TOWERS)
  }, [])

  const companies = useMemo(
    () =>
      competitors
        .map(({ id, company_name }) => ({
          name: company_name,
          plans: prices && (prices.find(({ competitor_id }) => competitor_id === id)?.plans ?? []),
          count: changes.filter(({ competitor_id }) => competitor_id === id).length,
        }))
        .sort((a, b) => b.count - a.count)
        .slice(0, limit ?? 0),
    [competitors, prices, changes, limit]
  )

  const noteFor = useCallback(
    (index) => {
      const company = companies[index]
      if (!company) return 'Add a competitor'
      return `Open ${company.name}. ${company.count ? `${pluralize(company.count, 'change')} this week` : 'Nothing new this week'}`
    },
    [companies]
  )

  if (limit === null) return null
  return (
    <PriceTowers
      companies={companies}
      add="Add one"
      className={className}
      noteFor={noteFor}
      onPick={(index) =>
        companies[index] ? router.push(`/competitors?q=${encodeURIComponent(companies[index].name)}`) : onAdd()
      }
      label="Your competitors as glass towers, as tall as their prices. Price history has the same numbers in text."
    />
  )
}
