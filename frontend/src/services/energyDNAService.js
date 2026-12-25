import api from './api'

export default {
  async list() {
    const { data } = await api.get('/energy-dna')
    return data
  },
  async get(energyDnaId) {
    const { data } = await api.get(`/energy-dna/${energyDnaId}`)
    return data
  },
  async timeline(energyDnaId) {
    const { data } = await api.get(`/energy-dna/${energyDnaId}/timeline`)
    return data
  },
}
