import CountUp from './CountUp'

/** A row of headline numbers. items: [{ label, value }] */
export default function Figures({ items }) {
  return (
    <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-sheet border border-line bg-line lg:grid-cols-4">
      {items.map(({ label, value }) => (
        <div key={label} className="flex flex-col-reverse justify-end bg-paper px-5 py-5 sm:px-7">
          <dt className="mt-1.5 text-sm text-muted">{label}</dt>
          <dd className="font-display font-semibold tracking-[-0.022em] text-[34px] leading-none tabular-nums">
            <CountUp value={value} />
          </dd>
        </div>
      ))}
    </dl>
  )
}
