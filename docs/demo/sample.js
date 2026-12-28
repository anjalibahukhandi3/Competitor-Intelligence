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
let companies = rows.map(([company_name, industry, country, description], i) => ({
  id: String(i+1), company_name, industry, country, description, is_active: true,
  website: 'https://' + company_name.toLowerCase() + '.example', created_at: ago(72 + i*35)
}))
let changes = []
let reports = []
const result = data => ({data})
const list = (items, limit) => result({items:items.slice(0, limit), total:items.length})
function scan(company, i = -1) {
  const detected_at = ago(i < 0 ? 0 : 1+i*4)
  const [, , , , category, description] = rows[i] || [,,,, 'Homepage', 'Sample scan found a new product headline.']
  changes.unshift({id:crypto.randomUUID(), competitor_id:company.id, detected_at,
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
    const c = {...data, id:crypto.randomUUID(), created_at:ago(0)}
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
  triggerForCompetitor:async id => monitoringApi.runMonitoring([id])
}
