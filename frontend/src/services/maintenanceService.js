import api from './api'

export default {
  async list(params = {}) {
    const { data } = await api.get('/maintenance', { params })
    return data
  },
  async create(payload) {
    const { data } = await api.post('/maintenance', payload)
    return data
  },
  async update(id, payload) {
    const { data } = await api.patch(`/maintenance/${id}`, payload)
    return data
  },
}
