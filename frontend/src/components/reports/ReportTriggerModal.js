'use client'

import { useState, useEffect } from 'react'
import toast from 'react-hot-toast'
import Modal from '@/components/ui/Modal'
import Button from '@/components/ui/Button'
import Field from '@/components/forms/Field'
import { competitorsApi, reportsApi } from '@/services/api'

export default function ReportTriggerModal({ isOpen, onClose, onSuccess }) {
  const [competitors, setCompetitors] = useState([])
  const [selectedCompetitorId, setSelectedCompetitorId] = useState('')
  const [loadingCompetitors, setLoadingCompetitors] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    if (!isOpen) return

    const loadCompetitors = async () => {
      setLoadingCompetitors(true)
      try {
        const res = await competitorsApi.getAll(1, 100)
        const items = res.data?.items || []
        setCompetitors(items)
        setSelectedCompetitorId(items[0]?.id ?? '')
      } catch (err) {
        console.error('Failed to load competitors for report modal:', err)
      } finally {
        setLoadingCompetitors(false)
      }
    }

    loadCompetitors()
  }, [isOpen])

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!selectedCompetitorId) return

    setSubmitting(true)
    try {
      await reportsApi.triggerReport(selectedCompetitorId)
      const competitor = competitors.find((c) => c.id === selectedCompetitorId)
      toast.success(`Report on ${competitor?.company_name || 'competitor'} queued`)
      onSuccess?.()
      onClose()
    } catch (err) {
      console.error('Error triggering report:', err)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Generate a report"
      subtitle="Covers strengths, weaknesses, pricing, features and market position. It is written in the background and appears under Reports."
      maxWidth="max-w-md"
    >
      <form onSubmit={handleSubmit}>
        <Field label="Competitor" required>
          {(control) => (
            <select
              {...control}
              value={selectedCompetitorId}
              onChange={(e) => setSelectedCompetitorId(e.target.value)}
              disabled={loadingCompetitors || submitting}
              className="field"
            >
              {loadingCompetitors ? (
                <option value="">Loading competitors…</option>
              ) : competitors.length === 0 ? (
                <option value="">No competitors yet. Add one first.</option>
              ) : (
                competitors.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.company_name}
                  </option>
                ))
              )}
            </select>
          )}
        </Field>

        <div className="mt-7 flex flex-wrap gap-3">
          <Button
            type="submit"
            loading={submitting}
            disabled={loadingCompetitors || competitors.length === 0}
          >
            Generate report
          </Button>
          <Button variant="secondary" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
        </div>
      </form>
    </Modal>
  )
}
