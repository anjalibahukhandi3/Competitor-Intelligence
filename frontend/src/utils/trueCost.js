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
  const share = (inputs.amount * value) / 100
  return Math.min(Math.max(share, fee.minimum ?? 0), fee.maximum ?? Infinity)
}

/**
 * Adds up one company's fees for one use.
 *
 * `low` and `high` differ when the company gives a range or only "up to".
 * `extras` are fees that depend on something the visitor didn't say, such as
 * paying late. GST is added to Indian fees published without it. `lacksInterest` marks a loan total that is only a minimum.
 */
export function trueCost(fees, use, inputs) {
  const relevant = fees.filter((fee) => fee.use === use)
  const currency = relevant.find((fee) => fee.currency)?.currency ?? 'INR'
  const lines = []
  const extras = []

  for (const fee of relevant) {
    const isCounted =
      timesDue(fee, use, inputs) > 0 &&
      (fee.low !== null || fee.high !== null) &&
      // A card has no amount to take a percentage of, and interest needs a loan.
      (fee.charge === 'fixed' || (isInterest(fee) ? use === 'loan' : use !== 'card'))
    if (!isCounted) {
      extras.push(fee)
      continue
    }
    const tax = fee.tax_extra && currency === 'INR' ? 1 + GST : 1
    lines.push({
      fee,
      hasTax: tax > 1,
      low: charge(fee, fee.low ?? 0, use, inputs) * tax,
      high: charge(fee, fee.high ?? fee.low, use, inputs) * tax,
    })
  }

  const sum = (key) => lines.reduce((total, line) => total + line[key], 0)
  return {
    lines,
    extras,
    currency,
    low: sum('low'),
    high: sum('high'),
    lacksInterest: use === 'loan' && lines.length > 0 && !lines.some(({ fee }) => isInterest(fee)),
  }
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
  const figure =
    low === null ? `up to ${show(high)}` : high === null || low === high ? show(low) : `${unit ? low + '%' : show(low)} to ${show(high)}`
  return [
    figure,
    minimum ? `at least ${formatMoney(minimum, currency ?? undefined)}` : '',
    maximum ? `at most ${formatMoney(maximum, currency ?? undefined)}` : '',
    tax_extra ? 'plus GST' : '',
  ]
    .filter(Boolean)
    .join(', ')
}
