import { formatDate } from '@/utils/helpers'

const REASONS = {
  blocked: 'the website turned our reader away',
  missing: 'there is no page at this address',
  address: 'the web address could not be found',
  service: 'our page reader was not available',
  unreadable: 'the page did not load properly',
}

/** Lists the watched pages that the latest check could not read, and why. */
export default function UnreadPages({ pages }) {
  return (
    <ul className="space-y-2 text-sm">
      {pages.map((page) => (
        <li key={page.url}>
          <a href={page.url} target="_blank" rel="noopener noreferrer" className="link">
            {page.label}
          </a>
          : {REASONS[page.reason] || REASONS.unreadable}. Not readable since {formatDate(page.since)}.
        </li>
      ))}
    </ul>
  )
}
