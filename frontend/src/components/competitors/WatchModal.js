'use client'

import { useEffect, useState } from 'react'
import { Trash2 } from 'lucide-react'
import toast from 'react-hot-toast'
import Field from '@/components/forms/Field'
import Button from '@/components/ui/Button'
import Modal from '@/components/ui/Modal'
import { competitorsApi } from '@/services/api'
import { CHECK_INTERVALS, MAX_WATCHED_PAGES, PAGE_KINDS } from '@/utils/constants'
import { pluralize } from '@/utils/helpers'

const kindLabel = (kind) => PAGE_KINDS.find(({ id }) => id === kind).label

/** "/jobs" and "acme.com/jobs" both become a full address. */
function toUrl(text, website) {
  const trimmed = text.trim()
  if (trimmed.startsWith('/')) return new URL(trimmed, website).href
  return new URL(/^https?:\/\//i.test(trimmed) ? trimmed : `https://${trimmed}`).href
}

let nextKey = 0
const toRow = (page) => ({ ...page, key: nextKey++ })

/** Chooses the pages of one competitor and how often they are checked. */
export default function WatchModal({ competitor, onClose, onSuccess }) {
  const [rows, setRows] = useState([])
  const [hours, setHours] = useState(24)
  const [error, setError] = useState(null)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (!competitor) return
    setRows(competitor.watched_pages.map(toRow))
    setHours(competitor.check_every_hours)
    setError(null)
  }, [competitor])

  const changeRow = (key, changes) => {
    setError(null)
    setRows((current) => current.map((row) => (row.key === key ? { ...row, ...changes } : row)))
  }

  const addRow = () => {
    const unused = PAGE_KINDS.find(({ id }) => !rows.some((row) => row.kind === id))
    setRows((current) => [...current, toRow({ url: '', kind: (unused ?? PAGE_KINDS[2]).id })])
  }

  const save = async (e) => {
    e.preventDefault()
    let pages
    try {
      pages = rows.map(({ url, kind, label, originalKind }) => ({
        url: toUrl(url, competitor.website),
        kind,
        label: label && !originalKind ? label : kindLabel(kind),
      }))
    } catch {
      setError('Enter an address for every page, such as /jobs or acme.com/jobs')
      return
    }
    for (const kind of ['homepage', 'pricing']) {
      if (pages.filter((page) => page.kind === kind).length > 1) {
        setError(`Only one page can be the ${kindLabel(kind).toLowerCase()} page`)
        return
      }
    }

    setSaving(true)
    try {
      await competitorsApi.update(competitor.id, { watched_pages: pages, check_every_hours: hours })
      toast.success(`${competitor.company_name}: ${pluralize(pages.length, 'page')} watched`)
      onSuccess?.()
      onClose()
    } catch (err) {
      console.error('Failed to save watched pages:', err)
    } finally {
      setSaving(false)
    }
  }

  const checksPerMonth = Math.round((30 * 24) / hours) * rows.length

  return (
    <Modal
      isOpen={Boolean(competitor)}
      onClose={onClose}
      title={`What to watch at ${competitor?.company_name ?? ''}`}
      subtitle="Each page is compared with the last check."
      maxWidth="max-w-2xl"
    >
      <form onSubmit={save} noValidate>
        <ul className="space-y-3">
          {rows.map((row, index) => (
            <li key={row.key} className="grid grid-cols-[minmax(0,1fr)_2.75rem] gap-2 sm:grid-cols-[10rem_minmax(0,1fr)_2.75rem]">
              <select
                aria-label={`Type of page ${index + 1}`}
                value={row.kind}
                onChange={(e) => changeRow(row.key, { kind: e.target.value, originalKind: row.kind })}
                className="field"
              >
                {PAGE_KINDS.map(({ id, label }) => (
                  <option key={id} value={id}>
                    {label}
                  </option>
                ))}
              </select>
              <input
                aria-label={`Address of page ${index + 1}`}
                inputMode="url"
                placeholder="/jobs"
                value={row.url}
                onChange={(e) => changeRow(row.key, { url: e.target.value })}
                className="field col-start-1 sm:col-start-auto"
              />
              <button
                type="button"
                aria-label={`Stop watching page ${index + 1}`}
                disabled={rows.length === 1}
                onClick={() => setRows((current) => current.filter(({ key }) => key !== row.key))}
                className="col-start-2 row-start-1 flex items-center justify-center rounded-control text-muted hover:bg-panel hover:text-danger disabled:opacity-40 sm:col-start-3"
              >
                <Trash2 className="h-5 w-5" />
              </button>
            </li>
          ))}
        </ul>

        {rows.length < MAX_WATCHED_PAGES && (
          <Button variant="secondary" size="sm" className="mt-4" onClick={addRow}>
            Add a page
          </Button>
        )}

        <Field
          label="How often to check"
          required
          className="mt-7"
          hint={`About ${checksPerMonth} page reads a month from your Firecrawl allowance.`}
        >
          {(control) => (
            <select
              {...control}
              value={hours}
              onChange={(e) => setHours(Number(e.target.value))}
              className="field max-w-xs"
            >
              {CHECK_INTERVALS.map((interval) => (
                <option key={interval.hours} value={interval.hours}>
                  {interval.label}
                </option>
              ))}
            </select>
          )}
        </Field>

        {error && (
          <p role="alert" className="mt-5 text-sm text-danger">
            {error}
          </p>
        )}
        <div className="mt-7 flex flex-wrap gap-3">
          <Button type="submit" loading={saving}>
            Save
          </Button>
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
        </div>
      </form>
    </Modal>
  )
}
