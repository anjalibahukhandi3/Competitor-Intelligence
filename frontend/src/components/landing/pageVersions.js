// Five days of one invented pricing page. `marked` names the line that is new that day.
const PLANS = {
  free: { id: 'free', name: 'Free', note: 'Up to 3 users', price: '$0' },
  team: { id: 'team', name: 'Team', note: 'Per user, billed yearly', price: '$29' },
  business: { id: 'business', name: 'Business', note: 'Per user, billed yearly', price: '$75' },
}

const OLD_TITLE = 'Plans for every sales team'
const NEW_TITLE = 'The CRM for bigger teams'
const TRIAL = { id: 'trial', name: '14-day trial', note: 'Then pick a plan', price: '$0' }

export const PAGE_URL = 'fernhillcrm.example/pricing'

export const PAGE_VERSIONS = [
  {
    day: 'Mon',
    title: OLD_TITLE,
    plans: [PLANS.free, PLANS.team, PLANS.business],
    found: 'First copy saved. Later checks compare against it.',
  },
  {
    day: 'Tue',
    title: OLD_TITLE,
    plans: [PLANS.free, PLANS.team, PLANS.business],
    found: 'Checked. Nothing changed.',
  },
  {
    day: 'Wed',
    title: NEW_TITLE,
    plans: [PLANS.free, PLANS.team, PLANS.business],
    marked: 'title',
    found: 'New headline: Fernhill now talks to bigger teams.',
  },
  {
    day: 'Thu',
    title: NEW_TITLE,
    plans: [PLANS.free, { ...PLANS.team, price: '$39', was: '$29' }, PLANS.business],
    marked: 'team',
    found: 'Team went up by $10 per user.',
  },
  {
    day: 'Fri',
    title: NEW_TITLE,
    plans: [TRIAL, { ...PLANS.team, price: '$39' }, PLANS.business],
    marked: 'trial',
    found: 'The free plan is gone. A 14-day trial replaced it.',
  },
]
