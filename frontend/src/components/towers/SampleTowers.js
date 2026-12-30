'use client'

import { useEffect, useState } from 'react'
import PriceTowers from './PriceTowers'

// Invented companies. Prices as [days ago, amount].
const SAMPLES = [
  ['Fernhill', 'Team', [[365, 25], [190, 29], [40, 39]]],
  ['Ledgerly', 'Pro', [[365, 60], [95, 52]]],
  ['Orbit Desk', 'Team', [[365, 42], [250, 45], [70, 49]]],
  ['Tallyworks', 'Team', [[365, 24], [140, 15]]],
  ['Pinecart', 'Basic', [[365, 12], [310, 19]]],
]

const toCompany = ([name, plan, prices]) => ({
  name,
  plans: [
    {
      name: plan,
      currency: 'USD',
      current_price: `$${prices.at(-1)[1]}`,
      points: prices.map(([days, amount]) => ({ at: new Date(Date.now() - days * 86400000).toISOString(), amount })),
    },
  ],
})

/** Example prices over a year, playing in a loop. */
export default function SampleTowers({ count = SAMPLES.length, className }) {
  const [companies, setCompanies] = useState(null)

  // A phone has no room for all of them.
  useEffect(() => {
    setCompanies(SAMPLES.slice(0, window.innerWidth < 768 ? 3 : count).map(toCompany))
  }, [count])

  if (!companies) return null
  return (
    <PriceTowers
      companies={companies}
      autoPlay
      className={className}
      label="Glass towers for five example companies, as tall as their prices"
    />
  )
}
