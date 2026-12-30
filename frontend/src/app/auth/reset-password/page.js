'use client'

import { Suspense, useState } from 'react'
import Link from 'next/link'
import { useRouter, useSearchParams } from 'next/navigation'
import { useForm } from 'react-hook-form'
import toast from 'react-hot-toast'
import NewPasswordFields from '@/components/forms/NewPasswordFields'
import Button from '@/components/ui/Button'
import { authApi } from '@/services/api'
import { getErrorMessage } from '@/utils/helpers'

/** Opened from the link in the password email, with ?token= */
export default function ResetPasswordPage() {
  // useSearchParams needs a Suspense boundary for the page to prerender.
  return (
    <Suspense>
      <ResetPassword />
    </Suspense>
  )
}

function ResetPassword() {
  const router = useRouter()
  const token = useSearchParams().get('token')
  const [error, setError] = useState(token ? null : 'This link is incomplete.')
  const form = useForm({ defaultValues: { password: '', confirm: '' } })

  const save = async ({ password }) => {
    setError(null)
    try {
      await authApi.resetPassword(token, password)
      toast.success('Password changed. You can sign in now.')
      router.push('/auth/login')
    } catch (err) {
      setError(getErrorMessage(err, 'The password could not be changed.'))
    }
  }

  return (
    <>
      <h1 className="text-3xl">Set a new password</h1>
      {error && (
        <p role="alert" className="mt-4 text-danger">
          {error}{' '}
          <Link href="/auth/forgot-password" className="link">
            Get a new link
          </Link>
        </p>
      )}
      {token && (
        <form onSubmit={form.handleSubmit(save)} className="mt-8 space-y-5" noValidate>
          <NewPasswordFields form={form} />
          <Button type="submit" loading={form.formState.isSubmitting} className="w-full">
            Save new password
          </Button>
        </form>
      )}
      <Link href="/auth/login" className="link mt-8 inline-block">
        Back to sign in
      </Link>
    </>
  )
}
