import Link from 'next/link'
import Wordmark from '@/components/layout/Wordmark'

export default function NotFound() {
  return (
    <main className="mx-auto min-h-screen max-w-2xl px-5 py-8">
      <Wordmark />
      <h1 className="mt-24 text-4xl">
        This page has been <span className="line-through">moved</span> or never existed.
      </h1>
      <p className="mt-4 text-muted">Check the address, or start again from the home page.</p>
      <Link href="/" className="link mt-8 inline-block">
        Go to the home page
      </Link>
    </main>
  )
}
