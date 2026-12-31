'use client'

import { Suspense } from 'react'
import Link from 'next/link'
import { useRouter, useSearchParams } from 'next/navigation'
import { useForm } from 'react-hook-form'
import InputField from '@/components/forms/InputField'
import Button from '@/components/ui/Button'
import { useAuth } from '@/contexts/AuthContext'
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
  const router = useRouter()
  const { confirmEmail } = useAuth()
  const token = useSearchParams().get('token')
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm({ defaultValues: { password: '' } })

  const confirm = async ({ password }) => {
    try {
      await confirmEmail(token, password)
      router.push('/dashboard')
    } catch (err) {
      setError('password', { message: getErrorMessage(err, 'Your email address could not be confirmed') })
    }
  }

  return (
    <>
      <h1 className="text-3xl">Confirm your email</h1>
      {token ? (
        <>
          <p className="mt-2 text-muted">Enter the password you chose when you signed up.</p>
          <form onSubmit={handleSubmit(confirm)} className="mt-8 space-y-5" noValidate>
            <InputField
              label="Password"
              type="password"
              autoComplete="current-password"
              error={errors.password?.message}
              {...register('password', { required: 'Password is required' })}
            />
            <Button type="submit" loading={isSubmitting} className="w-full">
              Confirm and sign in
            </Button>
          </form>
          <p className="mt-8 text-sm text-muted">
            Not your account?{' '}
            <Link href="/auth/forgot-password" className="link">
              Set your own password
            </Link>{' '}
            to take it over, or close this page.
          </p>
        </>
      ) : (
        <p role="alert" className="mt-4 text-danger">
          This link is incomplete. Sign in with your password to get a new one.
        </p>
      )}
      <Link href="/auth/login" className="link mt-8 inline-block">
        Back to sign in
      </Link>
    </>
  )
}
