'use client'

import { useState } from 'react'
import toast from 'react-hot-toast'
import InputField from '@/components/forms/InputField'
import Button from '@/components/ui/Button'
import Switch from '@/components/ui/Switch'
import { alertsApi } from '@/services/api'
import { getErrorMessage } from '@/utils/helpers'

/**
 * One way to be alerted: a switch, a test button, and an address if it needs one.
 * address: { field, label, placeholder, hint, type } for Slack and WhatsApp
 */
export default function AlertChannel({ channel, name, state, address, onChange }) {
  const [draft, setDraft] = useState('')
  const [editing, setEditing] = useState(false)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(null) // 'save' | 'switch' | 'test'

  const run = async (kind, action) => {
    setBusy(kind)
    setError(null)
    try {
      await action()
      return true
    } catch (err) {
      setError(getErrorMessage(err))
      return false
    } finally {
      setBusy(null)
    }
  }

  const saveAddress = async (e) => {
    e.preventDefault()
    const saved = await run('save', () => onChange({ [address.field]: draft }))
    if (saved) {
      setDraft('')
      setEditing(false)
    }
  }

  const sendTest = () =>
    run('test', async () => {
      await alertsApi.sendTest(channel)
      toast.success(`Test sent by ${name}`)
    })

  const showForm = address && (editing || !state.destination)

  return (
    <li className="row">
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <h3 className="text-base">{name}</h3>
          <p className="mt-0.5 break-words text-sm text-muted">{state.destination || 'No address yet'}</p>
        </div>
        <Switch
          label={`Alerts by ${name}`}
          checked={state.enabled}
          disabled={busy !== null || (!state.ready && !state.enabled)}
          onChange={(enabled) => run('switch', () => onChange({ [`${channel}_enabled`]: enabled }))}
        />
      </div>

      {state.setup_needed && !(address && !state.destination && channel === 'slack') && (
        <p className="mt-3 rounded-control bg-panel px-4 py-3 text-sm">
          <span className="font-semibold">Not set up yet.</span> {state.setup_needed}
        </p>
      )}

      {showForm && (
        <form onSubmit={saveAddress} noValidate className="mt-4 max-w-xl">
          <InputField
            label={address.label}
            type={address.type}
            autoComplete="off"
            placeholder={address.placeholder}
            hint={address.hint}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
          />
          <div className="mt-3 flex gap-3">
            <Button type="submit" size="sm" loading={busy === 'save'} disabled={!draft.trim()}>
              Save
            </Button>
            {state.destination && (
              <Button variant="secondary" size="sm" onClick={() => setEditing(false)}>
                Cancel
              </Button>
            )}
          </div>
        </form>
      )}

      {!showForm && (
        <div className="mt-3 flex flex-wrap gap-3">
          {state.ready && (
            <Button variant="secondary" size="sm" loading={busy === 'test'} onClick={sendTest}>
              Send a test
            </Button>
          )}
          {address && (
            <>
              <Button variant="secondary" size="sm" onClick={() => setEditing(true)}>
                Change
              </Button>
              <Button
                variant="secondary"
                size="sm"
                loading={busy === 'save'}
                onClick={() => run('save', () => onChange({ [address.field]: '' }))}
              >
                Remove
              </Button>
            </>
          )}
        </div>
      )}
      {error && (
        <p role="alert" className="mt-3 text-sm text-danger">
          {error}
        </p>
      )}
    </li>
  )
}
