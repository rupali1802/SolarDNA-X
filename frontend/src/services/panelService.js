import api from './api'

export default {
  async list(params = {}) {
    const { data } = await api.get('/panels', { params })
    return data
  },
  async get(energyDnaId) {
    const { data } = await api.get(`/panels/${energyDnaId}`)
    return data
  },
  async register(payload) {
    const { data } = await api.post('/panels', payload)
    return data
  },
  async update(energyDnaId, payload) {
    const { data } = await api.patch(`/panels/${energyDnaId}`, payload)
    return data
  },
  async deactivate(energyDnaId) {
    const { data } = await api.patch(`/panels/${energyDnaId}/deactivate`)
    return data
  },
}
