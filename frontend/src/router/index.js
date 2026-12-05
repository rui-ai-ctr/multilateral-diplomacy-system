import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/LoginView.vue'),
    meta: { public: true }
  },
  {
    path: '/',
    redirect: '/dashboard'
  },
  {
    path: '/dashboard',
    name: 'Dashboard',
    component: () => import('@/views/DashboardView.vue'),
    meta: { title: '全球治理可视化大屏', dark: true }
  },
  {
    path: '/conferences',
    name: 'Conferences',
    component: () => import('@/views/ConferenceListView.vue'),
    meta: { title: '会议与机制台账' }
  },
  {
    path: '/trace/:id?',
    name: 'Trace',
    component: () => import('@/views/ConferenceTraceView.vue'),
    meta: { title: '全链路溯源与简报' }
  },
  {
    path: '/ai-parser',
    name: 'AiParser',
    component: () => import('@/views/AiParserView.vue'),
    meta: { title: 'AI 公报智能拆解台' }
  },
  {
    path: '/radar',
    name: 'Radar',
    component: () => import('@/views/MechanismRadarView.vue'),
    meta: { title: '多边机制五维雷达' }
  },
  {
    path: '/audit-risk',
    name: 'AuditRisk',
    component: () => import('@/views/AuditRiskView.vue'),
    meta: { title: '红黄绿灯风险与审计' }
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

router.beforeEach((to, _from, next) => {
  const auth = useAuthStore()
  if (!to.meta.public && !auth.isAuthenticated) {
    next('/login')
  } else if (to.path === '/login' && auth.isAuthenticated) {
    next('/dashboard')
  } else {
    next()
  }
})

export default router
