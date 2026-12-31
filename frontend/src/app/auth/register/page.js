'use client'

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import Link from 'next/link'
import { useForm } from 'react-hook-form'
import toast from 'react-hot-toast'
import { useAuth } from '@/contexts/AuthContext'
import { COMPANY_LIMIT, EMAIL_PATTERN, NAME_LIMIT, PASSWORD_HINT, PASSWORD_RULES } from '@/utils/constants'
import Button from '@/components/ui/Button'
import InputField from '@/components/forms/InputField'
import ConfirmEmailNotice from '@/components/auth/ConfirmEmailNotice'

export default function RegisterPage() {
  const router = useRouter()
  const { register: authRegister } = useAuth()
  const [isLoading, setIsLoading] = useState(false)
  const [unconfirmed, setUnconfirmed] = useState(null)

  const {
    register,
    handleSubmit,
    watch,
    formState: { errors },
  } = useForm({
    defaultValues: {
      first_name: '',
      last_name: '',
      email: '',
      company: '',
      password: '',
      confirmPassword: ''
    }
  })

  const password = watch('password')

  const onSubmit = async (data) => {
    setIsLoading(true)
    
    try {
      const registerData = {
        email: data.email,
        password: data.password,
        first_name: data.first_name.trim(),
        last_name: data.last_name.trim(),
        company: data.company.trim() || undefined,
      }
      
      const result = await authRegister(registerData)
      
      if (result.success && result.data.confirm_email) {
        setUnconfirmed(data.email)
      } else if (result.success) {
        toast.success('Account created. You can sign in now.')
        router.push('/auth/login')
      } else {
        toast.error(result.error || 'Registration failed')
      }
    } catch (error) {
      toast.error('An unexpected error occurred')
    } finally {
      setIsLoading(false)
    }
  }

  if (unconfirmed) return <ConfirmEmailNotice email={unconfirmed} />

  return (
    <>
      <h1 className="text-3xl">Create an account</h1>
      <p className="mt-2 text-muted">
        Already have one?{' '}
        <Link href="/auth/login" className="link text-ink">
          Sign in
        </Link>
      </p>

      <form onSubmit={handleSubmit(onSubmit)} className="mt-9 space-y-5" noValidate>
        <div className="grid gap-5 sm:grid-cols-2 sm:items-start">
          <InputField
            label="First name"
            autoComplete="given-name"
            error={errors.first_name?.message}
            {...register('first_name', {
              required: 'First name is required',
              minLength: { value: 2, message: 'Use at least 2 characters' },
              maxLength: NAME_LIMIT,
            })}
          />
          <InputField
            label="Last name"
            autoComplete="family-name"
            error={errors.last_name?.message}
            {...register('last_name', {
              required: 'Last name is required',
              minLength: { value: 2, message: 'Use at least 2 characters' },
              maxLength: NAME_LIMIT,
            })}
          />
        </div>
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
          label="Company"
          autoComplete="organization"
          required={false}
          error={errors.company?.message}
          {...register('company', { maxLength: COMPANY_LIMIT })}
        />
        <InputField
          label="Password"
          type="password"
          autoComplete="new-password"
          hint={PASSWORD_HINT}
          error={errors.password?.message}
          {...register('password', {
            required: 'Password is required',
            ...PASSWORD_RULES,
          })}
        />
        <InputField
          label="Confirm password"
          type="password"
          autoComplete="new-password"
          error={errors.confirmPassword?.message}
          {...register('confirmPassword', {
            required: 'Please confirm your password',
            validate: (value) => value === password || 'Passwords do not match',
          })}
        />

        <div className="text-sm">
          <div className="flex items-start gap-3">
            <input
              id="acceptTerms"
              type="checkbox"
              aria-invalid={Boolean(errors.acceptTerms)}
              className="mt-0.5 h-4 w-4 shrink-0 accent-ink"
              {...register('acceptTerms', {
                required: 'You must accept the terms to continue',
              })}
            />
            <label htmlFor="acceptTerms">
              I agree to the{' '}
              <Link href="/terms" target="_blank" className="link">Terms of Service</Link> and{' '}
              <Link href="/privacy" target="_blank" className="link">Privacy Policy</Link>
            </label>
          </div>
          {errors.acceptTerms && (
            <p className="mt-1.5 text-danger">{errors.acceptTerms.message}</p>
          )}
        </div>

        <Button type="submit" loading={isLoading} className="w-full">
          Create account
        </Button>
      </form>
    </>
  )
}
