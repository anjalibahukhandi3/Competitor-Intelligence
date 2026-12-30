'use client'

import { useEffect, useRef, useState } from 'react'
import { formatDate } from '@/utils/helpers'

const HEIGHT = 300
const MARGIN = { top: 16, bottom: 28, left: 52 }
export const MAX_LINES = 8

export const lineColor = (index) => `var(--chart-${index + 1})`

export function formatAmount(amount, currency) {
  const digits = Number.isInteger(amount) ? 0 : 2
  try {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: currency || 'USD',
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    }).format(amount)
  } catch {
    return `${amount} ${currency}`
  }
}

/** What a plan cost at a moment: its last known price before it, or null. */
export function amountAt(plan, time) {
  const point = plan.points.findLast(({ at }) => new Date(at).getTime() <= time)
  return point && time <= endOf(plan) ? point.amount : null
}

/** A plan still on offer keeps its last known price until today. */
const endOf = (plan) =>
  plan.current_price !== null ? Infinity : new Date(plan.points.at(-1).at).getTime()

/** A round step that gives about four lines. */
function niceStep(max) {
  const rough = max / 4
  const power = 10 ** Math.floor(Math.log10(rough))
  return [1, 2, 2.5, 5, 10].map((n) => n * power).find((step) => step >= rough)
}

/**
 * Price per month of each plan, as steps: a price holds until it changes.
 * plans: [{ key, name, currency, current_price, points, color }]
 */
export default function PriceChart({ plans, from, to, label }) {
  const frame = useRef(null)
  const [width, setWidth] = useState(0)
  const [activeTime, setActiveTime] = useState(null)

  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width))
    observer.observe(frame.current)
    return () => observer.disconnect()
  }, [])

  const currency = plans.find((plan) => plan.currency)?.currency
  const inRange = plans.flatMap((plan) => plan.points.map(({ at }) => new Date(at).getTime()))
  const times = [...new Set([from, ...inRange.filter((time) => time > from), to])].sort((a, b) => a - b)
  const shown = plans.flatMap((plan) => times.map((time) => amountAt(plan, time))).filter((v) => v !== null)
  const highest = Math.max(1, ...shown)
  const step = niceStep(highest)
  const top = Math.ceil(highest / step) * step

  // Room for "Business $120" at the end of a line; phones use the list above instead.
  const right = width > 560 ? 132 : 14
  const x = (time) => MARGIN.left + ((time - from) / (to - from)) * (width - MARGIN.left - right)
  const y = (amount) => HEIGHT - MARGIN.bottom - (amount / top) * (HEIGHT - MARGIN.top - MARGIN.bottom)

  const lines = plans.map((plan) => {
    const start = amountAt(plan, from)
    const points = plan.points
      .map((point) => ({ time: new Date(point.at).getTime(), amount: point.amount }))
      .filter(({ time }) => time >= from)
    const drawn = start === null ? points : [{ time: from, amount: start }, ...points]
    if (!drawn.length) return { plan, drawn }
    const end = Math.min(endOf(plan), to)
    const path = drawn
      .map(({ time, amount }, i) => (i ? `H${x(time)}V${y(amount)}` : `M${x(time)},${y(amount)}`))
      .join('')
    // Only where the price is new: every reading would clutter the line.
    const changes = points.filter(({ amount }, i) => i === 0 ? start !== amount : points[i - 1].amount !== amount)
    return { plan, drawn, changes, path: `${path}H${x(end)}`, end, last: drawn.at(-1).amount }
  })

  // Labels at the right edge, pushed apart where prices are close.
  const labels = lines
    .filter((line) => line.path)
    .map((line) => ({ ...line, labelY: y(line.last) }))
    .sort((a, b) => a.labelY - b.labelY)
  labels.forEach((item, i) => {
    if (i) item.labelY = Math.max(item.labelY, labels[i - 1].labelY + 18)
  })
  const overflow = labels.length ? labels.at(-1).labelY - (HEIGHT - MARGIN.bottom) : 0
  if (overflow > 0) {
    for (let i = labels.length - 1, limit = HEIGHT - MARGIN.bottom; i >= 0; i--, limit -= 18) {
      labels[i].labelY = Math.min(labels[i].labelY, limit)
    }
  }

  const months = Math.max(1, (to - from) / (30.4 * 86400000))
  const tickCount = Math.max(2, Math.min(Math.floor(months) + 1, width > 560 ? 6 : 3))
  const ticks = Array.from({ length: tickCount }, (_, i) => from + ((to - from) * i) / (tickCount - 1))

  const moveTo = (time) =>
    setActiveTime(times.reduce((best, t) => (Math.abs(t - time) < Math.abs(best - time) ? t : best)))
  const handleKeyDown = (e) => {
    const move = { ArrowLeft: -1, ArrowRight: 1 }[e.key]
    if (!move) return
    e.preventDefault()
    const index = activeTime === null ? times.length - 1 : times.indexOf(activeTime) + move
    setActiveTime(times[Math.min(times.length - 1, Math.max(0, index))])
  }

  return (
    <div ref={frame} className="relative">
      {width > 0 && (
        <svg
          width={width}
          height={HEIGHT}
          role="img"
          aria-label={label}
          tabIndex={0}
          className="block touch-pan-y text-[13px]"
          onPointerMove={(e) => {
            const left = e.clientX - e.currentTarget.getBoundingClientRect().left
            moveTo(from + ((left - MARGIN.left) / (width - MARGIN.left - right)) * (to - from))
          }}
          onPointerLeave={() => setActiveTime(null)}
          onKeyDown={handleKeyDown}
          onBlur={() => setActiveTime(null)}
        >
          {Array.from({ length: Math.round(top / step) + 1 }, (_, i) => i * step).map((amount) => (
            <g key={amount}>
              <line x1={MARGIN.left} x2={width - right} y1={y(amount)} y2={y(amount)} className="stroke-line" />
              <text x={MARGIN.left - 10} y={y(amount)} dy="0.32em" textAnchor="end" className="fill-muted">
                {formatAmount(amount, currency)}
              </text>
            </g>
          ))}
          {ticks.map((time, i) => (
            <text
              key={time}
              x={x(time)}
              y={HEIGHT - 6}
              textAnchor={i === 0 ? 'start' : i === ticks.length - 1 ? 'end' : 'middle'}
              className="fill-muted"
            >
              {new Date(time).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}
            </text>
          ))}

          {activeTime !== null && (
            <line x1={x(activeTime)} x2={x(activeTime)} y1={MARGIN.top} y2={HEIGHT - MARGIN.bottom} className="stroke-edge" />
          )}

          {lines.map(
            ({ plan, path, changes }) =>
              path && (
                <g key={plan.key} style={{ color: plan.color }}>
                  <path d={path} fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinejoin="round" />
                  {changes.map(({ time, amount }) => (
                    <circle key={time} cx={x(time)} cy={y(amount)} r="5" fill="currentColor" strokeWidth="2" className="stroke-paper" />
                  ))}
                </g>
              )
          )}
          {right > 100 &&
            labels.map(({ plan, labelY, last, end }) => (
              <text key={plan.key} x={x(end) + 10} y={labelY} dy="0.32em" className="fill-ink">
                {plan.name.length > 11 ? `${plan.name.slice(0, 10)}…` : plan.name}{' '}
                <tspan className="font-semibold">{last === 0 ? 'Free' : formatAmount(last, currency)}</tspan>
              </text>
            ))}
        </svg>
      )}

      {activeTime !== null && (
        <div
          role="status"
          className="pointer-events-none absolute top-2 z-10 min-w-40 rounded-control border border-line bg-ground px-4 py-3 text-sm shadow-lg"
          style={x(activeTime) > width / 2 ? { right: width - x(activeTime) + 12 } : { left: x(activeTime) + 12 }}
        >
          <p className="mb-1.5 text-muted">{formatDate(activeTime)}</p>
          {plans.map((plan) => {
            const amount = amountAt(plan, activeTime)
            return (
              amount !== null && (
                <p key={plan.key} className="flex items-center gap-2.5">
                  <span aria-hidden="true" className="h-[3px] w-4 rounded-full" style={{ background: plan.color }} />
                  <span className="font-semibold">{amount === 0 ? 'Free' : formatAmount(amount, currency)}</span>
                  <span className="text-muted">{plan.name}</span>
                </p>
              )
            )
          })}
        </div>
      )}
    </div>
  )
}
