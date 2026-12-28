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

export default function RegisterPage() {
  const router = useRouter()
  const { register: authRegister } = useAuth()
  const [isLoading, setIsLoading] = useState(false)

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
      // The API currently stores email and password only. Keep the additional
      // onboarding fields local until the user model supports them.
      const registerData = { email: data.email, password: data.password }
      
      const result = await authRegister(registerData)
      
      if (result.success) {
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
            })}
          />
          <InputField
            label="Last name"
            autoComplete="family-name"
            error={errors.last_name?.message}
            {...register('last_name', {
              required: 'Last name is required',
              minLength: { value: 2, message: 'Use at least 2 characters' },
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
          {...register('company')}
        />
        <InputField
          label="Password"
          type="password"
          autoComplete="new-password"
          hint="At least 8 characters, with upper and lower case letters and a number."
          error={errors.password?.message}
          {...register('password', {
            required: 'Password is required',
            minLength: { value: 8, message: 'Password must be at least 8 characters' },
            pattern: {
              value: /^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)/,
              message: 'Include an upper case letter, a lower case letter and a number',
            },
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
              <Link href="/terms" className="link">Terms of Service</Link> and{' '}
              <Link href="/privacy" className="link">Privacy Policy</Link>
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
