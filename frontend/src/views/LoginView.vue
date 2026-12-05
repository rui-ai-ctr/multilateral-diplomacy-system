<template>
  <div class="login-wrapper">
    <div class="login-card">
      <div class="login-header">
        <div class="emblem">🌐</div>
        <h1>多边外交视角下国际会议与外交活动管理系统</h1>
        <p>V2.0 全链路溯源 · 离线全球治理大屏 · AI 公报拆解 · 红黄绿灯履约风控</p>
      </div>

      <el-form :model="form" @submit.prevent="onSubmit" label-position="top">
        <el-form-item label="账号">
          <el-input v-model="form.username" placeholder="请输入用户名" size="large" prefix-icon="User" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input
            v-model="form.password"
            type="password"
            show-password
            placeholder="请输入密码"
            size="large"
            prefix-icon="Lock"
          />
        </el-form-item>
        <el-button type="primary" size="large" :loading="loading" native-type="submit" style="width: 100%; margin-top: 6px">
          登录系统
        </el-button>
      </el-form>

      <div class="quick-accounts">
        <div class="quick-title">答辩演示快捷角色（RBAC 权限体验）：</div>
        <div class="quick-btns">
          <el-button size="small" type="danger" plain @click="fill('admin', 'Admin@2026')">管理员 admin</el-button>
          <el-button size="small" type="warning" plain @click="fill('diplomat', 'Diplomat@2026')">外交官 diplomat</el-button>
          <el-button size="small" type="info" plain @click="fill('analyst', 'Analyst@2026')">分析员 analyst</el-button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const auth = useAuthStore()
const loading = ref(false)

const form = reactive({
  username: 'admin',
  password: 'Admin@2026'
})

const fill = (u, p) => {
  form.username = u
  form.password = p
}

const onSubmit = async () => {
  loading.value = true
  try {
    await auth.login(form.username, form.password)
    ElMessage.success('登录成功，欢迎进入多边外交治理平台')
    router.push('/dashboard')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-wrapper {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: radial-gradient(circle at 20% 20%, #103263 0%, #071426 65%, #030a14 100%);
  padding: 20px;
}

.login-card {
  width: 440px;
  max-width: 100%;
  background: rgba(13, 33, 61, 0.92);
  border: 1px solid rgba(56, 189, 248, 0.35);
  border-radius: 14px;
  padding: 32px 30px;
  box-shadow: 0 24px 60px rgba(0, 0, 0, 0.55);
  color: #f8fafc;
}

.login-header {
  text-align: center;
  margin-bottom: 24px;
}

.emblem {
  font-size: 40px;
  margin-bottom: 8px;
}

.login-header h1 {
  margin: 0;
  font-size: 19px;
  line-height: 1.4;
  color: #f8fafc;
}

.login-header p {
  margin: 8px 0 0;
  font-size: 12px;
  color: #7dd3fc;
}

:deep(.el-form-item__label) {
  color: #cbd5e1;
}

.quick-accounts {
  margin-top: 20px;
  padding-top: 16px;
  border-top: 1px dashed rgba(148, 163, 184, 0.25);
}

.quick-title {
  font-size: 12px;
  color: #94a3b8;
  margin-bottom: 10px;
}

.quick-btns {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
</style>
