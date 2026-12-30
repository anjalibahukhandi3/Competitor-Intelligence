import Button from '@/components/ui/Button'
import { formatDate, pluralize, stripProtocol } from '@/utils/helpers'

const FEE_PAGES = ['fees', 'terms', 'pricing']

/** Where each company's fees come from, and how to read them. */
export default function CompanyPages({ companies, competitors, onRead, onChoosePages }) {
  return (
    <ul>
      {companies.map((company) => {
        const competitor = competitors.find(({ id }) => id === company.competitor_id)
        const pages = (competitor?.watched_pages ?? []).filter(({ kind }) => FEE_PAGES.includes(kind))
        const isRunning = company.status === 'running'
        const unread = company.pages.filter(({ read }) => read === false)
        return (
          <li key={company.competitor_id} className="row flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
            <div>
              <h3 className="text-base">{company.company_name}</h3>
              <p className={`mt-0.5 text-sm ${company.status === 'failed' ? 'text-danger' : 'text-muted'}`}>
                {isRunning
                  ? 'Reading the pages. This takes about a minute.'
                  : company.status === 'failed'
                    ? company.error || 'The pages could not be read'
                    : company.read_at
                      ? `${pluralize(company.fees.length, 'fee')} found on ${formatDate(company.read_at)}`
                      : 'Not read yet'}
                {!isRunning && `. ${pages.length ? `${pluralize(pages.length, 'page')} chosen` : 'No page with fees chosen'}`}
              </p>
              {!isRunning && unread.length > 0 && (
                <p className="mt-0.5 text-sm text-danger">
                  Could not be opened: {unread.map(({ url }) => stripProtocol(url)).join(', ')}
                </p>
              )}
              {!isRunning && company.pages.some(({ shortened }) => shortened) && (
                <p className="mt-0.5 text-sm text-muted">Only the first part of a long page was read.</p>
              )}
              {!isRunning && company.left_out > 0 && (
                <p className="mt-0.5 text-sm text-muted">
                  {pluralize(company.left_out, 'possible fee')} left out, because the page text did not confirm the figures.
                </p>
              )}
            </div>
            <div className="flex gap-2">
              <Button variant="secondary" size="sm" disabled={!competitor} onClick={() => onChoosePages(competitor)}>
                Choose pages
              </Button>
              <Button
                size="sm"
                loading={isRunning}
                disabled={!pages.length}
                aria-label={`Read fees of ${company.company_name}`}
                onClick={() => onRead(company)}
              >
                {company.read_at ? 'Read again' : 'Read fees'}
              </Button>
            </div>
          </li>
        )
      })}
    </ul>
  )
}
