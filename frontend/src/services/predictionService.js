import api from './api'

export default {
  async latest(energyDnaId) {
    const { data } = await api.get(`/predictions/${energyDnaId}`)
    return data
  },
  async modelsStatus() {
    const { data } = await api.get('/predictions/models/status')
    return data
  },
}
