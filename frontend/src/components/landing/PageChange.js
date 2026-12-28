/** Example of a tracked pricing page, with an edit marked up on it. */
export default function PageChange() {
  return (
    <figure className="w-full max-w-lg">
      <div className="rounded-[4px] border border-edge bg-paper">
        <p className="border-b border-line px-5 py-2.5 text-sm text-muted">fernhillcrm.example/pricing</p>
        <div className="px-5 py-7 sm:px-8">
          <p className="text-2xl font-semibold leading-tight">Plans for every sales team</p>

          <ul className="mt-6">
            <Plan name="Free" note="Up to 3 users" price="$0" removed />
            <Plan
              name="Team"
              note="Per user, billed yearly"
              price={
                <>
                  <s className="mr-3 font-normal text-muted">$29</s>
                  <span className="marked">$39</span>
                </>
              }
            />
            <Plan name="Business" note="Per user, billed yearly" price="$75" />
          </ul>
        </div>
      </div>

      <figcaption className="ml-auto mt-4 max-w-sm bg-ink px-5 py-4 text-paper">
        <span className="flex justify-between gap-4 text-sm opacity-75">
          <span>Pricing, high impact</span>
          <span>Example</span>
        </span>
        <span className="mt-1.5 block font-medium leading-snug">
          Fernhill dropped its free plan and raised Team by $10 per user.
        </span>
      </figcaption>
    </figure>
  )
}

function Plan({ name, note, price, removed = false }) {
  return (
    <li
      className={`flex items-center justify-between gap-4 border-t border-line py-4 ${
        removed ? 'text-muted line-through' : ''
      }`}
    >
      <span>
        <span className="block font-semibold">{name}</span>
        <span className="block text-sm text-muted">{note}</span>
      </span>
      <span className="whitespace-nowrap text-2xl font-semibold tabular-nums">{price}</span>
    </li>
  )
}
