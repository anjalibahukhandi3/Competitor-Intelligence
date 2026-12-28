export default function Section({ title, action, children, className = '' }) {
  return (
    <section className={className}>
      <div className="flex items-baseline justify-between gap-4 border-b border-ink pb-2.5">
        <h2 className="text-lg leading-snug">{title}</h2>
        {action}
      </div>
      {children}
    </section>
  )
}
