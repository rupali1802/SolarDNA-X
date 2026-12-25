import api from './api'

async function downloadFile(url, filename) {
  const response = await api.get(url, { responseType: 'blob' })
  const blobUrl = window.URL.createObjectURL(new Blob([response.data]))
  const link = document.createElement('a')
  link.href = blobUrl
  link.setAttribute('download', filename)
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.URL.revokeObjectURL(blobUrl)
}

export default {
  async downloadHealthReport(energyDnaId) {
    await downloadFile(`/reports/panel/${energyDnaId}/health.pdf`, `${energyDnaId}-health-report.pdf`)
  },
  async downloadReadingsCsv(energyDnaId) {
    await downloadFile(`/reports/panel/${energyDnaId}/readings.csv`, `${energyDnaId}-readings.csv`)
  },
}
