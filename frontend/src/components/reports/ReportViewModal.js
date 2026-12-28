'use client'

import { useState, useEffect } from 'react'
import Modal from '@/components/ui/Modal'
import Button from '@/components/ui/Button'
import LoadingSpinner from '@/components/ui/LoadingSpinner'
import {
  FileText,
  Download,
  Calendar,
  CheckCircle,
  Clock,
  AlertTriangle,
} from 'lucide-react'
import { reportsApi } from '@/services/api'
import toast from 'react-hot-toast'

export default function ReportViewModal({
  isOpen,
  onClose,
  reportId,
  competitorName = 'Competitor',
}) {
  const [report, setReport] = useState(null)
  const [loading, setLoading] = useState(true)
  const [downloading, setDownloading] = useState(false)

  useEffect(() => {
    if (!isOpen || !reportId) return

    const fetchReport = async () => {
      setLoading(true)
      try {
        const res = await reportsApi.getById(reportId)
        setReport(res.data)
      } catch (err) {
        console.error('Failed to load report:', err)
        toast.error('Failed to load report details')
      } finally {
        setLoading(false)
      }
    }

    fetchReport()
  }, [isOpen, reportId])

  const handleDownload = async () => {
    if (!reportId) return
    setDownloading(true)
    try {
      const response = await reportsApi.download(reportId)
      const blob = new Blob([response.data], { type: 'application/pdf' })
      const url = window.URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.setAttribute('download', `competitor_report_${reportId}.pdf`)
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.URL.revokeObjectURL(url)
      toast.success('Report PDF downloaded successfully!')
    } catch (err) {
      console.error('Download failed:', err)
      toast.error(
        err.response?.data?.detail || 'Failed to download PDF report'
      )
    } finally {
      setDownloading(false)
    }
  }

  if (!isOpen) return null

  const renderStatusBadge = (status) => {
    const s = status?.toLowerCase() || 'pending'
    const styles = {
      completed:
        'bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400 border-green-200',
      processing:
        'bg-yellow-100 text-yellow-800 dark:bg-yellow-900/30 dark:text-yellow-400 border-yellow-200',
      pending:
        'bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-400 border-blue-200',
      failed:
        'bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400 border-red-200',
    }
    return (
      <span
        className={`inline-flex items-center px-3 py-1 rounded-full text-xs font-semibold border ${
          styles[s] || styles.pending
        }`}
      >
        {s === 'completed' && <CheckCircle className="w-3 h-3 mr-1" />}
        {s === 'processing' && <Clock className="w-3 h-3 mr-1 animate-spin" />}
        {s === 'pending' && <Clock className="w-3 h-3 mr-1" />}
        {s === 'failed' && <AlertTriangle className="w-3 h-3 mr-1" />}
        {s.toUpperCase()}
      </span>
    )
  }

  const formattedDate = report?.created_at
    ? new Date(report.created_at).toLocaleString()
    : 'N/A'


  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={`Report for ${competitorName}`}
      subtitle={`Generated on ${formattedDate}`}
      icon={FileText}
      maxWidth="max-w-3xl"
    >
      {loading ? (
        <div className="py-16 flex flex-col items-center justify-center space-y-3">
          <LoadingSpinner size="lg" />
          <p className="text-sm text-gray-500">Loading intelligence report...</p>
        </div>
      ) : !report ? (
        <div className="py-10 text-center text-gray-500">
          Report data unavailable.
        </div>
      ) : (
        <div className="space-y-6 max-h-[70vh] overflow-y-auto pr-1">
          {/* Status & Header Info */}
          <div className="flex items-center justify-between p-4 rounded-xl bg-gray-50 dark:bg-gray-700/30 border border-gray-100 dark:border-gray-700">
            <div className="space-y-1">
              <span className="text-xs font-medium text-gray-500 dark:text-gray-400 block">
                Report ID: {report.id}
              </span>
              <div className="flex items-center space-x-2 text-xs text-gray-600 dark:text-gray-300">
                <Calendar className="w-3.5 h-3.5" />
                <span>{formattedDate}</span>
              </div>
            </div>
            <div className="flex items-center space-x-3">
              {renderStatusBadge(report.status)}
              {report.status === 'completed' && (
                <Button
                  variant="primary"
                  size="sm"
                  icon={Download}
                  loading={downloading}
                  onClick={handleDownload}
                >
                  Download PDF
                </Button>
              )}
            </div>
          </div>

          {report.status === 'failed' && <p role="alert">This report failed. Check the worker logs and data provider settings before retrying.</p>}
          {['pending','processing'].includes(report.status) && <p>Preparing the report. Return to the list to check progress.</p>}
          {[
            ['summary','Executive summary'], ['market_position','Market position'],
            ['pricing_analysis','Pricing'], ['feature_analysis','Product features'],
            ['strengths','Strengths'], ['weaknesses','Weaknesses'],
            ['opportunities','Opportunities'], ['threats','Threats'],
          ].map(([key,label]) => report[key] && (
            <section key={key} className="border-t dark:border-gray-700 pt-4">
              <h4 className="text-sm font-semibold mb-1">{label}</h4>
              <p className="text-sm leading-6 whitespace-pre-line break-words">{report[key]}</p>
            </section>
          ))}
          {/* Footer actions */}
          <div className="flex items-center justify-end space-x-3 pt-4 border-t border-gray-100 dark:border-gray-700/60">
            <Button variant="secondary" size="sm" onClick={onClose}>
              Close
            </Button>
          </div>
        </div>
      )}
    </Modal>
  )
}
