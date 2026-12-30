export default function EmptyState({ title, description, action }) {
  return (
    <div className="surface sm:p-10">
      <h3 className="text-xl">{title}</h3>
      <p className="mt-2 max-w-prose text-muted">{description}</p>
      {action && <div className="mt-6">{action}</div>}
    </div>
  )
}
