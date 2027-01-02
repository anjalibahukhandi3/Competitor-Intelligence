'use client'

import { useState } from 'react'
import { useForm } from 'react-hook-form'
import InputField from '@/components/forms/InputField'
import Button from '@/components/ui/Button'
import Modal from '@/components/ui/Modal'
import Section from '@/components/ui/Section'
import { authApi } from '@/services/api'
import { getErrorMessage } from '@/utils/helpers'

export default function DeleteAccount() {
  const [isOpen, setIsOpen] = useState(false)
  const {
    register,
    handleSubmit,
    reset,
    setError,
    formState: { errors, isSubmitting },
  } = useForm({ defaultValues: { password: '' } })

  const close = () => {
    setIsOpen(false)
    reset()
  }

  const deleteAccount = async ({ password }) => {
    try {
      await authApi.deleteAccount(password)
      window.location.assign('/')
    } catch (err) {
      setError('password', { message: getErrorMessage(err, 'The account could not be deleted') })
    }
  }

  return (
    <Section title="Delete account" className="mt-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <p>Removes your account with its companies, checks and reports.</p>
        <Button variant="secondary" onClick={() => setIsOpen(true)}>
          Delete account
        </Button>
      </div>

      <Modal isOpen={isOpen} onClose={close} title="Delete your account?" maxWidth="max-w-md">
        <p>Everything in it is deleted for good. This cannot be undone.</p>
        <form onSubmit={handleSubmit(deleteAccount)} className="mt-5" noValidate>
          <InputField
            label="Your password"
            type="password"
            autoComplete="current-password"
            error={errors.password?.message}
            {...register('password', { required: 'Enter your password' })}
          />
          <div className="mt-7 flex flex-wrap gap-3">
            <Button type="submit" variant="danger" loading={isSubmitting}>
              Delete account
            </Button>
            <Button variant="secondary" onClick={close} disabled={isSubmitting}>
              Cancel
            </Button>
          </div>
        </form>
      </Modal>
    </Section>
  )
}
