'use client'

import { useEffect } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import AppPreview from '@/components/landing/AppPreview'
import PageStack from '@/components/landing/PageStack'
import TryIt from '@/components/landing/TryIt'
import Wordmark from '@/components/layout/Wordmark'
import LinePattern from '@/components/pattern/LinePattern'
import Reveal from '@/components/ui/Reveal'
import ThemeToggle from '@/components/ui/ThemeToggle'
import { useAuth } from '@/contexts/AuthContext'
import { APP_NAME } from '@/utils/constants'

const PRIMARY_LINK =
  'inline-flex min-h-12 items-center rounded-[3px] bg-ink px-6 font-medium text-paper hover:bg-ink/85'

// Header links, in the order the sections appear on the page.
const SECTIONS = [
  ['try-it', 'Try it'],
  ['features', 'Features'],
  ['how-it-works', 'How it works'],
]

const FEATURES = [
  {
    title: 'Homepages and pricing pages',
    description:
      'Each check saves a copy of both pages. You can open any past copy and read what it said that day.',
  },
  {
    title: 'What was added, what was removed',
    description:
      'Changes are listed with the wording that moved, sorted into categories such as pricing, features or hiring, and rated by impact.',
  },
  {
    title: 'Reports you can hand over',
    description:
      'Generate a written analysis of a competitor, covering strengths, weaknesses, pricing and position. Read it on screen or download the PDF.',
  },
]

const STEPS = [
  ['Add a company', 'A name and a web address are enough.'],
  ['Leave it running', 'Active competitors are checked every day. You can also run a check yourself.'],
  ['Read what moved', 'Filter the list by category or impact, or follow one company over time.'],
]

export default function HomePage() {
  const router = useRouter()
  const { isAuthenticated, loading } = useAuth()

  useEffect(() => {
    if (!loading && isAuthenticated) router.replace('/dashboard')
  }, [isAuthenticated, loading, router])

  if (loading || isAuthenticated) {
    return <div className="min-h-screen" aria-label="Loading" />
  }

  return (
    <>
      <header className="sticky top-0 z-30 border-b border-line bg-paper">
        <div className="mx-auto flex h-16 max-w-[1240px] items-center gap-4 px-5 md:gap-10 sm:px-8">
          <Wordmark />
          <nav className="hidden items-center gap-7 whitespace-nowrap md:flex" aria-label="Main">
            {SECTIONS.map(([id, label]) => (
              <a key={id} href={`#${id}`} className="text-muted hover:text-ink">{label}</a>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-2 whitespace-nowrap sm:gap-4">
            <ThemeToggle />
            <Link href="/auth/login" className="font-medium hover:underline hover:underline-offset-4">Sign in</Link>
          </div>
        </div>
      </header>

      <main>
        <section className="relative lg:min-h-[calc(100svh-4rem)]">
          <div className="mx-auto flex max-w-[1240px] flex-col justify-center px-5 pb-14 pt-14 sm:px-8 lg:min-h-[calc(100svh-4rem)] lg:pb-20">
            <div className="lg:w-[46%]">
              <h1 className="text-[clamp(2.5rem,4.9vw,4.25rem)] font-bold leading-[1.04] tracking-[-0.02em]">
                Know when a competitor changes their pricing page
              </h1>
              <p className="mt-6 max-w-lg text-lg leading-relaxed text-muted">
                {APP_NAME} checks your competitors&apos; websites every day and shows you the words
                and prices that changed.
              </p>
              <div className="mt-9 flex flex-wrap items-center gap-x-7 gap-y-4">
                <Link href="/auth/register" className={PRIMARY_LINK}>Create an account</Link>
                <a href="#try-it" className="link">Try it on a sample page</a>
              </div>
            </div>
          </div>
          <div className="relative h-[520px] overflow-hidden bg-panel lg:absolute lg:inset-y-0 lg:left-1/2 lg:right-0 lg:h-auto">
            <LinePattern />
            <PageStack className="relative h-full" />
          </div>
        </section>

        <section id="try-it" className="mx-auto max-w-[1240px] scroll-mt-16 px-5 py-20 sm:px-8">
          <Reveal>
            <h2 className="text-3xl sm:text-4xl">Edit the page. See what gets flagged.</h2>
            <p className="mb-10 mt-4 max-w-prose text-[17px] leading-relaxed text-muted">
              This is a sample pricing page. Change it like a competitor would, and the entry you
              would get appears beside it.
            </p>
            <TryIt />
          </Reveal>
        </section>

        <section className="bg-panel">
          <div className="mx-auto max-w-[1240px] px-5 py-20 sm:px-8">
            <Reveal>
              <h2 className="mb-8 text-3xl sm:text-4xl">Inside the app</h2>
              <AppPreview />
            </Reveal>
          </div>
        </section>

        <section id="features" className="mx-auto max-w-[1240px] scroll-mt-16 px-5 py-20 sm:px-8">
          <h2 className="max-w-xl text-3xl sm:text-4xl">What it keeps track of</h2>
          <dl className="mt-12">
            {FEATURES.map(({ title, description }) => (
              <Reveal key={title}>
                <div className="group grid gap-x-16 gap-y-2 border-t border-edge py-7 md:grid-cols-2">
                  <dt className="text-xl font-semibold">
                    <span className="pen">{title}</span>
                  </dt>
                  <dd className="max-w-prose text-[17px] leading-relaxed">{description}</dd>
                </div>
              </Reveal>
            ))}
          </dl>
        </section>

        <section id="how-it-works" className="relative scroll-mt-16 bg-panel">
          <LinePattern />
          <div className="relative mx-auto max-w-[1240px] px-5 py-20 sm:px-8">
            <div className="bg-paper px-6 py-10 sm:px-10 sm:py-12">
              <h2 className="text-3xl sm:text-4xl">How it works</h2>
              <ol className="mt-10 grid gap-x-12 gap-y-8 md:grid-cols-3">
                {STEPS.map(([title, description]) => (
                  <li key={title} className="border-t-2 border-ink pt-4">
                    <h3 className="text-xl">{title}</h3>
                    <p className="mt-2 text-[17px] leading-relaxed text-muted">{description}</p>
                  </li>
                ))}
              </ol>
              <Link href="/auth/register" className={`${PRIMARY_LINK} mt-12`}>Create an account</Link>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-[1240px] justify-between gap-4 px-5 py-7 text-sm sm:px-8">
          <span>{APP_NAME}</span>
          <Link href="/auth/login" className="link">Sign in</Link>
        </div>
      </footer>
    </>
  )
}
