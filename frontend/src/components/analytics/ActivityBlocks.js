'use client'

import { useEffect, useMemo, useRef, useState } from 'react'
import Section from '@/components/ui/Section'
import { useTheme } from '@/contexts/ThemeContext'
import { pluralize } from '@/utils/helpers'
import { lastMonths, monthKey } from '@/utils/months'

const MONTHS = 6
const MAX_ROWS = 6

/** Changes per competitor and month: a 3D view to explore, and a plain table. */
export default function ActivityBlocks({ changes, competitors }) {
  const canvasRef = useRef(null)
  const { resolvedTheme } = useTheme()
  const [view, setView] = useState('3d')
  const [hovered, setHovered] = useState(null)

  const { rows, months } = useMemo(() => {
    const months = lastMonths(MONTHS)
    const rows = competitors
      .map((competitor) => {
        const own = changes.filter((change) => change.competitor_id === competitor.id)
        const counts = months.map(
          ({ key }) => own.filter((change) => monthKey(change.created_at) === key).length
        )
        return { name: competitor.company_name, counts, total: counts.reduce((a, b) => a + b, 0) }
      })
      .filter((row) => row.total > 0)
      .sort((a, b) => b.total - a.total)
      .slice(0, MAX_ROWS)
    return { rows, months }
  }, [changes, competitors])

  useEffect(() => {
    if (view !== '3d' || rows.length === 0) return
    let cancelled = false
    let scene = null

    const start = async () => {
      try {
        const [{ createActivityBlocks }] = await Promise.all([
          import('./activityBlocksScene'),
          document.fonts.ready,
        ])
        if (cancelled) return
        scene = createActivityBlocks(canvasRef.current, {
          rows,
          months,
          fontFamily: getComputedStyle(document.body).fontFamily,
          onHover: setHovered,
        })
      } catch (err) {
        console.warn('3D view unavailable:', err)
        if (!cancelled) setView('table')
      }
    }

    start()
    return () => {
      cancelled = true
      scene?.dispose()
    }
  }, [view, rows, months, resolvedTheme])

  if (rows.length === 0) return null

  const caption = hovered
    ? `${rows[hovered.row].name}, ${months[hovered.month].full}: ${pluralize(
        rows[hovered.row].counts[hovered.month],
        'change'
      )}`
    : 'Point at a block to read it. Drag to turn.'

  return (
    <Section
      title="Who changed, and when"
      action={
        <div role="group" aria-label="View" className="flex gap-4 text-sm">
          {[
            ['3d', '3D'],
            ['table', 'Table'],
          ].map(([id, label]) => (
            <button
              key={id}
              type="button"
              aria-pressed={view === id}
              onClick={() => setView(id)}
              className={view === id ? 'font-semibold underline underline-offset-4' : 'text-muted hover:text-ink'}
            >
              {label}
            </button>
          ))}
        </div>
      }
    >
      {view === '3d' ? (
        <div className="bg-panel">
          <canvas
            key={resolvedTheme}
            ref={canvasRef}
            role="img"
            aria-label="Changes per competitor and month. The table view has the numbers."
            className="h-[300px] w-full cursor-grab touch-pan-y active:cursor-grabbing sm:h-[420px]"
          />
          <p aria-live="polite" className={`px-5 pb-5 text-center text-sm ${hovered ? 'font-medium' : 'text-muted'}`}>
            {caption}
          </p>
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-line text-muted">
                <th className="py-3 pr-4 text-left font-normal">Competitor</th>
                {months.map((month) => (
                  <th key={month.key} className="px-2 py-3 text-right font-normal">{month.short}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.name} className="border-b border-line">
                  <th className="py-3 pr-4 text-left font-medium">{row.name}</th>
                  {row.counts.map((count, index) => (
                    <td key={months[index].key} className={`px-2 py-3 text-right tabular-nums ${count ? '' : 'text-muted'}`}>
                      {count}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Section>
  )
}
