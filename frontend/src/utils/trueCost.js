/** Works out what a customer pays from the separate fees a company publishes. */

/** GST on financial services in India, added when a company says its fee is without it. */
const GST = 0.18

/** What people pay for. `inputs` are the amounts a visitor can change. */
export const USES = [
  {
    id: 'loan',
    label: 'Borrow',
    question: 'What does a loan cost on top of the money borrowed?',
    period: 'in total',
    inputs: {
      amount: { label: 'Amount borrowed', min: 1000, max: 200000, step: 1000, start: 10000 },
      months: { label: 'Months to repay', min: 1, max: 36, step: 1, start: 3 },
    },
  },
  {
    id: 'merchant',
    label: 'Take payments',
    question: 'What does a shop pay to accept payments?',
    period: 'a month',
    inputs: {
      amount: { label: 'Sales in a month', min: 5000, max: 1000000, step: 5000, start: 100000 },
      payment: { label: 'Average payment', min: 50, max: 5000, step: 50, start: 500 },
    },
  },
  {
    id: 'card',
    label: 'Hold a card',
    question: 'What does a card cost in the first year?',
    period: 'in the first year',
    inputs: {},
  },
  {
    id: 'transfer',
    label: 'Move money',
    question: 'What does one transfer cost?',
    period: 'per transfer',
    inputs: { amount: { label: 'Amount moved', min: 100, max: 100000, step: 100, start: 5000 } },
  },
]

const YEARLY_RATES = { percent_per_month: 12, percent_per_year: 1 }
const isInterest = ({ charge }) => charge in YEARLY_RATES

/** Interest on a loan repaid in equal monthly instalments. */
function loanInterest(amount, months, yearlyPercent) {
  const rate = yearlyPercent / 100 / 12
  if (!rate) return 0
  const instalment = (amount * rate) / (1 - (1 + rate) ** -months)
  return instalment * months - amount
}

/** How often a fee falls due in the period that is shown, or 0 if only in special cases. */
function timesDue({ when }, use, { amount, months, payment }) {
  if (use === 'loan') return { always: 1, monthly: months, yearly: Math.ceil(months / 12) }[when] ?? 0
  if (use === 'merchant') return { always: amount / payment, monthly: 1, yearly: 1 / 12 }[when] ?? 0
  if (use === 'card') return { always: 1, monthly: 12, yearly: 1 }[when] ?? 0
  return when === 'always' ? 1 : 0
}

function charge(fee, value, use, inputs) {
  if (isInterest(fee)) return loanInterest(inputs.amount, inputs.months, value * YEARLY_RATES[fee.charge])
  if (fee.charge === 'fixed') return value * timesDue(fee, use, inputs)
  // The least and the most a fee comes to hold for each payment, not for a month of sales.
  const payments = use === 'merchant' ? inputs.amount / inputs.payment : 1
  const share = (inputs.amount / payments) * (value / 100)
  return payments * Math.min(Math.max(share, fee.minimum ?? 0), fee.maximum ?? Infinity)
}

/** Whether a fee can be worked out from what the visitor entered. */
function isCountable(fee, use, inputs) {
  if (!timesDue(fee, use, inputs) || (fee.low === null && fee.high === null)) return false
  // A card has no amount to take a percentage of, and interest needs a loan.
  return fee.charge === 'fixed' || (isInterest(fee) ? use === 'loan' : use !== 'card')
}

/** Fees that replace each other, such as the rates for UPI and for cards, share a key. */
function alternativeKey(fee, use) {
  if (isInterest(fee)) return 'interest'
  if (use === 'merchant' && fee.when === 'always') return 'rate'
  return `${fee.when} ${fee.name.trim().toLowerCase()}`
}

/** Pairs of a key and its items, in the order the keys first appear. */
function groupBy(items, getKey) {
  const groups = new Map()
  for (const item of items) {
    const key = getKey(item)
    groups.set(key, [...(groups.get(key) ?? []), item])
  }
  return [...groups]
}

/** More totals than this for one product would bury the reader. */
const MAX_TOTALS = 6

/** Every way to take one fee from each group. */
const combinations = (groups) =>
  groups.reduce((sets, group) => sets.flatMap((set) => group.map((fee) => [...set, fee])), [[]])

/** Fees without a product name belong to the company's only product, when there is just one. */
function byProduct(fees) {
  const products = groupBy(fees, (fee) => fee.product.trim())
  const named = products.filter(([name]) => name)
  return named.length === 1 ? [[named[0][0], fees]] : products
}

/**
 * Totals for one use, one for each product a customer could pick. A product
 * with several rates, of which a customer pays only one, gives several totals.
 *
 * Fees with a condition, and rates with too many versions to list, are
 * `optional`: left out until their id is in `included`, because only the
 * visitor knows which of them apply.
 *
 * In each total `low` and `high` differ when the company gives a range or only
 * "up to", and `isMinimum` marks a "from" price. `extras`
 * are fees that can't be worked out here, such as paying late.
 * `lacksInterest` marks a loan total that is only its fees.
 */
export function trueCosts(fees, use, inputs, included = []) {
  return byProduct(fees.filter((fee) => fee.use === use)).flatMap(([product, own]) => {
    const countable = own.filter((fee) => isCountable(fee, use, inputs))
    const optional = countable.filter((fee) => fee.condition)
    const groups = []
    let totals = 1
    for (const [, group] of groupBy(countable.filter((fee) => !fee.condition), (fee) => alternativeKey(fee, use))) {
      if (totals * group.length > MAX_TOTALS) {
        optional.push(...group)
      } else {
        groups.push(group)
        totals *= group.length
      }
    }
    // What the visitor ticks comes on top of every total.
    groups.push(...optional.filter(({ id }) => included.includes(id)).map((fee) => [fee]))
    const currency = own.find((fee) => fee.currency)?.currency ?? 'INR'
    const shared = {
      product,
      currency,
      optional,
      extras: own.filter((fee) => !countable.includes(fee)),
    }

    return combinations(groups).map((set) => {
      const lines = set.map((fee) => {
        const tax = fee.tax_extra && currency === 'INR' ? 1 + GST : 1
        return {
          fee,
          hasTax: tax > 1,
          low: charge(fee, fee.low ?? 0, use, inputs) * tax,
          high: charge(fee, fee.high ?? fee.low, use, inputs) * tax,
        }
      })
      const sum = (key) => lines.reduce((total, line) => total + line[key], 0)
      return {
        ...shared,
        key: [product, ...set.map(({ id }) => id)].join('|'),
        variant: set
          .filter((fee) => groups.some((group) => group.length > 1 && group.includes(fee)))
          .map(({ name }) => name)
          .join(', '),
        lines,
        low: sum('low'),
        high: sum('high'),
        isMinimum: lines.some(({ fee }) => fee.high === null),
        lacksInterest: use === 'loan' && lines.length > 0 && !lines.some(({ fee }) => isInterest(fee)),
      }
    })
  })
}

export function formatMoney(amount, currency = 'INR') {
  return new Intl.NumberFormat(currency === 'INR' ? 'en-IN' : 'en-US', {
    style: 'currency',
    currency,
    maximumFractionDigits: amount > 0 && amount < 10 ? 2 : 0,
  }).format(amount)
}

export const formatRange = (low, high, currency) =>
  Math.round(low) === Math.round(high)
    ? formatMoney(high, currency)
    : `${formatMoney(low, currency)} to ${formatMoney(high, currency)}`

/** The fee as published, such as "2% to 6%, at least ₹99, plus GST". */
export function describeFee({ low, high, minimum, maximum, charge: kind, currency, tax_extra }) {
  const unit = { percent: '%', percent_per_month: '% a month', percent_per_year: '% a year' }[kind]
  const show = (value) => (unit ? `${value}${unit}` : formatMoney(value, currency ?? undefined))
  if (low === 0 && high === 0) return 'free'
  const figure =
    low === null ? `up to ${show(high)}` : high === null ? `from ${show(low)}` : low === high ? show(low) : `${unit ? low + '%' : show(low)} to ${show(high)}`
  return [
    figure,
    minimum ? `at least ${formatMoney(minimum, currency ?? undefined)}` : '',
    maximum ? `at most ${formatMoney(maximum, currency ?? undefined)}` : '',
    tax_extra ? 'plus GST' : '',
  ]
    .filter(Boolean)
    .join(', ')
}
