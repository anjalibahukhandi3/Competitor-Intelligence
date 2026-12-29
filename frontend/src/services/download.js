import { reportsApi } from './api'

export async function downloadReport(id, company) {
  const { data } = await reportsApi.download(id)
  const pdf = new Blob([data], { type: 'application/pdf' })
  if (await pdf.slice(0, 5).text() !== '%PDF-') throw new Error('Invalid PDF response')
  const link = document.createElement('a')
  link.href = URL.createObjectURL(pdf)
  link.download = [company, 'report', id].join('_').replace(/[^a-zA-Z0-9_-]/g, '_') + '.pdf'
  document.body.appendChild(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(link.href), 30000)
}
