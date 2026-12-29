<template>
  <div class="entrance">
    <section class="plate" aria-labelledby="system-title">
      <p class="brand"><BrandMark />多边外交</p>
      <h1 id="system-title">每一份会议承诺<br>都有人盯到底</h1>
      <p class="line">国际会议与外交活动管理系统</p>
      <!-- 只作陈列：不接收指针与焦点 -->
      <div v-if="wide" class="showcase" inert aria-hidden="true"><EarthGlobe :home="[72, -4]" :hosts="HOSTS" :routes="SILK_ROADS" :spin="spin" /></div>
    </section>

    <main class="desk">
      <div class="card v5-rise" :style="{ '--v5-i': 4 }">
        <h2>登录</h2>
        <el-form ref="formRef" :model="form" :rules="rules" label-position="top" hide-required-asterisk @submit.prevent="onSubmit">
          <el-form-item label="账号" prop="username">
            <el-input id="login-username" v-model="form.username" placeholder="请输入用户名" autocomplete="username" />
          </el-form-item>
          <el-form-item label="密码" prop="password">
            <el-input id="login-password" v-model="form.password" type="password" show-password placeholder="请输入密码" autocomplete="current-password" />
          </el-form-item>
          <el-button class="submit" type="primary" native-type="submit" :loading="loading">登录系统</el-button>
        </el-form>

        <div v-if="!isPublic" class="demo" role="group" aria-labelledby="demo-title">
          <h3 id="demo-title">课程答辩演示账号</h3>
          <button v-for="r in demoRoles" :key="r.username" type="button" :aria-pressed="form.username === r.username" @click="fill(r.username, r.password)">
            <strong>{{ r.username }}</strong>
            <span>{{ r.label }}，{{ r.hint }}</span>
            <small>{{ form.username === r.username ? '已填入' : '填入' }}</small>
          </button>
        </div>
      </div>
    </main>
  </div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import BrandMark from '@/components/BrandMark.vue'
import EarthGlobe from '@/components/EarthGlobe.vue'
import { SILK_ROADS } from '@/utils/silkRoads'

// 登录前读不到会议数据，陈列用的地球按演示数据里的主办国上色
const HOSTS = { CHN: 2, IND: 2, KAZ: 2, USA: 2, BRA: 2, ZAF: 2, RUS: 1, TUR: 1, AZE: 1, ARE: 1, ETH: 1, COG: 1, GBR: 1, KOR: 1, LAO: 1, MYS: 1, IDN: 1, PER: 1 }
const spin = !window.matchMedia('(prefers-reduced-motion: reduce)').matches

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()
const loading = ref(false)
const formRef = ref(null)

const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }]
}

// 公网部署时构建参数 VITE_PUBLIC_DEPLOY=1：不预填、不展示演示账号
const isPublic = import.meta.env.VITE_PUBLIC_DEPLOY === '1'

const form = reactive({
  username: isPublic ? '' : 'admin',
  password: isPublic ? '' : 'Admin@2026'
})

const demoRoles = isPublic ? [] : [
  { username: 'admin', password: 'Admin@2026', label: '管理员', hint: '全部权限' },
  { username: 'diplomat', password: 'Diplomat@2026', label: '外交官', hint: '可录入更新' },
  { username: 'analyst', password: 'Analyst@2026', label: '分析员', hint: '只读研判' }
]

const fill = (u, p) => {
  form.username = u
  form.password = p
  formRef.value?.clearValidate()
  pulse()
}

// 填入演示账号时，两个输入框先后闪一下墨线并轻压回弹到位。红色留给校验错误
const reduced = window.matchMedia('(prefers-reduced-motion: reduce)')
const pulse = () => {
  if (reduced.matches) return
  ;['login-username', 'login-password'].forEach((id, i) => {
    document.getElementById(id)?.closest('.el-input__wrapper')?.animate(
      { boxShadow: ['0 0 0 2px #111c30 inset', '0 0 0 2px #111c30 inset', '0 0 0 1px #b9c1cc inset'], backgroundColor: ['#e9edf2', '#ffffff'], transform: ['scale(.985)', 'none'] },
      { duration: 380, delay: i * 70, easing: 'cubic-bezier(.16, 1, .3, 1)', fill: 'backwards' }
    )
  })
}

const onSubmit = async () => {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return
  loading.value = true
  try {
    await auth.login(form.username.trim(), form.password)
    ElMessage.success('登录成功，欢迎进入多边外交治理平台')
    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : ''
    router.push(redirect.startsWith('/') && !redirect.startsWith('//') && !redirect.startsWith('/login') ? redirect : '/dashboard')
  } catch {
    // 错误提示由 http 拦截器统一处理
  } finally {
    loading.value = false
  }
}

// ---------- 陈列地球仪 ----------
// 窄屏不渲染，省去影像下载
const query = window.matchMedia('(min-width: 900px)')
const wide = ref(query.matches)
const syncWide = () => (wide.value = query.matches)
onMounted(() => query.addEventListener('change', syncWide))
onBeforeUnmount(() => query.removeEventListener('change', syncWide))
</script>

<style scoped>
.entrance { display: grid; grid-template-columns: minmax(0, 1fr) minmax(420px, 500px); min-height: 100dvh; background: var(--bg-page); overflow: hidden; }

/* ---------- 左：主张与半露的地球 ---------- */
.plate { position: relative; padding: 20px 36px; overflow: hidden; }
.brand { display: flex; align-items: center; gap: 12px; min-height: 32px; font-size: 18px; font-weight: 900; letter-spacing: .02em; }
.brand .brand-mark { font-size: 32px; }
h1 { position: relative; z-index: 1; margin-top: clamp(32px, 9dvh, 96px); font-size: clamp(44px, 5vw, 76px); font-weight: 900; line-height: 1.22; letter-spacing: -.01em; }
.line { position: relative; z-index: 1; margin-top: 16px; color: var(--ink-2); font-size: 18px; }
/* 地球从底边升起，只露出上半 */
.showcase { position: absolute; inset: 44% 0 0 0; overflow: hidden; }
.showcase > * { position: absolute; top: 0; left: 50%; width: max(112%, 118dvh); transform: translateX(-46%); }

/* ---------- 右：登录 ---------- */
.desk { display: grid; place-items: center; padding: 32px clamp(28px, 3.4vw, 52px); border-left: 1px solid var(--ink-1); }
.card { width: 100%; }
h2 { margin-bottom: 26px; font-size: 32px; font-weight: 900; line-height: 1.2; }
.card :deep(.el-form-item) { margin-bottom: 24px; }
.card :deep(.el-form-item__label) { margin-bottom: 6px; color: var(--ink-2); font-size: 15px; line-height: 22px; }
.card :deep(.el-input__wrapper) { min-height: 50px; padding-inline: 14px; border-radius: 2px; box-shadow: 0 0 0 1px var(--border-strong) inset; }
.card :deep(.el-input__wrapper:hover) { box-shadow: 0 0 0 1px #74849a inset; }
.card :deep(.el-input__wrapper.is-focus) { box-shadow: 0 0 0 2px var(--ink-1) inset; }
.card :deep(.is-error .el-input__wrapper) { box-shadow: 0 0 0 1px var(--accent-overdue) inset; }
.card :deep(.el-input__inner) { font-size: 16px; }
.submit { width: 100%; height: 50px; margin-top: 4px; border-radius: 2px; font-size: 16px; font-weight: 700; }

.demo { margin-top: 40px; }
.demo h3 { padding-bottom: 10px; border-bottom: 1px solid var(--ink-1); font-size: 15px; font-weight: 700; }
.demo button {
  position: relative;
  display: grid;
  grid-template-columns: 84px 1fr auto;
  align-items: baseline;
  width: 100%;
  padding: 13px 0;
  border: 0;
  background: none;
  color: var(--ink-1);
  font-size: 15px;
  text-align: left;
  cursor: pointer;
  transition: transform var(--dur-fast) var(--ease-out);
}
.demo button:active { transform: translateY(1px); }
.demo button + button { border-top: 1px solid var(--border-hair); }
.demo span { color: var(--ink-2); }
.demo small { color: var(--ink-3); font-size: 14px; }
.demo [aria-pressed=true] small { color: var(--ink-1); font-weight: 600; }
.demo button:hover small { color: var(--ink-1); text-decoration: underline; text-underline-offset: 4px; }

@media (max-width: 899px) {
  .entrance { grid-template-columns: minmax(0, 1fr); align-content: start; }
  .plate { padding: 20px clamp(16px, 5vw, 48px) 0; }
  h1 { margin-top: 20px; font-size: 34px; }
  .desk { padding: 28px clamp(16px, 5vw, 48px) 40px; border-left: 0; }
}
@media (max-height: 740px) and (min-width: 900px) {
  h2 { margin-bottom: 14px; }
  .demo { margin-top: 20px; }
  .demo button { padding: 10px 0; }
}
</style>
