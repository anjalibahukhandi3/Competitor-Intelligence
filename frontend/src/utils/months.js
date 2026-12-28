/** The last `count` calendar months, oldest first, ending with this one. */
export function lastMonths(count) {
  const today = new Date()
  return Array.from({ length: count }, (_, index) => {
    const start = new Date(today.getFullYear(), today.getMonth() - (count - 1 - index), 1)
    return {
      key: `${start.getFullYear()}-${start.getMonth()}`,
      short: start.toLocaleDateString('en-US', { month: 'short' }),
      full: start.toLocaleDateString('en-US', { month: 'long', year: 'numeric' }),
    }
  })
}

/** Matches the `key` of the month a date falls in. */
export function monthKey(value) {
  const date = new Date(value)
  return `${date.getFullYear()}-${date.getMonth()}`
}
