'use client'

import { useState } from 'react'
import Section from '@/components/ui/Section'
import Tabs from '@/components/ui/Tabs'
import { pluralize } from '@/utils/helpers'
import { lastMonths, monthKey } from '@/utils/months'

const RANGES = [6, 12]

/** Bars per month. Choosing one lists what changed in it. */
export default function ChangesByMonth({ changes }) {
  const [range, setRange] = useState(RANGES[0])
  const [selectedKey, setSelectedKey] = useState(null)

  const data = lastMonths(range).map((month) => ({
    ...month,
    changes: changes.filter((change) => monthKey(change.created_at) === month.key),
  }))
  const max = Math.max(1, ...data.map((month) => month.changes.length))
  const selected = data.find((month) => month.key === selectedKey)

  return (
    <Section
      title="By month"
      action={
        <Tabs
          size="sm"
          label="Period"
          tabs={RANGES.map((months) => ({ id: months, label: `${months} mo`, name: `Last ${months} months` }))}
          active={range}
          onChange={setRange}
        />
      }
    >
      <ol className={`mt-1 flex ${range > 6 ? 'gap-1' : 'gap-3'}`}>
        {data.map((month, index) => {
          const count = month.changes.length
          const isSelected = month.key === selectedKey
          return (
            <li key={month.key} className="min-w-0 flex-1">
              <button
                type="button"
                title={`${month.full}: ${pluralize(count, 'change')}`}
                aria-label={`${month.full}: ${pluralize(count, 'change')}`}
                aria-pressed={isSelected}
                disabled={count === 0}
                onClick={() => setSelectedKey(isSelected ? null : month.key)}
                className="group block w-full text-center text-[13px]"
              >
                <span className="flex h-36 flex-col justify-end">
                  <span className={count ? '' : 'text-muted'}>{count}</span>
                  <span
                    className={`grow-y mx-auto mt-1 block w-full max-w-10 rounded-lg transition ${
                      isSelected ? 'bg-ink' : 'bg-key group-hover:bg-key-deep'
                    }`}
                    style={{ height: `${(count / max) * 80}%`, animationDelay: `${index * 50}ms` }}
                  />
                </span>
                <span className={`mt-1.5 block ${isSelected ? 'font-semibold' : 'text-muted'}`}>
                  {range > 6 ? month.short[0] : month.short}
                </span>
              </button>
            </li>
          )
        })}
      </ol>

      {selected && (
        <ul aria-label={`Changes in ${selected.full}`} className="mt-4 space-y-2 rounded-control bg-panel px-4 py-3 text-sm">
          {selected.changes.slice(0, 4).map((change) => (
            <li key={change.id}>{change.summary}</li>
          ))}
          {selected.changes.length > 4 && (
            <li className="text-muted">and {selected.changes.length - 4} more</li>
          )}
        </ul>
      )}
    </Section>
  )
}
