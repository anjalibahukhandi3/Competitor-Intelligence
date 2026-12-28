import CountUp from './CountUp'

/** A row of headline numbers. items: [{ label, value }] */
export default function Figures({ items }) {
  return (
    <dl className="grid grid-cols-2 gap-y-6 bg-panel px-5 py-6 sm:px-7 lg:grid-cols-4">
      {items.map(({ label, value }) => (
        <div key={label} className="flex flex-col-reverse justify-end">
          <dt className="text-sm text-muted">{label}</dt>
          <dd className="text-[34px] font-semibold leading-tight tabular-nums">
            <CountUp value={value} />
          </dd>
        </div>
      ))}
    </dl>
  )
}
