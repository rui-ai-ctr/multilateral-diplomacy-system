import { createRouter, createWebHistory } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/LoginView.vue'),
    meta: { public: true, title: '登录' }
  },
  {
    path: '/',
    redirect: '/dashboard'
  },
  {
    path: '/dashboard',
    name: 'Dashboard',
    component: () => import('@/views/DashboardView.vue'),
    meta: { title: '概览' }
  },
  {
    path: '/conferences',
    name: 'Conferences',
    component: () => import('@/views/ConferenceListView.vue'),
    meta: { title: '会议台账' }
  },
  {
    path: '/trace/:id?',
    name: 'Trace',
    component: () => import('@/views/ConferenceTraceView.vue'),
    meta: { title: '履约溯源' }
  },
  {
    path: '/ai-parser',
    name: 'AiParser',
    component: () => import('@/views/AiParserView.vue'),
    meta: { title: '公报解析' }
  },
  {
    path: '/radar',
    name: 'Radar',
    component: () => import('@/views/MechanismRadarView.vue'),
    meta: { title: '机制对比' }
  },
  {
    path: '/audit-risk',
    name: 'AuditRisk',
    component: () => import('@/views/AuditRiskView.vue'),
    meta: { title: '风险与审计' }
  },
  {
    path: '/activities',
    name: 'Activities',
    component: () => import('@/views/ActivitiesView.vue'),
    meta: { title: '外交活动' }
  },
  {
    path: '/china',
    name: 'China',
    component: () => import('@/views/ChinaView.vue'),
    meta: { title: '中国方案' }
  },
  {
    path: '/queries',
    name: 'Queries',
    component: () => import('@/views/QueriesView.vue'),
    meta: { title: '核心查询' }
  },
  {
    path: '/:pathMatch(.*)*',
    redirect: '/dashboard'
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

const APP_TITLE = '多边外交治理系统'

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (!to.meta.public && !auth.isAuthenticated) {
    return { path: '/login', query: to.fullPath !== '/' ? { redirect: to.fullPath } : {} }
  }
  // 首次进入受保护页面时，用 /auth/me 校验本地 token 是否仍然有效
  if (!to.meta.public && !auth.verified) {
    const ok = await auth.verifySession()
    if (!ok) {
      ElMessage.warning('登录状态已失效，请重新登录')
      return { path: '/login', query: { redirect: to.fullPath } }
    }
  }
  if (to.path === '/login' && auth.isAuthenticated) {
    return '/dashboard'
  }
  return true
})

router.afterEach((to) => {
  document.title = to.meta.title ? `${to.meta.title} | ${APP_TITLE}` : APP_TITLE
})

export default router
