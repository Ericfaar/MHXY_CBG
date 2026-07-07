import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 30000,
})

// 请求拦截器
api.interceptors.request.use(
  (config) => config,
  (error) => Promise.reject(error)
)

// 响应拦截器
api.interceptors.response.use(
  (response) => response.data,
  (error) => {
    const message = error.response?.data?.detail || error.message || '请求失败'
    console.error('API Error:', message)
    return Promise.reject(error)
  }
)

// 物品相关
export const itemApi = {
  list: (params) => api.get('/items/', { params }),
  get: (id) => api.get(`/items/${id}`),
  getBargains: (id) => api.get(`/items/${id}/bargains`),
  getLotteries: (id) => api.get(`/items/${id}/lotteries`),
  categories: () => api.get('/items/categories/list'),
  servers: () => api.get('/items/servers/list'),
}

// 还价相关
export const bargainApi = {
  list: (params) => api.get('/bargains/', { params }),
  stats: () => api.get('/bargains/stats'),
  success: (params) => api.get('/bargains/success', { params }),
}

// 抽签相关
export const lotteryApi = {
  list: (params) => api.get('/lotteries/', { params }),
  stats: () => api.get('/lotteries/stats'),
  won: (params) => api.get('/lotteries/won', { params }),
}

// 统计相关
export const statsApi = {
  dashboard: () => api.get('/stats/dashboard'),
  priceDistribution: (category) => api.get('/stats/price-distribution', { params: { category } }),
  diffAnalysis: () => api.get('/stats/diff-analysis'),
  bargainTrend: (days) => api.get('/stats/bargain-trend', { params: { days } }),
  lotteryTrend: (days) => api.get('/stats/lottery-trend', { params: { days } }),
  serverRanking: () => api.get('/stats/server-ranking'),
  collectionStatus: () => api.get('/stats/collection-status'),
}

// 触发操作
export const triggerApi = {
  collection: () => api.post('/trigger/collection'),
  valuation: () => api.post('/trigger/valuation'),
  bargain: () => api.post('/trigger/bargain'),
  lottery: () => api.post('/trigger/lottery'),
  fullCycle: () => api.post('/trigger/full-cycle'),
}

export default api