import api from './api'

export default {
  async list(params = {}) {
    const { data } = await api.get('/alerts', { params })
    return data
  },
  async acknowledge(id) {
    const { data } = await api.patch(`/alerts/${id}/acknowledge`)
    return data
  },
  async getSmsSettings() {
    const { data } = await api.get('/alerts/sms/settings')
    return data
  },
  async updateSmsSettings(payload) {
    const { data } = await api.put('/alerts/sms/settings', payload)
    return data
  },
  async getSmsLogs(params = {}) {
    const { data } = await api.get('/alerts/sms/logs', { params })
    return data
  },
  async sendTestSms(payload = {}) {
    const { data } = await api.post('/alerts/sms/test', payload)
    return data
  },
}
