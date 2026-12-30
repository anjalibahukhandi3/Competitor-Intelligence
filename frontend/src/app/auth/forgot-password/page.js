'use client'

import { useState } from 'react'
import Link from 'next/link'
import { useForm } from 'react-hook-form'
import InputField from '@/components/forms/InputField'
import Button from '@/components/ui/Button'
import { authApi } from '@/services/api'
import { EMAIL_PATTERN } from '@/utils/constants'
import { getErrorMessage } from '@/utils/helpers'

export default function ForgotPasswordPage() {
  const [sentTo, setSentTo] = useState(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm({ defaultValues: { email: '' } })

  const send = async ({ email }) => {
    try {
      await authApi.requestPasswordReset(email)
      setSentTo(email)
    } catch (err) {
      setError('email', { message: getErrorMessage(err, 'The email could not be sent') })
    }
  }

  return (
    <>
      <h1 className="text-3xl">Forgot your password?</h1>
      {sentTo ? (
        <p role="status" className="mt-4">
          If there is an account for <strong>{sentTo}</strong>, an email with a link to set a new
          password is on its way. Check your spam folder if it does not arrive.
        </p>
      ) : (
        <>
          <p className="mt-2 text-muted">Enter your email address to get a link for setting a new one.</p>
          <form onSubmit={handleSubmit(send)} className="mt-8 space-y-5" noValidate>
            <InputField
              label="Email address"
              type="email"
              autoComplete="email"
              error={errors.email?.message}
              {...register('email', {
                required: 'Email is required',
                pattern: { value: EMAIL_PATTERN, message: 'Enter a valid email address' },
              })}
            />
            <Button type="submit" loading={isSubmitting} className="w-full">
              Send the link
            </Button>
          </form>
        </>
      )}
      <Link href="/auth/login" className="link mt-8 inline-block">
        Back to sign in
      </Link>
    </>
  )
}
