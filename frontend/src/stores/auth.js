import { defineStore } from 'pinia'
import http from '@/api/http'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: localStorage.getItem('diplomacy_token') || '',
    user: JSON.parse(localStorage.getItem('diplomacy_user') || 'null')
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
      localStorage.setItem('diplomacy_token', res.access_token)
      localStorage.setItem('diplomacy_user', JSON.stringify(res.user))
      return res
    },
    logout() {
      this.token = ''
      this.user = null
      localStorage.removeItem('diplomacy_token')
      localStorage.removeItem('diplomacy_user')
    }
  }
})
