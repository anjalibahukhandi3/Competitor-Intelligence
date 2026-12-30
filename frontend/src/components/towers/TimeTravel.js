import { Pause, Play } from 'lucide-react'
import { formatDate } from '@/utils/helpers'

/**
 * Picks a day on a line. Marks on the line are the days a price changed.
 * Made for the blue panels, so its text is white.
 */
export default function TimeTravel({ from, to, time, marks, playing, onPlay, onChange }) {
  const share = (at) => (at - from) / (to - from)

  return (
    <div className="flex items-center gap-4 text-white">
      <button
        type="button"
        onClick={onPlay}
        aria-label={playing ? 'Pause' : 'Play the year'}
        className="press flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-white text-key-deep"
      >
        {playing ? <Pause className="h-5 w-5" fill="currentColor" /> : <Play className="ml-0.5 h-5 w-5" fill="currentColor" />}
      </button>
      <div className="relative min-w-0 flex-1">
        {marks.map(({ key, at }) => (
          <span
            key={key}
            aria-hidden="true"
            className="pointer-events-none absolute top-0 h-2 w-2 -translate-x-1/2 rounded-full bg-mark"
            style={{ left: `calc(12px + ${share(at)} * (100% - 24px))` }}
          />
        ))}
        <input
          type="range"
          min={0}
          max={1000}
          value={Math.round(share(time) * 1000)}
          onChange={(e) => onChange(from + (Number(e.target.value) / 1000) * (to - from))}
          aria-label="Day to show prices for"
          aria-valuetext={formatDate(time)}
          className="time-travel relative"
          style={{ '--share': share(time) }}
        />
      </div>
      <output className="w-[6.5rem] shrink-0 text-right text-[15px] font-semibold tabular-nums">{formatDate(time)}</output>
    </div>
  )
}
