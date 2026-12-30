// Made-up fees, claims and reviews for the sample preview and the public demo.
const ago = days => new Date(Date.now() - days * 86400000).toISOString()
const FEE_PAGES = ['fees', 'terms', 'pricing']

// [use, product, name, charge, low, high, when, quote, extras]
const FEES = [
  [
    ['loan', 'Personal loan', 'Processing fee', 'percent', 2, 4, 'always', 'A processing fee of 2% to 4% applies, subject to a minimum of ₹199.', {minimum:199, tax_extra:true, currency:'INR'}],
    ['loan', 'Personal loan', 'Interest', 'percent_per_month', 1.5, 2.5, 'always', 'Interest from 1.5% to 2.5% per month.'],
    ['loan', 'Personal loan', 'Late payment', 'fixed', 500, 500, 'late', 'A charge of ₹500 is applied to each missed instalment.', {currency:'INR', tax_extra:true}],
    ['merchant', 'Shop payments', 'Card payments', 'percent', 1.99, 1.99, 'always', 'Flat 1.99% on every payment.', {tax_extra:true}],
    ['merchant', 'Shop payments', 'UPI payments', 'percent', 0, 0, 'always', 'UPI payments are free.'],
    ['merchant', 'Shop payments', 'Same-day payout', 'percent', 0.25, 0.25, 'always', 'Same-day payout: 0.25% extra.', {condition:'only if you want the money the same day', tax_extra:true}],
    ['card', 'Credit card', 'Yearly fee', 'fixed', 499, 499, 'yearly', 'Annual membership: ₹499.', {currency:'INR', tax_extra:true}]
  ],
  [
    ['loan', 'Personal loan', 'Interest', 'percent_per_year', 24, 24, 'always', 'Fixed interest of 24% a year on the balance.'],
    ['loan', 'Personal loan', 'Processing fee', 'percent', 1, 1, 'always', 'Processing fee: 1% of the loan amount.', {tax_extra:true}],
    ['loan', 'Personal loan', 'Early repayment', 'percent', 3, 3, 'early_repayment', 'Closing the loan early costs 3% of the outstanding amount.', {tax_extra:true}],
    ['merchant', 'Shop payments', 'Card payments', 'percent', 1.75, 1.75, 'always', 'We charge 1.75% per successful payment.', {tax_extra:true}],
    ['merchant', 'Shop payments', 'Card machine', 'fixed', 299, 299, 'monthly', 'Card machine rental of ₹299 per month.', {currency:'INR', tax_extra:true}]
  ],
  [
    ['loan', 'Personal loan', 'Processing fee', 'percent', null, 5, 'always', 'Processing charges of up to 5% may apply.', {tax_extra:true}],
    ['merchant', 'Shop payments', 'Fee for each payment', 'fixed', 3, 3, 'always', '₹3 for each payment, whatever its size.', {currency:'INR'}],
    ['card', 'Credit card', 'Joining fee', 'fixed', 999, 999, 'always', 'One-time joining fee ₹999.', {currency:'INR', tax_extra:true}],
    ['card', 'Credit card', 'Cash withdrawal', 'percent', 2.5, 2.5, 'optional', 'Cash withdrawals are charged at 2.5%.', {tax_extra:true}]
  ]
]

// [claim, quote, verdict, supporting, against, reviews: [stars, text, agrees, days ago]]
const PROMISES = [
  ['Help at any hour', 'Real people, ready to help 24/7.', 'broken', 2, 11, [
    [1, 'Waited two days for a reply about a failed payment.', false, 3],
    [2, 'The chat only answers in office hours.', false, 9],
    [5, 'Support called me back the same evening.', true, 15]]],
  ['Set up in minutes', 'Be up and running in five minutes.', 'kept', 9, 1, [
    [5, 'Signed up and was using it before my tea got cold.', true, 5],
    [4, 'Easy start. The bank link took one try.', true, 12]]],
  ['No hidden charges', 'What you see is what you pay.', 'mixed', 4, 5, [
    [2, 'Found a fee on my statement I had not seen before.', false, 6],
    [4, 'Bill matched the price page.', true, 20]]],
  ['Works offline', 'Keep going without a connection.', 'not_enough_reviews', 1, 0, [
    [4, 'Handy on the train without signal.', true, 31]]]
]

/** companies() returns the current list; the first three have fees, the first has checked promises. */
export function createFeatures(companies) {
  const feeState = {}, promiseState = {}
  const position = id => companies().findIndex(c => c.id === id)
  const known = new Map(companies().slice(0, 3).map((c, i) => [c.id, i]))
  const page = c => c.website.replace(/\/$/, '') + '/fees'
  const base = c => ({competitor_id:c.id, company_name:c.company_name, is_own_company:Boolean(c.is_own_company)})
  const ownFirst = () => [...companies()].sort((a, b) => Boolean(b.is_own_company) - Boolean(a.is_own_company))
  const all = items => ({items, total:items.length})

  function fees(c) {
    const state = feeState[c.id] ?? (known.has(c.id) ? {read_at:ago(1), rows:known.get(c.id)} : {read_at:null})
    const rows = state.rows === undefined ? [] : FEES[state.rows % FEES.length]
    return {...base(c), read_at:state.read_at, status:state.status ?? 'idle', error:null,
      pages:state.read_at ? [{url:page(c), label:'Fees and charges', read:true, shortened:false}] : [],
      left_out:state.rows === 1 ? 1 : 0,
      fees:rows.map(([use, product, name, charge, low, high, when, quote, extra], i) => ({
        id:`${c.id}-fee-${i}`, use, name, charge, low, high, when, quote, product, condition:null,
        minimum:null, maximum:null, currency:null, tax_extra:null, source_url:page(c), ...extra}))}
  }

  function promises(c) {
    const state = promiseState[c.id] ?? (known.get(c.id) === 0
      ? {checked_at:ago(1), app_store_url:'https://apps.apple.com/in/app/id000000001'} : {})
    const done = Boolean(state.checked_at)
    return {...base(c), app_store_url:state.app_store_url ?? null, checked_at:state.checked_at ?? null,
      status:state.status ?? 'idle', error:null, app_name:done ? c.company_name : null, rating:done ? 3.8 : null, reviews_read:done ? 50 : 0,
      reviews_from:done ? ago(41) : null, reviews_to:done ? ago(1) : null,
      promises:done ? PROMISES.map(([claim, quote, verdict, supporting, against, reviews], i) => ({
        id:`${c.id}-promise-${i}`, claim, quote, verdict, supporting, against, source_url:c.website,
        reviews:reviews.map(([stars, text, agrees, days], n) => ({id:`${i}-${n}`, stars, text, agrees, date:ago(days)}))})) : []}
  }

  const run = (states, id, finished) => {
    states[id] = {...states[id], status:'running'}
    setTimeout(() => { states[id] = {...states[id], ...finished, status:'idle'} }, 4000)
    return {status:'running'}
  }
  return {
    fees:() => all(ownFirst().map(fees)),
    readFees:id => run(feeState, id, {read_at:ago(0), rows:known.get(id) ?? position(id)}),
    hasFeePage:id => companies().find(c => c.id === id).watched_pages.some(({kind}) => FEE_PAGES.includes(kind)),
    promises:() => all(ownFirst().map(promises)),
    checkPromises:(id, link) => run(promiseState, id, {
      checked_at:ago(0), app_store_url:link ?? promiseState[id]?.app_store_url ?? null})
  }
}
