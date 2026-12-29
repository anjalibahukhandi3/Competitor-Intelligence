// Seeded examples are generated alongside their PDFs. All edits stay in this tab.
import examples from './examples.json'

let companies = examples.map(x => x.company)
let changes = examples.map(x => x.change)
let reports = examples.map(x => x.report)
const result = data => ({data})
const list = (items, limit) => result({items:items.slice(0, limit), total:items.length})
const now = () => new Date().toISOString()

function scan(company) {
  changes.unshift({id:crypto.randomUUID(), competitor_id:company.id, created_at:now(),
    category:'Homepage', impact_score:'Unknown', summary:company.company_name+' — Sample homepage update.'})
}

function report(competitor_id) {
  const company = companies.find(c => c.id === competitor_id)
  const last = changes.find(c => c.competitor_id === competitor_id)
  const item = {id:crypto.randomUUID(), competitor_id, competitor_name:company.company_name,
    created_at:now(), status:'completed', downloadable:false,
    summary:last?.summary || 'No sample changes yet. Try a simulated scan.',
    market_position:company.description, opportunities:'Inspect the sample snapshot from the monitoring timeline.'}
  reports.unshift(item)
  return result(item)
}
export const competitorsApi = {
  getAll:async (page=1,size=20) => list(companies,size),
  getById:async id => result(companies.find(c => c.id === id)),
  create:async data => {
    const c = {...data, id:crypto.randomUUID(), created_at:now()}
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
  list:async (id,page=1,size=20) => {
    const items = reports.filter(r => !id || r.competitor_id === id)
    return result({items:items.slice((page-1)*size,page*size), total:items.length})
  },
  download:async id => {
    if (!examples.some(x=>x.report.id===id)) throw new Error('No example PDF')
    const response = await fetch('/Competitor-Intelligence/examples/report_' + id + '.pdf')
    if (!response.ok) throw new Error('Example unavailable')
    return result(await response.blob())
  },
  getById:async id => result(reports.find(r => r.id === id)),
  triggerReport:async id => report(id)
}
export const monitoringApi = {
  getChanges:async (limit,category,impact) => list(changes.filter(c =>
    (!category || category === c.category) && (!impact || impact === c.impact_score)),limit),
  getTimeline:async id => list(changes.filter(c => c.competitor_id === id).map(c => ({
    event_type:'snapshot',event_id:c.id,created_at:c.created_at,title:c.category,description:c.summary
  }))),
  getSnapshot:async id => {
    const c = changes.find(x => x.id === id)
    const company = companies.find(x => x.id === c.competitor_id)
    return result({id, created_at:c.created_at,homepage_content:company.description+'\n'+c.summary,
      pricing_content:c.category==='Pricing' ? c.summary : null})
  },
  runMonitoring:async ids => {
    const targets = companies.filter(c => ids?.length ? ids.includes(c.id) : c.is_active)
    targets.forEach(c => scan(c))
    return result({enqueued:targets.length})
  },
  triggerForCompetitor:async id => monitoringApi.runMonitoring([id])
}
