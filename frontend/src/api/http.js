import axios from 'axios'
import { ElMessage } from 'element-plus'

const http = axios.create({
  baseURL: '/api',
  timeout: 60000
})

http.interceptors.request.use((config) => {
  const token = localStorage.getItem('diplomacy_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

http.interceptors.response.use(
  (response) => response.data,
  (error) => {
    const status = error.response?.status
    const detail = error.response?.data?.detail || error.message || '请求失败'
    const cfg = error.config || {}
    if (status === 401) {
      localStorage.removeItem('diplomacy_token')
      localStorage.removeItem('diplomacy_user')
      if (!cfg.skipAuthRedirect && window.location.pathname !== '/login') {
        ElMessage.error('登录已过期，请重新登录')
        window.location.href = '/login'
      } else if (window.location.pathname === '/login' && !cfg.silent) {
        ElMessage.error(typeof detail === 'string' ? detail : '用户名或密码错误')
      }
    } else if (!cfg.silent) {
      let msg = detail
      if (Array.isArray(detail)) {
        // FastAPI 422 校验错误
        msg = detail.map((d) => {
          const field = (d.loc || []).slice(1).join('.')
          const text = String(d.msg).replace(/^Value error, /, '')
          return field ? `${field}：${text}` : text
        }).join('；')
      } else if (typeof detail !== 'string') {
        msg = JSON.stringify(detail)
      }
      ElMessage.error(msg)
    }
    return Promise.reject(error)
  }
)

export default http
