'use client'

import { useEffect } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import AppPreview from '@/components/landing/AppPreview'
import Features from '@/components/landing/Features'
import PriceStory from '@/components/landing/PriceStory'
import ScrollStatement from '@/components/landing/ScrollStatement'
import TryIt from '@/components/landing/TryIt'
import Wordmark from '@/components/layout/Wordmark'
import Reveal from '@/components/ui/Reveal'
import ThemeToggle from '@/components/ui/ThemeToggle'
import { useAuth } from '@/contexts/AuthContext'
import { APP_NAME } from '@/utils/constants'

const HERO_LINK =
  'press inline-flex min-h-12 items-center rounded-control px-5 font-semibold'

// Header links, in the order the sections appear on the page.
const SECTIONS = [
  ['try-it', 'Try it'],
  ['features', 'Features'],
  ['how-it-works', 'How it works'],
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
      <header className="sticky top-3 z-30 px-3 sm:px-5">
        <div className="mx-auto flex h-16 max-w-[1400px] items-center gap-2 sm:gap-4 rounded-sheet bg-paper/95 backdrop-blur-xl pl-4 pr-2 shadow-lg shadow-mark-ink/10 md:gap-10 sm:pl-7 sm:pr-3">
          <Wordmark />
          <nav className="hidden items-center gap-1 whitespace-nowrap md:flex" aria-label="Main">
            {SECTIONS.map(([id, label]) => (
              <a key={id} href={`#${id}`} className="rounded-control px-3.5 py-2 font-semibold transition-colors hover:bg-panel">{label}</a>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-1 whitespace-nowrap">
            <ThemeToggle />
            <Link href="/auth/login" className="press rounded-control px-2 py-2 font-semibold hover:bg-panel sm:px-4">Sign in</Link>
          </div>
        </div>
      </header>

      <main className="overflow-x-clip">
        <PriceStory>
          <h1 className="max-w-[11em] text-[clamp(2.3rem,3.9vw,3.75rem)] leading-[1.06]">
            Know when competitors change their prices
          </h1>
          <p className="mt-5 max-w-md text-lg leading-relaxed text-white/90">
            {APP_NAME} checks their websites every day and shows you what changed.
          </p>
          <div className="mt-6 flex flex-wrap items-center gap-3 sm:mt-8">
            <Link href="/auth/register" className={`${HERO_LINK} bg-white text-key-deep hover:bg-white/90`}>Create an account</Link>
            <a href="#try-it" className={`${HERO_LINK} border border-white/40 hover:bg-white/10`}>Try it on a sample page</a>
          </div>
        </PriceStory>

        <ScrollStatement text="They rename a plan, drop the free tier, add ten dollars per seat. You hear about it from a customer who already left. Here you read it the next day." />

        <section id="try-it" className="mx-auto max-w-[1440px] scroll-mt-14 px-5 pb-24 sm:px-12 sm:pb-28">
          <Reveal>
            <h2 className="text-[30px] sm:text-[42px]">Edit the page. See what gets flagged.</h2>
            <p className="mb-10 mt-3 max-w-prose text-lg leading-relaxed text-muted">
              This is a sample pricing page. Change it like a competitor would, and the entry you
              would get appears beside it.
            </p>
            <TryIt />
          </Reveal>
        </section>

        <section className="border-y border-line bg-paper">
          <div className="mx-auto max-w-[1440px] px-5 py-24 sm:px-12 sm:py-28">
            <Reveal>
              <h2 className="mb-8 text-[30px] sm:text-[42px]">Inside the app</h2>
              <AppPreview />
            </Reveal>
          </div>
        </section>

        <section id="features" className="mx-auto max-w-[1440px] scroll-mt-14 px-5 py-24 sm:px-12 sm:py-28">
          <h2 className="max-w-xl text-[30px] sm:text-[42px]">What it keeps track of</h2>
          <Features />
        </section>

        <section id="how-it-works" className="mx-auto max-w-[1440px] scroll-mt-14 px-5 pb-24 sm:px-12 sm:pb-28">
          <h2 className="text-[30px] sm:text-[42px]">How it works</h2>
          <ol className="mt-10 grid gap-x-10 gap-y-8 md:grid-cols-3">
            {STEPS.map(([title, description], index) => (
              <li key={title} className="border-t-2 border-key pt-5">
                <h3 className="text-xl">{`${index + 1}. ${title}`}</h3>
                <p className="mt-2 leading-relaxed text-muted">{description}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className="px-3 sm:px-5">
          <div className="stage mx-auto flex max-w-[1400px] flex-col items-start gap-8 px-6 py-14 sm:px-14 sm:py-20">
            <h2 className="max-w-4xl text-[30px] leading-tight sm:text-5xl">Add your first competitor today</h2>
            <Link href="/auth/register" className={`${HERO_LINK} bg-white text-key-deep hover:bg-white/90`}>Create an account</Link>
          </div>
        </section>
      </main>

      <footer>
        <div className="mx-auto flex max-w-[1440px] justify-between gap-4 px-5 py-7 text-sm sm:px-12">
          <span>{APP_NAME}</span>
          <nav aria-label="Footer" className="flex flex-wrap gap-5">
            <Link href="/terms" className="link">Terms</Link>
            <Link href="/privacy" className="link">Privacy</Link>
            <Link href="/auth/login" className="link">Sign in</Link>
          </nav>
        </div>
      </footer>
    </>
  )
}
