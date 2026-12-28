export default function Tabs({ tabs, active, onChange, label }) {
  return (
    <div role="group" aria-label={label} className="flex gap-6 border-b border-line">
      {tabs.map((tab) => (
        <button
          key={tab.id}
          type="button"
          aria-pressed={active === tab.id}
          onClick={() => onChange(tab.id)}
          className={`-mb-px border-b-2 pb-2.5 pt-1 font-medium ${
            active === tab.id ? 'border-ink' : 'border-transparent text-muted hover:text-ink'
          }`}
        >
          {tab.label}
        </button>
      ))}
    </div>
  )
}
