<template>
  <router-view v-if="isPublicRoute" />
  <div v-else class="layout-shell" :class="{ 'dark-mode': isDarkRoute }">
    <aside class="sidebar">
      <div class="brand" @click="router.push('/dashboard')">
        <div class="brand-badge">MD</div>
        <div class="brand-text">
          <div class="brand-title">多边外交治理系统</div>
          <div class="brand-sub">Multilateral Diplomacy V2.0</div>
        </div>
      </div>

      <nav class="nav-menu">
        <router-link
          v-for="item in navItems"
          :key="item.path"
          :to="item.path"
          class="nav-item"
          :class="{ active: isNavActive(item.path) }"
        >
          <el-icon><component :is="item.icon" /></el-icon>
          <span>{{ item.label }}</span>
        </router-link>
      </nav>

      <div class="sidebar-footer">
        <div class="user-card">
          <div class="user-name">{{ auth.user?.full_name || auth.user?.username }}</div>
          <el-tag size="small" :type="roleTagType" effect="dark">{{ roleLabel }}</el-tag>
        </div>
        <el-button size="small" plain type="info" style="width: 100%; margin-top: 8px" @click="handleLogout">
          退出登录
        </el-button>
      </div>
    </aside>

    <main class="main-content">
      <router-view />
    </main>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const isPublicRoute = computed(() => Boolean(route.meta.public))
const isDarkRoute = computed(() => Boolean(route.meta.dark))

const navItems = [
  { path: '/dashboard', label: '全球治理大屏', icon: 'DataBoard' },
  { path: '/conferences', label: '会议与机制台账', icon: 'Calendar' },
  { path: '/trace', label: '全链路溯源与简报', icon: 'Share' },
  { path: '/ai-parser', label: 'AI 公报拆解台', icon: 'MagicStick' },
  { path: '/radar', label: '机制五维雷达对比', icon: 'Compass' },
  { path: '/audit-risk', label: '红黄绿灯风险中心', icon: 'BellFilled' }
]

const isNavActive = (path) => route.path === path || route.path.startsWith(path + '/')

const roleLabel = computed(() => {
  const map = { admin: '系统管理员', diplomat: '外交官', analyst: '研究分析员' }
  return map[auth.user?.role] || auth.user?.role || '访客'
})

const roleTagType = computed(() => {
  const map = { admin: 'danger', diplomat: 'warning', analyst: 'info' }
  return map[auth.user?.role] || 'info'
})

const handleLogout = () => {
  auth.logout()
  router.push('/login')
}
</script>

<style scoped>
.layout-shell {
  display: flex;
  width: 100%;
  min-height: 100vh;
  background: #f0f4f8;
}

.layout-shell.dark-mode {
  background: #061326;
}

.sidebar {
  width: 232px;
  flex-shrink: 0;
  position: sticky;
  top: 0;
  height: 100vh;
  background: linear-gradient(180deg, #07172e 0%, #0b2447 100%);
  color: #e2e8f0;
  display: flex;
  flex-direction: column;
  border-right: 1px solid rgba(56, 189, 248, 0.2);
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 20px 16px;
  cursor: pointer;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}

.brand-badge {
  width: 36px;
  height: 36px;
  border-radius: 8px;
  background: linear-gradient(135deg, #38bdf8, #1d4ed8);
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 800;
  color: #fff;
  letter-spacing: 1px;
}

.brand-title {
  font-size: 15px;
  font-weight: 700;
  color: #f8fafc;
}

.brand-sub {
  font-size: 11px;
  color: #7dd3fc;
}

.nav-menu {
  flex: 1;
  padding: 14px 10px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 11px 14px;
  border-radius: 8px;
  color: #cbd5e1;
  text-decoration: none;
  font-size: 14px;
  transition: all 0.2s;
}

.nav-item:hover {
  background: rgba(56, 189, 248, 0.14);
  color: #ffffff;
}

.nav-item.active {
  background: linear-gradient(90deg, rgba(56, 189, 248, 0.32), rgba(29, 78, 216, 0.28));
  color: #ffffff;
  font-weight: 600;
  border-left: 3px solid #38bdf8;
}

.sidebar-footer {
  padding: 14px;
  border-top: 1px solid rgba(255, 255, 255, 0.08);
}

.user-card {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.user-name {
  font-size: 13px;
  font-weight: 600;
  color: #f1f5f9;
}

.main-content {
  flex: 1;
  min-width: 0;
  overflow-x: hidden;
}
</style>
