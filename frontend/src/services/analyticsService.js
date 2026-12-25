import api from './api'

export default {
  async dashboardSummary() {
    const { data } = await api.get('/analytics/dashboard-summary')
    return data
  },
  async powerTrend(params = {}) {
    const { data } = await api.get('/analytics/power-trend', { params })
    return data
  },
  async healthTrend(params = {}) {
    const { data } = await api.get('/analytics/health-trend', { params })
    return data
  },
  async healthDistribution() {
    const { data } = await api.get('/analytics/health-distribution')
    return data
  },
  async faultDistribution() {
    const { data } = await api.get('/analytics/fault-distribution')
    return data
  },
  async panelComparison(params = {}) {
    const { data } = await api.get('/analytics/panel-comparison', { params })
    return data
  },
  async energyLoss(params = {}) {
    const { data } = await api.get('/analytics/energy-loss', { params })
    return data
  },
}
