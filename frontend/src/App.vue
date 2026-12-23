<template>
  <router-view v-if="route.meta.public" />
  <div v-else-if="route.name" class="workspace">
    <a class="skip-link" href="#main-content">跳到主要内容</a>
    <header class="mast">
      <div class="mast-inner">
        <router-link class="wordmark" to="/dashboard" aria-label="多边外交首页">
          <i aria-hidden="true"></i><span aria-hidden="true">00 /</span>多边外交
        </router-link>
        <nav aria-label="主导航">
          <router-link v-for="(item, i) in navItems" :key="item.path" :to="item.path"
            :aria-label="item.full" :aria-current="isNavActive(item.path) ? 'page' : undefined">
            <span class="no" aria-hidden="true">0{{ i + 1 }}</span>{{ item.label }}
          </router-link>
        </nav>
        <el-dropdown class="account" trigger="click" @command="handleLogout">
          <button type="button" :aria-label="`${displayName}，${roleLabel}，账户菜单`">
            <span class="name">{{ displayName }}</span>
            <el-icon :size="12"><ArrowDown /></el-icon>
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

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const navItems = [
  { path: '/dashboard', label: '概览', full: '概览' },
  { path: '/conferences', label: '台账', full: '会议台账' },
  { path: '/trace', label: '溯源', full: '履约溯源' },
  { path: '/ai-parser', label: '公报', full: '公报解析' },
  { path: '/radar', label: '机制', full: '机制对比' },
  { path: '/audit-risk', label: '风险', full: '风险与审计' },
  { path: '/activities', label: '活动', full: '外交活动' },
  { path: '/china', label: '中国方案', full: '中国方案' },
  { path: '/queries', label: '查询', full: '核心查询' }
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
  color: #fff;
  transform: translateY(-64px);
}
.skip-link:focus { transform: none; }
.mast {
  position: sticky;
  top: 0;
  z-index: var(--z-rail);
  background: var(--bg-page);
  border-bottom: 1px solid var(--border-ink);
}
.mast-inner, .inset {
  width: 100%;
  max-width: var(--page-width);
  margin-inline: auto;
  padding-inline: var(--page-gutter);
}
.mast-inner, .wordmark, nav, nav a, .account button {
  display: flex;
  align-items: center;
}
.mast-inner { height: calc(var(--mast-height) - 1px); }
.wordmark {
  flex: none;
  gap: 8px;
  font-size: 15px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}
.wordmark i { width: 14px; height: 14px; margin-right: 4px; background: var(--accent-vermilion); }
nav {
  height: 100%;
  margin-left: clamp(28px, 4.4vw, 96px);
  gap: clamp(14px, 2.1vw, 40px);
}
nav a {
  position: relative;
  gap: 7px;
  height: 100%;
  white-space: nowrap;
  color: var(--ink-3);
  font-size: 14px;
  font-weight: 600;
  transition: color var(--dur-fast);
}
/* 下划线从左画入、向右收走 */
nav a::after {
  content: '';
  position: absolute;
  inset: auto 0 0;
  height: 2px;
  background: var(--ink-1);
  transform: scaleX(0);
  transform-origin: right;
  transition: transform 320ms var(--ease-out), background-color var(--dur-fast);
}
nav a[aria-current]::after { background: var(--accent-vermilion); transform: none; transform-origin: left; }
@media (hover: hover) {
  nav a:hover::after { transform: none; transform-origin: left; }
}
.no { font-size: 12px; font-variant-numeric: tabular-nums; transition: color var(--dur-fast); }
nav a:hover, nav a[aria-current] { color: var(--ink-1); }
nav a[aria-current] .no { color: var(--accent-vermilion); }
.account { margin-left: auto; }
.account button {
  min-height: 36px;
  padding: 0;
  gap: 8px;
  border: 0;
  background: none;
  color: var(--ink-1);
  font-size: 14px;
  cursor: pointer;
}
.account button:hover .name { text-decoration: underline; text-underline-offset: 5px; }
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
.inset { padding-block: 32px 72px; }
main:focus { outline: none; }
.v5-page-enter-active { transition: opacity 220ms var(--ease-out), transform 220ms var(--ease-out); }
.v5-page-leave-active { transition: opacity 180ms var(--ease-out); }
.v5-page-enter-from { opacity: 0; transform: translateY(8px); }
.v5-page-leave-to { opacity: 0; }
@media (max-width: 850px) {
  .mast-inner { flex-wrap: wrap; align-content: space-between; padding-top: 8px; }
  nav {
    order: 1;
    flex: 0 0 100%;
    height: 42px;
    margin: 0;
    gap: 6px;
    justify-content: space-between;
    overflow-x: auto;
    scrollbar-width: none;
  }
  nav a { gap: 4px; font-size: 13px; outline-offset: -2px; }
  .no { font-size: 11px; }
}
</style>
