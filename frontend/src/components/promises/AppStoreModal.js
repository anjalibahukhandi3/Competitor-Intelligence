'use client'

import { useEffect, useState } from 'react'
import Field from '@/components/forms/Field'
import Button from '@/components/ui/Button'
import Modal from '@/components/ui/Modal'
import { promisesApi } from '@/services/api'
import { getErrorMessage } from '@/utils/helpers'

const APP_STORE_LINK = /^https:\/\/apps\.apple\.com\/\S*id\d+/i

/** Asks where a company's app reviews are, then starts the check. */
export default function AppStoreModal({ company, onClose, onStarted }) {
  const [link, setLink] = useState('')
  const [error, setError] = useState(null)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    setLink(company?.app_store_url ?? '')
    setError(null)
  }, [company])

  const start = async (e) => {
    e.preventDefault()
    if (!APP_STORE_LINK.test(link.trim())) {
      setError('Paste the app’s link from apps.apple.com. It ends in “id” and a number.')
      return
    }
    setSaving(true)
    try {
      await promisesApi.check(company.competitor_id, link.trim())
      onStarted()
      onClose()
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      isOpen={Boolean(company)}
      onClose={onClose}
      title={`App reviews of ${company?.company_name ?? ''}`}
      subtitle="The latest public reviews are compared with the claims on the homepage."
    >
      <form onSubmit={start} noValidate>
        <Field label="App Store link" required error={error} hint="Open the app’s page on apps.apple.com and copy the address.">
          {(control) => (
            <input
              {...control}
              inputMode="url"
              placeholder="https://apps.apple.com/in/app/id123456789"
              value={link}
              onChange={(e) => {
                setError(null)
                setLink(e.target.value)
              }}
              className="field"
            />
          )}
        </Field>
        <div className="mt-7 flex flex-wrap gap-3">
          <Button type="submit" loading={saving}>
            Check promises
          </Button>
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
        </div>
      </form>
    </Modal>
  )
}
