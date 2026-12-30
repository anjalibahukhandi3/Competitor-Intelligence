'use client'

import toast from 'react-hot-toast'
import AlertChannel from '@/components/alerts/AlertChannel'
import ErrorComponent from '@/components/ui/ErrorComponent'
import PageHeader from '@/components/ui/PageHeader'
import Section from '@/components/ui/Section'
import SkeletonLoader from '@/components/ui/SkeletonLoader'
import { useLoad } from '@/hooks/useLoad'
import { alertsApi } from '@/services/api'
import { formatDateTime, getErrorMessage } from '@/utils/helpers'

const RULES = [
  { id: 'prices', label: 'Price changes', description: 'A plan or price is new, gone or different.' },
  { id: 'important', label: 'Price changes and big news', description: 'Also anything rated high impact.' },
  { id: 'all', label: 'Everything', description: 'Every change on the pages you watch.' },
]

const CHANNELS = [
  { channel: 'email', name: 'Email' },
  {
    channel: 'slack',
    name: 'Slack',
    address: {
      field: 'slack_webhook_url',
      label: 'Slack webhook address',
      placeholder: 'https://hooks.slack.com/services/…',
      type: 'password',
      hint: (
        <>
          Create one under{' '}
          <a
            href="https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/"
            target="_blank"
            rel="noopener noreferrer"
            className="link"
          >
            incoming webhooks
          </a>{' '}
          in Slack. Treat it like a password.
        </>
      ),
    },
  },
  {
    channel: 'whatsapp',
    name: 'WhatsApp',
    address: {
      field: 'whatsapp_number',
      label: 'Your WhatsApp number',
      placeholder: '+91 98765 43210',
      type: 'tel',
      hint: 'With the country code.',
    },
  },
]

const CHANNEL_NAMES = Object.fromEntries(CHANNELS.map(({ channel, name }) => [channel, name]))

export default function AlertsPage() {
  const { data: settings, setData, error, loading, reload } = useLoad(alertsApi.get)

  const change = async (changes) => {
    const { data } = await alertsApi.update(changes)
    setData(data)
  }

  const chooseRule = async (rule) => {
    try {
      await change({ rule })
    } catch (err) {
      toast.error(getErrorMessage(err))
    }
  }

  return (
    <div className="max-w-3xl">
      <PageHeader title="Alerts" description="Get a message when a check finds a change." />
      {loading ? (
        <SkeletonLoader count={5} height="80px" />
      ) : error ? (
        <ErrorComponent title="Alert settings could not be loaded" message={error} onRetry={reload} />
      ) : (
        <>
          <Section title="Tell me about">
            <fieldset className="-my-3">
              <legend className="sr-only">Which changes to send</legend>
              {RULES.map(({ id, label, description }) => (
                <label key={id} className="flex cursor-pointer items-start gap-3 py-3">
                  <input
                    type="radio"
                    name="rule"
                    checked={settings.rule === id}
                    onChange={() => chooseRule(id)}
                    className="mt-1 h-4 w-4 accent-ink"
                  />
                  <span>
                    <span className="font-medium">{label}</span>
                    <span className="block text-sm text-muted">{description}</span>
                  </span>
                </label>
              ))}
            </fieldset>
          </Section>

          <Section title="Send it by" className="mt-6">
            <ul>
              {CHANNELS.map((props) => (
                <AlertChannel key={props.channel} {...props} state={settings[props.channel]} onChange={change} />
              ))}
            </ul>
          </Section>

          <Section title="Latest messages" className="mt-6">
            {settings.recent.length === 0 ? (
              <p className="text-muted">Nothing has been sent yet.</p>
            ) : (
              <ul>
                {settings.recent.map((message) => (
                  <li key={message.id} className="row">
                    <p className="font-medium">{message.title}</p>
                    <p className="mt-0.5 text-sm text-muted">
                      {CHANNEL_NAMES[message.channel]}, {formatDateTime(message.created_at)}
                      {message.status === 'failed' && <span className="text-danger">, not sent: {message.error}</span>}
                      {message.status === 'pending' && ', on its way'}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </Section>
        </>
      )}
    </div>
  )
}
