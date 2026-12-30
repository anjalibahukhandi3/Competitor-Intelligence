'use client'

import { useForm } from 'react-hook-form'
import toast from 'react-hot-toast'
import InputField from '@/components/forms/InputField'
import NewPasswordFields from '@/components/forms/NewPasswordFields'
import Button from '@/components/ui/Button'
import Section from '@/components/ui/Section'
import { authApi } from '@/services/api'
import { getErrorMessage } from '@/utils/helpers'

export default function PasswordForm() {
  const form = useForm({ defaultValues: { current: '', password: '', confirm: '' } })
  const {
    register,
    handleSubmit,
    reset,
    setError,
    formState: { errors, isSubmitting },
  } = form

  const save = async ({ current, password }) => {
    try {
      await authApi.changePassword(current, password)
      reset()
      toast.success('Password changed')
    } catch (err) {
      setError('current', { message: getErrorMessage(err, 'The password could not be changed') })
    }
  }

  return (
    <Section title="Password" className="mt-5">
      <form onSubmit={handleSubmit(save)} className="space-y-5" noValidate>
        <InputField
          label="Current password"
          type="password"
          autoComplete="current-password"
          error={errors.current?.message}
          {...register('current', { required: 'Enter your current password' })}
        />
        <NewPasswordFields form={form} />
        <Button type="submit" loading={isSubmitting}>
          Change password
        </Button>
      </form>
    </Section>
  )
}
