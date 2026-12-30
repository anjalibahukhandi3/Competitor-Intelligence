export default function Section({ title, action, children, className = '' }) {
  return (
    <section className={`surface ${className}`}>
      <div className="flex items-baseline justify-between gap-4 pb-4">
        <h2 className="text-lg">{title}</h2>
        {action}
      </div>
      {children}
    </section>
  )
}
