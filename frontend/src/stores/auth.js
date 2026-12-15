import { defineStore } from 'pinia'
import http from '@/api/http'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: localStorage.getItem('diplomacy_token') || '',
    user: JSON.parse(localStorage.getItem('diplomacy_user') || 'null'),
    // 本次页面会话中 token 是否已通过 /auth/me 校验
    verified: false
  }),
  getters: {
    isAuthenticated: (state) => Boolean(state.token),
    canWrite: (state) => ['admin', 'diplomat'].includes(state.user?.role || ''),
    isAdmin: (state) => state.user?.role === 'admin'
  },
  actions: {
    async login(username, password) {
      const res = await http.post('/auth/login', { username, password })
      this.token = res.access_token
      this.user = res.user
      this.verified = true
      localStorage.setItem('diplomacy_token', res.access_token)
      localStorage.setItem('diplomacy_user', JSON.stringify(res.user))
      return res
    },
    /** 用 GET /api/auth/me 校验本地 token，失效则清空登录态 */
    async verifySession() {
      if (!this.token) return false
      if (this.verified) return true
      try {
        const user = await http.get('/auth/me', { skipAuthRedirect: true, silent: true })
        this.user = user
        this.verified = true
        localStorage.setItem('diplomacy_user', JSON.stringify(user))
        return true
      } catch (err) {
        // 仅在后端明确拒绝时清空登录态；网络异常时保留，避免演示时被误踢出
        if (err.response?.status === 401) {
          this.logout()
          return false
        }
        return true
      }
    },
    logout() {
      this.token = ''
      this.user = null
      this.verified = false
      localStorage.removeItem('diplomacy_token')
      localStorage.removeItem('diplomacy_user')
    }
  }
})
