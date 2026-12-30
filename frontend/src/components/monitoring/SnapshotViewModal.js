'use client'

import { useState, useEffect } from 'react'
import Modal from '@/components/ui/Modal'
import Button from '@/components/ui/Button'
import Tabs from '@/components/ui/Tabs'
import LoadingSpinner from '@/components/ui/LoadingSpinner'
import { monitoringApi } from '@/services/api'
import { formatDateTime } from '@/utils/helpers'

export default function SnapshotViewModal({ isOpen, onClose, snapshotId, onCompare }) {
  const [snapshot, setSnapshot] = useState(null)
  const [loading, setLoading] = useState(true)
  const [activePage, setActivePage] = useState(0)

  useEffect(() => {
    if (!isOpen || !snapshotId) return

    let current = true
    const fetchSnapshot = async () => {
      setLoading(true)
      setSnapshot(null)
      setActivePage(0)
      try {
        const res = await monitoringApi.getSnapshot(snapshotId)
        if (current) setSnapshot(res.data)
      } catch (err) {
        console.error('Failed to load snapshot:', err)
      } finally {
        if (current) setLoading(false)
      }
    }

    fetchSnapshot()
    return () => {
      current = false
    }
  }, [isOpen, snapshotId])

  const pages = snapshot?.pages ?? []
  const text = pages[activePage]?.content

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Page snapshot"
      subtitle={snapshot ? `Captured ${formatDateTime(snapshot.created_at)}` : undefined}
      maxWidth="max-w-3xl"
    >
      {loading ? (
        <LoadingSpinner className="py-16" />
      ) : !snapshot ? (
        <p className="py-8 text-muted">This snapshot could not be loaded.</p>
      ) : (
        <>
          <div className="overflow-x-auto pb-1">
            <Tabs
              tabs={pages.map((page, index) => ({ id: index, label: page.label }))}
              active={activePage}
              onChange={setActivePage}
              label="Captured page"
            />
          </div>
          {text ? (
            <pre className="mt-5 max-h-[55vh] overflow-auto whitespace-pre-wrap break-words rounded-control bg-panel p-5 text-[13px] leading-relaxed">
              {text}
            </pre>
          ) : (
            <p className="mt-5 text-muted">This page was not captured in this snapshot.</p>
          )}
          <Button variant="secondary" className="mt-5" onClick={() => onCompare(snapshot.id)}>
            See before and after
          </Button>
          {snapshot.content_hash && (
            <p className="mt-4 break-all text-[13px] text-muted">Content hash {snapshot.content_hash}</p>
          )}
        </>
      )}
    </Modal>
  )
}
