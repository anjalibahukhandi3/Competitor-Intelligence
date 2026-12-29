const rows = [
  ['Orbitdesk', 'Productivity', 'United States', 'A shared workspace for project planning and team updates.', 'Pricing', 'Reduced the annual team plan from $15 to $12 per seat.'],
  ['Finchflow', 'Automation', 'Canada', 'No-code workflows for customer support teams.', 'Features', 'Added automatic ticket routing for paid accounts.'],
  ['Northpaper', 'Productivity', 'United Kingdom', 'Collaborative documents and knowledge bases.', 'Homepage', 'Replaced the developer headline with a message for enterprise teams.'],
  ['Pixeltrail', 'Analytics', 'India', 'Product usage analytics for mobile apps.', 'Features', 'Launched a retention dashboard for mobile teams.'],
  ['Relaynest', 'Automation', 'Germany', 'Connects sales tools and automates handoffs.', 'Pricing', 'Introduced a free plan for up to three users.'],
  ['Cedarview', 'Analytics', 'Australia', 'Reporting and forecasting for small businesses.', 'Documentation', 'Published a guide to exporting monthly forecasts.']
]

const notes = [
  ['The new price saves $36 per seat per year for a team billed monthly on an annual commitment.', 'Compare annual contract terms before adjusting your own rates.', 'A lower entry price may affect renewals.'],
  ['Routing is included on paid accounts. The announcement gives no limits on rule count.', 'Test how the routing rules handle unassigned cases.', 'Paid teams may need fewer separate workflow tools.'],
  ['The homepage now addresses enterprise purchasing teams. This is a messaging change, not evidence of new features.', 'Check whether the compliance documentation has also changed.', 'Enterprise prospects may consider Northpaper earlier in procurement.'],
  ['The retention view groups mobile users by their first week of activity.', 'Compare cohort definitions with the reports used by your customers.', 'A built-in view reduces the need for custom exports.'],
  ['Teams of three or fewer can evaluate the product without a paid subscription.', 'Review which integrations remain available after the trial.', 'Small accounts may delay moving to a paid plan.'],
  ['The new instructions explain how to export forecasts for monthly business reviews.', 'Test the documented file format against your reporting workflow.', 'Easier exports could reduce onboarding effort.'],
]
export const examples = rows.map(([company_name,industry,country,description,category,update],i) => {
  const id = String(i+1)
  const date = new Date(Date.now() - (i*4+1)*3600000).toISOString()
  const [analysis,opportunities,threats] = notes[i]
  const company = {id,company_name,industry,country,description,is_active:true,
    website:'https://' + company_name.toLowerCase() + '.example',created_at:date}
  const change = {id:'change-'+id,competitor_id:id,created_at:date,category,
    summary:company_name+' — '+update,impact_score:['High','Medium','Low'][i%3]}
  const report = {id:'sample-'+id, competitor_id:id, competitor_name:company_name,
    created_at:date, status:'completed', downloadable:true, summary:change.summary,
    market_position:description, opportunities, threats,
    strengths:update, weaknesses:'The announcement does not include customer adoption figures.',
    pricing_analysis:category==='Pricing'?analysis:'No new pricing evidence in this example.',
    feature_analysis:category==='Pricing'?'This update concerns price and eligibility.':analysis}
  return {company,change,report}
})
