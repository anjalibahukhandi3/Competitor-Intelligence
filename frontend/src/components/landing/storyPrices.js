/**
 * The example prices behind the 3D story on the home page. Invented companies.
 * points: [months ago, amount], oldest first
 * turn:   the part of the story at which the last price takes effect
 */
export const COMPANIES = [
  { name: 'Fernhill', plan: 'Team', points: [[11, 25], [6, 29], [0, 39]], turn: 0.3 },
  { name: 'Orbit Desk', plan: 'Team', points: [[11, 42], [8, 45], [2, 49]] },
  { name: 'Tallyworks', plan: 'Team', points: [[11, 24], [4, 15]] },
  { name: 'Pinecart', plan: 'Basic', points: [[11, 12], [9, 19]] },
  { name: 'Ledgerly', plan: 'Pro', points: [[11, 60], [0, 52]], turn: 0.55 },
]

export const MONTHS = 12

export const amountIn = ({ points }, monthsAgo) => points.findLast(([month]) => month >= monthsAgo)[1]

/** What a company costs at a point of the story, and what it cost before. */
export function priceAt({ points, turn }, progress) {
  const [before, last] = points.slice(-2).map(([, amount]) => amount)
  return turn && progress < turn ? { amount: before, before } : { amount: last, before }
}
