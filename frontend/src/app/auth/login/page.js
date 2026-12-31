'use client'

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import Link from 'next/link'
import { useForm } from 'react-hook-form'
import toast from 'react-hot-toast'
import { useAuth } from '@/contexts/AuthContext'
import { EMAIL_PATTERN } from '@/utils/constants'
import Button from '@/components/ui/Button'
import InputField from '@/components/forms/InputField'
import ConfirmEmailNotice from '@/components/auth/ConfirmEmailNotice'

export default function LoginPage() {
  const router = useRouter()
  const { login } = useAuth()
  const [isLoading, setIsLoading] = useState(false)
  const [unconfirmed, setUnconfirmed] = useState(null)

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm({
    defaultValues: { email: '', password: '' },
  })

  const onSubmit = async (data) => {
    setIsLoading(true)

    try {
      const result = await login(data)

      if (result.success) {
        router.push('/dashboard')
      } else if (result.code === 'email_not_verified') {
        setUnconfirmed(data.email)
      } else {
        toast.error(result.error || 'Login failed')
      }
    } catch (error) {
      toast.error('An unexpected error occurred')
    } finally {
      setIsLoading(false)
    }
  }

  if (unconfirmed) {
    return <ConfirmEmailNotice email={unconfirmed} onBack={() => setUnconfirmed(null)} />
  }

  return (
    <>
      <h1 className="text-3xl">Sign in</h1>
      <p className="mt-2 text-muted">
        New here?{' '}
        <Link href="/auth/register" className="link text-ink">
          Create an account
        </Link>
      </p>

      <form onSubmit={handleSubmit(onSubmit)} className="mt-9 space-y-5" noValidate>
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
        <InputField
          label="Password"
          type="password"
          autoComplete="current-password"
          error={errors.password?.message}
          {...register('password', {
            required: 'Password is required',
            minLength: { value: 6, message: 'Password must be at least 6 characters' },
          })}
        />
        <Button type="submit" loading={isLoading} className="w-full">
          Sign in
        </Button>
      </form>

      <Link href="/auth/forgot-password" className="link mt-6 inline-block text-sm">
        Forgot your password?
      </Link>
    </>
  )
}
