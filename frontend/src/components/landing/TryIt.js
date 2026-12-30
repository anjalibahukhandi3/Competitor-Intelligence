'use client'

import { useState } from 'react'
import ChangeEntry from '@/components/changes/ChangeEntry'
import Field from '@/components/forms/Field'
import InputField from '@/components/forms/InputField'
import Button from '@/components/ui/Button'

const ORIGINAL = { headline: 'Plans for every sales team', price: 29, hasFreePlan: true }
const START = { ...ORIGINAL, price: 39 }

const priceLine = (price) => `Team: $${price} per user`

/** Compares the edited page with the original, one entry per difference. */
function findChanges({ headline, price, hasFreePlan }) {
  const changes = []
  if (price !== ORIGINAL.price) {
    const gap = Math.abs(price - ORIGINAL.price)
    changes.push({
      category: 'Pricing',
      impact_score: gap >= 5 ? 'High' : 'Medium',
      summary: `Team ${price > ORIGINAL.price ? 'went up' : 'came down'} by $${gap} per user.`,
      removed_content: priceLine(ORIGINAL.price),
      added_content: priceLine(price),
    })
  }
  if (!hasFreePlan) {
    changes.push({
      category: 'Pricing',
      impact_score: 'High',
      summary: 'The free plan was removed.',
      removed_content: 'Free for up to 3 users',
    })
  }
  if (headline.trim() !== ORIGINAL.headline) {
    changes.push({
      category: 'Homepage',
      impact_score: 'Medium',
      summary: headline.trim() ? 'The headline was rewritten.' : 'The headline was removed.',
      removed_content: ORIGINAL.headline,
      added_content: headline,
    })
  }
  return changes
}

export default function TryIt() {
  const [page, setPage] = useState(START)
  const changes = findChanges(page)
  const update = (patch) => setPage((current) => ({ ...current, ...patch }))

  return (
    <div className="grid gap-5 lg:grid-cols-2">
      <div className="surface space-y-6 sm:p-8">
        <InputField
          label="Headline"
          value={page.headline}
          maxLength={60}
          onChange={(e) => update({ headline: e.target.value })}
        />
        <Field label={`Team price: $${page.price}`} required>
          {(control) => (
            <input
              {...control}
              type="range"
              min="9"
              max="79"
              value={page.price}
              onChange={(e) => update({ price: Number(e.target.value) })}
              className="h-8 w-full cursor-pointer accent-key"
            />
          )}
        </Field>
        <label className="flex cursor-pointer items-center gap-3">
          <input
            type="checkbox"
            checked={page.hasFreePlan}
            onChange={(e) => update({ hasFreePlan: e.target.checked })}
            className="h-5 w-5 accent-key"
          />
          Offer a free plan
        </label>
        <Button variant="secondary" size="sm" onClick={() => setPage(ORIGINAL)} disabled={!changes.length}>
          Undo all edits
        </Button>
      </div>

      <div aria-live="polite" className="surface min-h-[19rem] sm:p-8">
        {changes.length === 0 ? (
          <p className="text-muted">Nothing changed. Edit the page to see an entry appear here.</p>
        ) : (
          changes.map((change) => (
            <div key={`${change.category}-${Boolean(change.added_content)}`} className="pop row">
              <ChangeEntry change={change} competitorName="Your test page" when="Now" />
            </div>
          ))
        )}
      </div>
    </div>
  )
}
