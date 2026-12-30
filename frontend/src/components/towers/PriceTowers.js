'use client'

import { useEffect, useMemo, useRef, useState } from 'react'
import { amountAt, formatAmount } from '@/components/prices/PriceChart'
import { prefersReducedMotion } from '@/utils/motion'
import TimeTravel from './TimeTravel'
import Towers from './Towers'

const DAY = 86400000
const YEAR = 365 * DAY
const PLAY_MS = 14000
const REST_MS = 5000
const STEP_MS = 50
const NOTE_DAYS = 32

/** The plan to show for a company: the one that moved last, else the cheapest paid one. */
function pickPlan(plans) {
  const known = plans.filter((plan) => plan.points.length && plan.current_price !== null)
  const lastMove = (plan) => (plan.points.length > 1 ? new Date(plan.points.at(-1).at).getTime() : 0)
  const moved = known.filter(lastMove).sort((a, b) => lastMove(b) - lastMove(a))[0]
  const paid = known.filter((plan) => plan.points.at(-1).amount > 0)
  return moved ?? paid.sort((a, b) => a.points.at(-1).amount - b.points.at(-1).amount)[0] ?? known[0] ?? null
}

/** Every price change of the shown plans, oldest first. */
function findMoves(companies, from) {
  return companies
    .flatMap(({ name, plan }, index) =>
      (plan?.points ?? []).slice(1).map((point, i) => ({
        key: `${index}-${point.at}`,
        index,
        at: new Date(point.at).getTime(),
        was: plan.points[i].amount,
        now: point.amount,
        text: `${name} ${point.amount > plan.points[i].amount ? 'raised' : 'cut'} its price to ${formatAmount(point.amount, plan.currency)}`,
      }))
    )
    .filter(({ at, was, now }) => at > from && was !== now)
    .sort((a, b) => a.at - b.at)
}

/**
 * Glass towers for prices, with a line to travel back over the last year.
 *
 * companies: [{ name, plans }], plans as in GET /prices, or null when unknown
 * add:       text for a free place at the end
 * autoPlay:  plays the year in a loop until someone takes over
 * noteFor:   (index) => text for the tower being pointed at
 */
export default function PriceTowers({ companies, add, autoPlay = false, noteFor, onPick, label, className = '' }) {
  const rootRef = useRef(null)
  const [pointed, setPointed] = useState(null)
  const [playing, setPlaying] = useState(false)
  const [time, setTime] = useState(null)

  const { from, to, highest, shown, towers, moves } = useMemo(() => {
    const to = Date.now()
    const shown = companies.map(({ name, plans }) => ({ name, plan: plans && pickPlan(plans), unknown: !plans }))
    const points = shown.flatMap(({ plan }) => plan?.points ?? [])
    const first = Math.min(to, ...points.map(({ at }) => new Date(at).getTime()))
    const from = Math.max(first, to - YEAR)
    return {
      from,
      to,
      shown,
      highest: Math.max(1, ...points.map(({ amount }) => amount)),
      towers: shown.map(({ name, plan }) => ({
        name,
        start: plan ? amountAt(plan, from) ?? plan.points[0].amount : null,
      })),
      moves: findMoves(shown, from),
    }
  }, [companies])

  const canTravel = to - from > 7 * DAY && moves.length > 0
  const day = time ?? to

  const prices = useMemo(
    () =>
      shown.map(({ plan, unknown }) => {
        const amount = plan ? amountAt(plan, day) : null
        if (amount === null) return { amount, text: unknown ? '' : 'No price yet' }
        const price = amount === 0 ? 'Free' : formatAmount(amount, plan.currency)
        return { amount, text: plan.name === price ? price : `${plan.name} ${price}` }
      }),
    [shown, day]
  )

  useEffect(() => {
    if (autoPlay && canTravel && !prefersReducedMotion()) {
      setPlaying(true)
    }
  }, [autoPlay, canTravel])

  useEffect(() => {
    if (!playing) return
    let rest = 0
    const timer = setInterval(() => {
      const box = rootRef.current?.getBoundingClientRect()
      if (!box || document.hidden || box.bottom < 0 || box.top > window.innerHeight) return
      setTime((current) => {
        const next = Math.min(to, (current ?? to) + ((to - from) * STEP_MS) / PLAY_MS)
        if (next < to) return next
        rest += STEP_MS
        if (rest < REST_MS) return to
        rest = 0
        return autoPlay ? from : to
      })
    }, STEP_MS)
    return () => clearInterval(timer)
  }, [playing, autoPlay, from, to])

  // Played once, the year ends today.
  useEffect(() => {
    if (playing && !autoPlay && time === to) setPlaying(false)
  }, [playing, autoPlay, time, to])

  const play = () => {
    if (!playing && day >= to) setTime(from)
    setPlaying(!playing)
  }
  const travel = (value) => {
    setPlaying(false)
    setTime(value)
  }

  const latestMove = moves.findLast(({ at }) => at <= day && day - at < NOTE_DAYS * DAY)
  const isTravelling = playing || day < to
  const note = useMemo(() => {
    if (pointed !== null) return { index: pointed, text: noteFor?.(pointed) ?? prices[pointed].text }
    return isTravelling && latestMove ? latestMove : null
  }, [pointed, noteFor, prices, isTravelling, latestMove])

  return (
    <div ref={rootRef} className={`flex flex-col ${className}`}>
      <div className="relative min-h-0 flex-1">
        <Towers
          towers={towers}
          add={add}
          highest={highest}
          prices={prices}
          note={note}
          isLive={!playing}
          label={label}
          onPoint={setPointed}
          onPick={onPick}
        />
      </div>
      {canTravel && (
        <div className="relative px-5 pb-5 sm:px-7">
          <TimeTravel from={from} to={to} time={day} marks={moves} playing={playing} onPlay={play} onChange={travel} />
          <p className="mt-2 text-sm text-white/85">
            The glass is the price on that day. The solid core is the price at the start: orange went up, green came down.
          </p>
        </div>
      )}
    </div>
  )
}
