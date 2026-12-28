<template>
  <router-view v-if="route.meta.public" />
  <div v-else-if="route.name" class="workspace">
    <a class="skip-link" href="#main-content">跳到主要内容</a>
    <header class="mast">
      <div class="mast-inner">
        <router-link class="wordmark" to="/dashboard" aria-label="多边外交首页">
          <BrandMark />多边外交
        </router-link>
        <nav aria-label="主导航">
          <router-link v-for="item in navItems" :key="item.path" :to="item.path"
            :aria-current="isNavActive(item.path) ? 'page' : undefined">{{ item.label }}</router-link>
        </nav>
        <el-dropdown class="account" trigger="click" @command="handleLogout">
          <button type="button" :aria-label="`${displayName}，${roleLabel}，账户菜单`">
            <span class="name">{{ displayName }}</span>
          </button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item disabled>{{ displayName }} · {{ roleLabel }}</el-dropdown-item>
              <el-dropdown-item divided command="logout"><el-icon><SwitchButton /></el-icon>退出登录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
    </header>
    <p v-if="!online" class="offline" role="status">网络已断开，页面显示的是断开前的数据。</p>
    <main id="main-content" tabindex="-1">
      <router-view v-slot="{ Component, route: shown }">
        <!-- 按路由名换页：同一页内切换参数（如 /trace/:id）不触发。边距写在外层，旧页离场时版面不跳 -->
        <Transition name="v5-page" mode="out-in" appear @before-enter="toTop">
          <div :key="shown.name" :class="{ inset: shown.name !== 'Dashboard' }">
            <component :is="Component" />
          </div>
        </Transition>
      </router-view>
    </main>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import BrandMark from '@/components/BrandMark.vue'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const navItems = [
  { path: '/dashboard', label: '概览' },
  { path: '/conferences', label: '会议台账' },
  { path: '/trace', label: '履约溯源' },
  { path: '/ai-parser', label: '公报解析' },
  { path: '/radar', label: '机制对比' },
  { path: '/audit-risk', label: '风险审计' },
  { path: '/activities', label: '外交活动' },
  { path: '/china', label: '中国方案' },
  { path: '/queries', label: '核心查询' }
]
const isNavActive = (path) => route.path === path || route.path.startsWith(path + '/')
const ROLE_LABELS = { admin: '系统管理员', diplomat: '外交官', analyst: '研究分析员' }
const roleLabel = computed(() => ROLE_LABELS[auth.user?.role] || auth.user?.role || '访客')
const displayName = computed(() => auth.user?.full_name || auth.user?.username || '访客')
const online = ref(navigator.onLine)
const syncOnline = () => (online.value = navigator.onLine)
onMounted(() => {
  window.addEventListener('online', syncOnline)
  window.addEventListener('offline', syncOnline)
})
onBeforeUnmount(() => {
  window.removeEventListener('online', syncOnline)
  window.removeEventListener('offline', syncOnline)
})

// 工作区内等旧页离场后再回到顶部
const toTop = () => window.scrollTo(0, 0)
watch(() => route.name, async (name) => {
  await nextTick()
  if (name === 'Dashboard') document.title = '概览 | 多边外交治理系统'
  if (route.meta.public || route.meta.standalone) toTop()
  document.querySelector('.mast nav [aria-current]')?.scrollIntoView({ block: 'nearest', inline: 'nearest' })
}, { immediate: true })

const handleLogout = () => {
  auth.logout()
  router.push('/login')
}
</script>

<style scoped>
.workspace { min-height: 100dvh; }
.skip-link {
  position: fixed;
  top: 8px;
  left: 8px;
  z-index: 999;
  padding: 8px 12px;
  background: var(--bg-ink);
  color: var(--on-ink);
  transform: translateY(-64px);
}
.skip-link:focus { transform: none; }
.mast {
  position: sticky;
  top: 0;
  z-index: var(--z-rail);
  box-shadow: 0 1px 0 var(--border-hair);
  background: var(--bg-page);
}
.mast-inner, .inset {
  width: 100%;
  max-width: calc(var(--page-width) + 2 * var(--page-gutter));
  margin-inline: auto;
  padding-inline: var(--page-gutter);
}
.mast-inner, .wordmark, nav, nav a, .account button {
  display: flex;
  align-items: center;
}
.mast-inner { gap: 36px; height: var(--mast-height); }
.wordmark {
  flex: none;
  gap: 12px;
  font-size: 18px;
  font-weight: 900;
  letter-spacing: .02em;
}
.wordmark .brand-mark { font-size: 32px; }
nav {
  flex: 1;
  min-width: 0;
  gap: 4px;
  overflow-x: auto;
  scrollbar-width: none;
}
nav a {
  flex: none;
  min-height: 44px;
  padding: 0 14px;
  border-radius: 4px;
  color: var(--ink-2);
  font-size: 16px;
  font-weight: 500;
  white-space: nowrap;
  outline-offset: -3px;
  transition: background-color var(--dur-fast), color var(--dur-fast);
}
nav a:hover { background: var(--bg-hover); color: var(--ink-1); }
nav a[aria-current] { background: var(--bg-ink); color: #fff; font-weight: 700; }
nav a[aria-current]:focus-visible { outline-color: #fff; outline-offset: -5px; }
.account { flex: none; margin-left: auto; }
.account button {
  min-height: 44px;
  padding: 0;
  border: 0;
  background: none;
  color: var(--ink-2);
  font-size: 15px;
  cursor: pointer;
}
.account button:hover { color: var(--ink-1); }
.account button:hover .name { text-decoration: underline; text-underline-offset: 5px; }
.name { text-decoration: underline; text-underline-offset: 5px; }
.name {
  max-width: 148px;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.offline {
  padding: 6px var(--page-gutter);
  border-bottom: 1px solid var(--border-hair);
  background: var(--bg-surface);
  color: var(--risk-amber);
  text-align: center;
}
.inset { padding-block: 20px 64px; }
main:focus { outline: none; }
.v5-page-enter-active { transition: opacity 220ms var(--ease-out), transform 220ms var(--ease-out); }
.v5-page-leave-active { transition: opacity 180ms var(--ease-out); }
.v5-page-enter-from { opacity: 0; transform: translateY(8px); }
.v5-page-leave-to { opacity: 0; }
@media (max-width: 1240px) {
  .mast-inner { gap: 16px; }
  nav a { padding: 0 10px; font-size: 15px; }
}
@media (max-width: 1100px) {
  .mast-inner { gap: 10px; }
  nav { gap: 0; }
  nav a { padding: 0 9px; font-size: 14px; }
}
@media (max-width: 850px) {
  .mast-inner { flex-wrap: wrap; gap: 0 12px; padding-top: 6px; }
  nav { order: 1; flex: 0 0 100%; }
}
</style>
