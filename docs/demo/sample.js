// Browser-only fixtures for the Pages export. No API calls or credentials.
const ago = hours => new Date(Date.now() - hours * 3600000).toISOString()
const rows = [
  ['Orbitdesk', 'Productivity', 'United States', 'A shared workspace for project planning and team updates.', 'Pricing', 'Reduced the annual team plan from $15 to $12 per seat.'],
  ['Finchflow', 'Automation', 'Canada', 'No-code workflows for customer support teams.', 'Features', 'Added automatic ticket routing for paid accounts.'],
  ['Northpaper', 'Productivity', 'United Kingdom', 'Collaborative documents and knowledge bases.', 'Homepage', 'Replaced the developer headline with a message for enterprise teams.'],
  ['Pixeltrail', 'Analytics', 'India', 'Product usage analytics for mobile apps.', 'Features', 'Launched a retention dashboard for mobile teams.'],
  ['Relaynest', 'Automation', 'Germany', 'Connects sales tools and automates handoffs.', 'Pricing', 'Introduced a free plan for up to three users.'],
  ['Cedarview', 'Analytics', 'Australia', 'Reporting and forecasting for small businesses.', 'Documentation', 'Published a guide to exporting monthly forecasts.']
]
function watching(website) {
  return {is_own_company:false, check_every_hours:24, last_checked_at:ago(3), watched_pages:[
    {url:website, label:'Homepage', kind:'homepage'},
    {url:website+'/pricing', label:'Pricing', kind:'pricing'}]}
}
// Team price before and after the last change, Business price, open jobs, hiring departments
const facts = {
  Orbitdesk: [15, 12, 24, 14, ['Sales', 'Engineering']], Finchflow: [29, 35, 79, 6, ['Support']],
  Northpaper: [10, 10, 18, 21, ['Engineering', 'Marketing']], Pixeltrail: [39, 45, 99, 9, ['Data']],
  Relaynest: [25, 25, 60, 4, ['Sales']], Cedarview: [19, 17, 49, 2, ['Finance']]
}
let companies = rows.map(([company_name, industry, country, description], i) => ({
  id: String(i+1), company_name, industry, country, description, is_active: true,
  website: 'https://' + company_name.toLowerCase() + '.example', created_at: ago(72 + i*35),
  ...watching('https://' + company_name.toLowerCase() + '.example')
}))
let changes = []
let reports = []
const result = data => ({data})
const list = (items, limit) => result({items:items.slice(0, limit), total:items.length})
function scan(company, i = -1) {
  const detected_at = ago(i < 0 ? 0 : 1+i*4)
  const [, , , , category, description] = rows[i] || [,,,, 'Homepage', 'Sample scan found a new product headline.']
  changes.unshift({id:crypto.randomUUID(), snapshot_id:company.id, competitor_id:company.id, detected_at,
    created_at:detected_at, timestamp:detected_at, category, description, title:category,
    impact_score:['High','Medium','Low'][Math.abs(i)%3], summary:company.company_name + ' — ' + description, event_type:'change', event_id:crypto.randomUUID()})
}
function report(competitor_id, hours = 0) {
  const last = changes.find(c => c.competitor_id === competitor_id)
  const item = {id:crypto.randomUUID(), competitor_id, created_at:ago(hours), status:'completed',
    summary:last?.summary || 'Sample report. Run a simulated scan to see an update.',
    market_position:'Sample analysis for '+companies.find(c=>c.id===competitor_id)?.company_name,
    opportunities:'Compare the new offering with your customers’ most frequent requests.',
    threats:'Review recent changes with the product team before your next sales briefing.'}
  reports.unshift(item)
  return result(item)
}
companies.forEach((c,i) => {scan(c,i); report(c.id,i*4)})
changes.reverse()
export const competitorsApi = {
  getAll:async () => list(companies),
  getById:async id => result(companies.find(c => c.id === id)),
  create:async data => {
    const c = {...watching(data.website), ...data, id:crypto.randomUUID(), created_at:ago(0)}
    companies.unshift(c)
    return result(c)
  },
  update:async (id,data) => result(Object.assign(companies.find(c => c.id === id),data)),
  delete:async id => {
    companies = companies.filter(c => c.id !== id)
    changes = changes.filter(c => c.competitor_id !== id)
    reports = reports.filter(c => c.competitor_id !== id)
    return result({})
  }
}
export const reportsApi = {
  listForCompetitor:async (id,page,size) => list(reports.filter(r => r.competitor_id === id),size),
  getById:async id => result(reports.find(r => r.id === id)),
  triggerReport:async id => report(id)
}
export const monitoringApi = {
  getChanges:async (limit,category,impact) => list(changes.filter(c =>
    (!category || category === c.category) && (!impact || impact === c.impact_score)),limit),
  getTimeline:async id => list(changes.filter(c => c.competitor_id === id)),
  runMonitoring:async ids => {
    const targets = companies.filter(c => !ids || ids.includes(c.id))
    targets.forEach(c => scan(c))
    return result({enqueued:targets.length})
  },
  triggerForCompetitor:async id => monitoringApi.runMonitoring([id]),
  getSnapshot:async id => {
    const c = companies.find(c => c.id === id)
    return result({id, created_at:ago(3), pages:c.watched_pages.map(({url,label}) =>
      ({url, label, content:c.company_name + '\n\n' + (c.description || 'Sample page')}))})
  },
  compareSnapshot:async id => result({snapshot_id:id, taken_at:ago(3), compared_with:ago(27), pages:[{
    label:'Pricing', url:'', changed:prices(id)[0] !== prices(id)[1],
    before:{snapshot_id:id, page:0}, after:{snapshot_id:id, page:1},
    before_areas:prices(id)[0] !== prices(id)[1] ? [PRICE_AREA] : [],
    after_areas:prices(id)[0] !== prices(id)[1] ? [PRICE_AREA] : []}]}),
  getPicture:async ({snapshot_id, page}) => ({data:drawPage(snapshot_id, page)})
}

const prices = id => facts[companies.find(c => c.id === id)?.company_name] || [20, 20, 40, null, []]
const PRICE_AREA = [0.385, 0.425, 0.13, 0.1]

function drawPage(id, version) {
  const [before, after, business] = prices(id)
  const name = companies.find(c => c.id === id).company_name.replace(/[<&>]/g, '')
  const plan = (x, title, price) => `<rect x="${x}" y="200" width="270" height="260" rx="20" fill="#fff" stroke="#ccd"/>
    <text x="${x+28}" y="250" font-size="26">${title}</text><text x="${x+28}" y="325" font-size="60">$${price}</text>
    <text x="${x+28}" y="370" font-size="20">per month</text>`
  return new Blob([`<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="640" font-family="sans-serif" fill="#223">
    <rect width="1000" height="640" fill="#f6f6f3"/><text x="65" y="100" font-size="44">${name} pricing</text>
    ${plan(65, 'Free', 0)}${plan(365, 'Team', version ? after : before)}${plan(665, 'Business', business)}</svg>`],
  {type:'image/svg+xml'})
}

function history(c) {
  const [before, after, business] = prices(c.id)
  const month = n => `$${n}/mo`
  const plan = (name, amounts) => ({key:name.toLowerCase(), name, currency:'USD', current_price:amounts.at(-1) ? month(amounts.at(-1)) : 'Free',
    points:amounts.map((amount, i) => ({at:ago([4000, 1400 - Number(c.id || 0)*150][i]), amount, price:amount ? month(amount) : 'Free'}))})
  const plans = [plan('Free', [0]), plan('Team', before === after ? [after] : [before, after]), plan('Business', [business])]
  const at = plans[1].points.at(-1).at
  return {competitor_id:c.id, company_name:c.company_name, is_own_company:c.is_own_company, first_read_at:ago(4000), last_read_at:ago(3), plans,
    moves:before === after ? [] : [{at, plan:'Team', kind:after > before ? 'raised' : 'lowered', before:month(before), after:month(after),
      percent:Math.round((after/before - 1)*1000)/10}]}
}
// Companies added in the demo have no facts yet, as in the real app.
const ownFirst = () => [...companies].sort((a, b) => b.is_own_company - a.is_own_company)

export const pricesApi = {getHistory:async () => list(ownFirst().filter(c => facts[c.company_name]).map(history))}

export const comparisonApi = {get:async () => list(ownFirst().map(c => {
  const known = facts[c.company_name]
  const {plans} = history(c)
  return {competitor_id:c.id, company_name:c.company_name, website:c.website, is_own_company:c.is_own_company,
    prices_read_at:known ? ago(3) : null, report_created_at:known ? ago(3) : null, tagline:c.description,
    plans:known ? plans.map(({name, current_price, points}) =>
      ({name, price:current_price, monthly_amount:points.at(-1).amount, currency:'USD', features:[]})) : [],
    lowest_paid_plan:known ? {name:'Team', price:`$${known[1]}/mo`, monthly_amount:known[1], currency:'USD', features:[]} : null,
    has_free_plan:known ? true : null, pricing_model:null, features:known ? rows.filter(r => r[0] === c.company_name).map(r => r[5]) : [],
    target_customers:[], open_roles:known ? known[3] : null, hiring_departments:known ? known[4] : [],
    hiring_trend:known ? (known[3] > 8 ? 'hiring' : 'stable') : null,
    changes_last_30_days:changes.filter(x => x.competitor_id === c.id).length}
}))}

export const askApi = {ask:async question => {
  await new Promise(done => setTimeout(done, 600))
  const known = companies.filter(c => facts[c.company_name])
  const names = items => items.map(c => c.company_name).join(', ') || 'Nobody'
  const answer = /hir|job/i.test(question)
    ? `${names(known.toSorted((a, b) => prices(b.id)[3] - prices(a.id)[3]).slice(0, 1))} has the most open jobs.`
    : /free/i.test(question) ? `These have a free plan: ${names(known)}.`
    : /raise|up|increase/i.test(question) ? `These raised a price: ${names(known.filter(c => prices(c.id)[1] > prices(c.id)[0]))}.`
    : /price|cheap|cost/i.test(question) ? `These lowered a price: ${names(known.filter(c => prices(c.id)[1] < prices(c.id)[0]))}.`
    : `The latest change is from ${changes[0]?.summary ?? 'nobody'}`
  return {data:{answer:answer + '\n\nThis demo answers a few sample questions only.', sources:[]}}
}}

const CHANNEL = {enabled:false, ready:true, setup_needed:null, destination:null}
let alerts = {rule:'prices', recent:[], email:{...CHANNEL, destination:'demo@example.com'}, slack:{...CHANNEL, ready:false}, whatsapp:{...CHANNEL, ready:false}}
export const alertsApi = {
  get:async () => result(alerts),
  update:async changes => {
    alerts = {...alerts, rule:changes.rule ?? alerts.rule}
    for (const [name, field] of [['email'], ['slack', 'slack_webhook_url'], ['whatsapp', 'whatsapp_number']]) {
      const channel = {...alerts[name], enabled:changes[name + '_enabled'] ?? alerts[name].enabled}
      if (field && field in changes) Object.assign(channel, {destination:changes[field] && 'Saved in this demo', ready:!!changes[field], enabled:false})
      alerts[name] = channel
    }
    return result(alerts)
  },
  sendTest:async channel => {
    alerts = {...alerts, recent:[{id:crypto.randomUUID(), channel, title:'Test alert (simulated)', status:'sent', error:null, created_at:ago(0)}, ...alerts.recent]}
    return result({})
  }
}

let profile = {id:'demo', email:'demo@example.com', first_name:'Demo', last_name:'Visitor', company:'Example Ltd'}
export const authApi = {
  getProfile:async () => result(profile),
  updateProfile:async changes => result(profile = {...profile, ...changes}),
  changePassword:async () => {}
}
