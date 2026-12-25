import api from './api'

export default {
  async recent(energyDnaId, limit = 100) {
    const { data } = await api.get(`/telemetry/${energyDnaId}/recent`, { params: { limit } })
    return data
  },
  async ingest(payload) {
    const { data } = await api.post('/telemetry', payload)
    return data
  },
}
