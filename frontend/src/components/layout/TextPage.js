import Link from 'next/link'
import Wordmark from './Wordmark'
import ThemeToggle from '@/components/ui/ThemeToggle'
import { SUPPORT_EMAIL } from '@/utils/constants'

/** A public page of plain text. sections: [[heading, paragraph]] */
export default function TextPage({ title, intro, sections, isDraft = false }) {
  return (
    <div className="mx-auto min-h-screen max-w-3xl px-5 py-6 sm:px-8">
      <header className="flex items-center justify-between gap-4">
        <Wordmark />
        <ThemeToggle />
      </header>
      <main className="pb-20 pt-14">
        <h1 className="text-[32px] sm:text-[40px]">{title}</h1>
        <p className="mt-4 max-w-prose text-lg text-muted">{intro}</p>
        {isDraft && (
          <p className="mt-6 max-w-prose rounded-control bg-panel px-4 py-3 text-sm">
            Draft. This text has not been reviewed yet.
          </p>
        )}
        {sections.map(([heading, text]) => (
          <section key={heading} className="mt-9">
            <h2 className="text-xl">{heading}</h2>
            <p className="mt-2 max-w-prose leading-relaxed">{text}</p>
          </section>
        ))}
        {SUPPORT_EMAIL && (
          <p className="mt-9">
            Questions? Write to <a href={`mailto:${SUPPORT_EMAIL}`} className="link">{SUPPORT_EMAIL}</a>.
          </p>
        )}
        <Link href="/" className="link mt-10 inline-block">
          Go to the home page
        </Link>
      </main>
    </div>
  )
}
