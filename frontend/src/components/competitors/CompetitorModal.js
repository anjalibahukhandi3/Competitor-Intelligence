'use client'

import { useState, useEffect } from 'react'
import Modal from '@/components/ui/Modal'
import Button from '@/components/ui/Button'
import Field from '@/components/forms/Field'
import InputField from '@/components/forms/InputField'
import { competitorsApi } from '@/services/api'
import toast from 'react-hot-toast'

const EMPTY_FORM = {
  company_name: '',
  website: '',
  industry: '',
  country: '',
  description: '',
}

const withProtocol = (url) => {
  const trimmed = url.trim()
  return /^https?:\/\//i.test(trimmed) ? trimmed : `https://${trimmed}`
}

export default function CompetitorModal({
  isOpen,
  onClose,
  competitor = null,
  onSuccess,
  ownCompany = false,
}) {
  const isEditing = Boolean(competitor?.id)

  const [formData, setFormData] = useState(EMPTY_FORM)

  const [errors, setErrors] = useState({})
  const [loading, setLoading] = useState(false)

  // Populate form data when competitor changes or modal opens
  useEffect(() => {
    if (competitor) {
      setFormData({
        company_name: competitor.company_name || '',
        website: competitor.website || '',
        industry: competitor.industry || '',
        country: competitor.country || '',
        description: competitor.description || '',
      })
    } else {
      setFormData(EMPTY_FORM)
    }
    setErrors({})
  }, [competitor, isOpen])

  const validate = () => {
    const errs = {}
    if (!formData.company_name.trim()) {
      errs.company_name = 'Company name is required'
    } else if (formData.company_name.trim().length < 2) {
      errs.company_name = 'Company name must be at least 2 characters'
    }

    if (!formData.website.trim()) {
      errs.website = 'Website is required'
    } else {
      try {
        new URL(withProtocol(formData.website))
      } catch {
        errs.website = 'Enter a valid web address, such as acme.com'
      }
    }

    setErrors(errs)
    return Object.keys(errs).length === 0
  }

  const handleChange = (e) => {
    const { name, value } = e.target
    setFormData((prev) => ({ ...prev, [name]: value }))
    if (errors[name]) {
      setErrors((prev) => ({ ...prev, [name]: undefined }))
    }
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!validate()) return

    setLoading(true)

    const payload = {
      company_name: formData.company_name.trim(),
      website: withProtocol(formData.website),
      industry: formData.industry.trim() || null,
      country: formData.country.trim() || null,
      description: formData.description.trim() || null,
    }

    try {
      if (isEditing) {
        await competitorsApi.update(competitor.id, payload)
        toast.success(`${payload.company_name} updated`)
      } else {
        await competitorsApi.create({ ...payload, is_own_company: ownCompany })
        toast.success(`${payload.company_name} added`)
      }

      onSuccess?.()
      onClose()
    } catch (err) {
      console.error('Error saving competitor:', err)
    } finally {
      setLoading(false)
    }
  }

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={
        isEditing
          ? `Edit ${competitor.company_name}`
          : ownCompany
            ? 'Add your company'
            : 'Add a competitor'
      }
      subtitle={
        isEditing
          ? undefined
          : ownCompany
            ? 'It is read from your website, just like a competitor, and shown first in comparisons.'
            : 'Their homepage and pricing page will be checked for changes. You can choose other pages later.'
      }
      maxWidth="max-w-xl"
    >
      <form onSubmit={handleSubmit} noValidate className="grid gap-5 sm:grid-cols-2">
        <InputField
          label="Company name"
          name="company_name"
          value={formData.company_name}
          onChange={handleChange}
          disabled={loading}
          error={errors.company_name}
          className="sm:col-span-2"
        />
        <InputField
          label="Website"
          name="website"
          inputMode="url"
          placeholder="acme.com"
          value={formData.website}
          onChange={handleChange}
          disabled={loading}
          error={errors.website}
          className="sm:col-span-2"
        />
        <InputField
          label="Industry"
          name="industry"
          required={false}
          value={formData.industry}
          onChange={handleChange}
          disabled={loading}
        />
        <InputField
          label="Country"
          name="country"
          required={false}
          value={formData.country}
          onChange={handleChange}
          disabled={loading}
        />
        <Field label="Notes" className="sm:col-span-2">
          {(control) => (
            <textarea
              {...control}
              name="description"
              rows={3}
              value={formData.description}
              onChange={handleChange}
              disabled={loading}
              className="field"
            />
          )}
        </Field>

        <div className="mt-2 flex flex-wrap gap-3 sm:col-span-2">
          <Button type="submit" loading={loading}>
            {isEditing ? 'Save changes' : ownCompany ? 'Add your company' : 'Add competitor'}
          </Button>
          <Button variant="secondary" onClick={onClose} disabled={loading}>
            Cancel
          </Button>
        </div>
      </form>
    </Modal>
  )
}
