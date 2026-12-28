export default function EmptyState({ title, description, action }) {
  return (
    <div className="bg-panel px-6 py-10 sm:px-10">
      <h3 className="text-lg">{title}</h3>
      <p className="mt-2 max-w-prose text-muted">{description}</p>
      {action && <div className="mt-6">{action}</div>}
    </div>
  )
}
