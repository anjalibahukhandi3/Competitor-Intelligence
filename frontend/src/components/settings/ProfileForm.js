'use client'

import { useEffect } from 'react'
import { useForm } from 'react-hook-form'
import toast from 'react-hot-toast'
import InputField from '@/components/forms/InputField'
import Button from '@/components/ui/Button'
import ErrorComponent from '@/components/ui/ErrorComponent'
import Section from '@/components/ui/Section'
import SkeletonLoader from '@/components/ui/SkeletonLoader'
import { useLoad } from '@/hooks/useLoad'
import { authApi } from '@/services/api'
import { COMPANY_LIMIT, NAME_LIMIT } from '@/utils/constants'

const toForm = (profile) => ({
  first_name: profile?.first_name ?? '',
  last_name: profile?.last_name ?? '',
  company: profile?.company ?? '',
})

export default function ProfileForm() {
  const { data, error, loading, reload } = useLoad(authApi.getProfile)
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isDirty, isSubmitting },
  } = useForm({ defaultValues: toForm() })

  useEffect(() => {
    if (data) reset(toForm(data))
  }, [data, reset])

  const save = async (values) => {
    try {
      const { data: saved } = await authApi.updateProfile({
        first_name: values.first_name.trim(),
        last_name: values.last_name.trim(),
        company: values.company.trim(),
      })
      reset(toForm(saved))
      toast.success('Profile saved')
    } catch (err) {
      console.error('Failed to save profile:', err)
    }
  }

  if (loading && !data) return <SkeletonLoader count={2} height="76px" />
  if (error) return <ErrorComponent title="Your profile could not be loaded" message={error} onRetry={reload} />

  return (
    <Section title="Profile">
      <form onSubmit={handleSubmit(save)} className="space-y-5" noValidate>
        <div className="grid gap-5 sm:grid-cols-2 sm:items-start">
          <InputField
            label="First name"
            autoComplete="given-name"
            error={errors.first_name?.message}
            {...register('first_name', { required: 'First name is required', maxLength: NAME_LIMIT })}
          />
          <InputField
            label="Last name"
            autoComplete="family-name"
            error={errors.last_name?.message}
            {...register('last_name', { required: 'Last name is required', maxLength: NAME_LIMIT })}
          />
        </div>
        <InputField
          label="Company"
          autoComplete="organization"
          required={false}
          error={errors.company?.message}
          {...register('company', { maxLength: COMPANY_LIMIT })}
        />
        <Button type="submit" loading={isSubmitting} disabled={!isDirty}>
          Save profile
        </Button>
      </form>
    </Section>
  )
}
