import Reveal from '@/components/ui/Reveal'

/** What the product does, each with a small working picture of it. */
export default function Features() {
  return (
    <div className="mt-10 grid gap-5 lg:grid-cols-5">
      <Feature
        className="lg:col-span-3"
        title="What was added, what was removed"
        text="Changes are listed with the wording that moved, sorted into categories such as pricing, features or hiring, and rated by impact."
      >
        <div className="space-y-3 font-display text-2xl font-semibold sm:text-4xl">
          <p><s className="text-muted decoration-danger decoration-2">Team: $29 per seat</s></p>
          <p>
            <span className="brand inline-block rounded-control px-4 py-1">
              Team: $39 per seat
            </span>
          </p>
        </div>
      </Feature>

      <Feature
        className="lg:col-span-2"
        title="The pages you choose"
        text="Start with the homepage and pricing page, then add jobs, features or news. Each check saves a copy and a picture, so you can see before and after."
      >
        <div className="relative h-36">
          {['Mon', 'Tue', 'Wed'].map((day, index) => (
            <div
              key={day}
              className={`absolute left-0 top-0 w-40 rounded-control p-4 text-sm font-semibold shadow-lg transition-transform duration-500 ${COPIES[index]}`}
            >
              {day}
              <span className="mt-3 block h-2 w-4/5 rounded-full bg-current opacity-25" />
              <span className="mt-2 block h-2 w-3/5 rounded-full bg-current opacity-25" />
              <span className="mt-2 block h-2 w-2/3 rounded-full bg-current opacity-25" />
            </div>
          ))}
        </div>
      </Feature>

      <Feature
        className="lg:col-span-5"
        title="Reports you can hand over"
        text="Generate a written analysis of a competitor, covering strengths, weaknesses, pricing and position. Read it on screen or download the PDF."
      >
        <ul className="flex flex-wrap items-end gap-3 font-semibold">
          {['Strengths', 'Weaknesses', 'Pricing', 'Position'].map((name) => (
            <li
              key={name}
              className="rounded-control bg-panel px-4 py-2"
            >
              {name}
            </li>
          ))}
          <li className="brand rounded-control px-4 py-2">PDF</li>
        </ul>
      </Feature>
    </div>
  )
}

const COPIES = [
  'bg-panel text-ink',
  'translate-x-14 translate-y-3 bg-line text-ink group-hover:translate-x-20',
  'brand translate-x-28 translate-y-6 group-hover:translate-x-40',
]

function Feature({ title, text, className, children }) {
  return (
    <Reveal className={className}>
      <section className="surface group flex h-full flex-col overflow-hidden sm:p-8">
        <div className="mb-8 flex-1">{children}</div>
        <h3 className="text-xl">{title}</h3>
        <p className="mt-2 max-w-prose leading-relaxed text-muted">{text}</p>
      </section>
    </Reveal>
  )
}
