'use client'

import { Suspense, useState } from 'react'
import Link from 'next/link'
import { useSearchParams } from 'next/navigation'
import Button from '@/components/ui/Button'
import { authApi } from '@/services/api'
import { getErrorMessage } from '@/utils/helpers'

/** Opened from the link in the confirmation email, with ?token= */
export default function VerifyEmailPage() {
  // useSearchParams needs a Suspense boundary for the page to prerender.
  return (
    <Suspense>
      <VerifyEmail />
    </Suspense>
  )
}

function VerifyEmail() {
  const token = useSearchParams().get('token')
  const [state, setState] = useState('waiting')
  const [error, setError] = useState(token ? null : 'This link is incomplete.')

  // On a click, because mail programs open links to check them.
  const confirm = async () => {
    setState('sending')
    setError(null)
    try {
      await authApi.verifyEmail(token)
      setState('confirmed')
    } catch (err) {
      setError(getErrorMessage(err, 'Your email address could not be confirmed.'))
      setState('waiting')
    }
  }

  if (state === 'confirmed') {
    return (
      <>
        <h1 className="text-3xl">Email confirmed</h1>
        <p role="status" className="mt-4">Your account is ready. You can sign in now.</p>
        <Link href="/auth/login" className="link mt-8 inline-block">
          Go to sign in
        </Link>
      </>
    )
  }

  return (
    <>
      <h1 className="text-3xl">Confirm your email</h1>
      {error ? (
        <p role="alert" className="mt-4 text-danger">
          {error} Sign in with your password to get a new one.
        </p>
      ) : (
        <p className="mt-4">One click, and your account is ready to use.</p>
      )}
      {token && (
        <Button onClick={confirm} loading={state === 'sending'} className="mt-8 w-full">
          Confirm my email
        </Button>
      )}
      <Link href="/auth/login" className="link mt-8 inline-block">
        Back to sign in
      </Link>
    </>
  )
}
