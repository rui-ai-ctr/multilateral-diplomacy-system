<template>
  <div class="entrance">
    <section class="plate" aria-labelledby="system-title">
      <h1 id="system-title" class="v5-rise"><span aria-hidden="true"><i></i>00 /</span>多边外交<br />履约系统</h1>
      <p class="line v5-rise" :style="{ '--v5-i': 2 }">每一场峰会的承诺，都追到落实那一步。</p>
      <!-- 只作陈列：不接收指针与焦点 -->
      <div v-if="wide" class="showcase v5-rise" :style="{ '--v5-i': 3 }" inert aria-hidden="true">
        <DaylightGlobe3D class="globe" :route="ROUTE" :home="[60, 24]" />
      </div>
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

        <div class="demo" role="group" aria-labelledby="demo-title">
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
import DaylightGlobe3D from '@/components/DaylightGlobe3D.vue'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()
const loading = ref(false)
const formRef = ref(null)

const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }]
}

const form = reactive({
  username: 'admin',
  password: 'Admin@2026'
})

const demoRoles = [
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

// 填入演示账号时，两个输入框先后闪一下墨线并轻压回弹到位。朱红留给校验错误
const reduced = window.matchMedia('(prefers-reduced-motion: reduce)')
const pulse = () => {
  if (reduced.matches) return
  ;['login-username', 'login-password'].forEach((id, i) => {
    document.getElementById(id)?.closest('.el-input__wrapper')?.animate(
      { boxShadow: ['0 0 0 2px #0b0b0c inset', '0 0 0 2px #0b0b0c inset', '0 0 0 1px #cbcbc4 inset'], backgroundColor: ['#ecece7', '#ffffff'], transform: ['scale(.985)', 'none'] },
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
// 登录前没有业务数据，航线取四地联合国驻地：纽约、日内瓦、维也纳、内罗毕
const ROUTE = [[-74.01, 40.71], [6.14, 46.2], [16.37, 48.21], [36.82, -1.29]]
// 窄屏不渲染，省去地图下载
const query = window.matchMedia('(min-width: 900px)')
const wide = ref(query.matches)
const syncWide = () => (wide.value = query.matches)
onMounted(() => query.addEventListener('change', syncWide))
onBeforeUnmount(() => query.removeEventListener('change', syncWide))
</script>

<style scoped>
.entrance { display: grid; grid-template-columns: minmax(0, 7fr) minmax(440px, 5fr); min-height: 100dvh; }

/* ---------- 左：白色陈列面 ---------- */
.plate { position: relative; overflow: hidden; padding: 40px clamp(32px, 4vw, 72px); background: var(--bg-surface); }
h1 { position: relative; z-index: 1; font-size: clamp(40px, 5.6vw, 92px); font-weight: 700; line-height: 1.12; letter-spacing: -.03em; }
h1 span { display: flex; align-items: baseline; gap: .24em; }
h1 i { width: .7em; height: .7em; background: var(--accent-vermilion); }
.line { position: relative; z-index: 1; margin-top: 20px; color: var(--ink-2); font-size: 16px; }
/* 地球仪比版面大，从右下角裁出，标题落在留白处 */
.showcase { position: absolute; right: -26%; bottom: -34%; width: min(112%, 106dvh); aspect-ratio: 1; }
.globe { width: 100%; height: 100%; }

/* ---------- 右：登录 ---------- */
.desk { display: grid; place-items: center; padding: 40px clamp(20px, 3vw, 56px); border-left: 1px solid var(--border-ink); background: var(--bg-page); }
.card { width: 100%; max-width: 420px; padding: 36px 36px 20px; border: 1px solid var(--border-ink); background: var(--bg-surface); }
h2 { margin-bottom: 24px; font-size: 28px; font-weight: 700; line-height: 1.2; }
.card :deep(.el-form-item) { margin-bottom: 22px; }
.card :deep(.el-form-item__label) { margin-bottom: 6px; color: var(--ink-2); font-size: 13px; line-height: 20px; }
.card :deep(.el-input__wrapper) { min-height: 48px; padding-inline: 14px; border-radius: 0; box-shadow: 0 0 0 1px var(--border-strong) inset; }
.card :deep(.el-input__wrapper:hover) { box-shadow: 0 0 0 1px #8c8c86 inset; }
.card :deep(.el-input__wrapper.is-focus) { box-shadow: 0 0 0 2px var(--ink-1) inset; }
.card :deep(.is-error .el-input__wrapper) { box-shadow: 0 0 0 1px var(--accent-vermilion) inset; }
.card :deep(.el-input__inner) { font-size: 15px; }
.submit { width: 100%; height: 48px; margin-top: 4px; border-radius: 0; font-size: 15px; font-weight: 700; }

.demo { margin-top: 32px; }
.demo h3 { padding-bottom: 10px; border-bottom: 1px solid var(--border-ink); font-size: 13px; font-weight: 700; }
.demo button {
  position: relative;
  display: grid;
  grid-template-columns: 84px 1fr auto;
  align-items: baseline;
  width: 100%;
  padding: 12px 0;
  border: 0;
  background: none;
  color: var(--ink-1);
  font-size: 13px;
  text-align: left;
  cursor: pointer;
  transition: padding var(--dur-base) var(--ease-out), transform var(--dur-fast) var(--ease-out);
}
.demo button:active { transform: translateY(1px); }
.demo button + button { border-top: 1px solid var(--border-hair); }
.demo strong { font-size: 14px; }
.demo span { color: var(--ink-2); }
.demo small { color: var(--ink-3); font-size: 12px; }
.demo button::before { content: ''; position: absolute; inset: 0 auto 0 0; width: 3px; background: var(--accent-vermilion); transform: scaleY(0); transition: transform var(--dur-base) var(--ease-out); }
.demo [aria-pressed=true] { grid-template-columns: 70px 1fr auto; padding-left: 14px; }
.demo [aria-pressed=true]::before { transform: none; }
.demo button:hover small { color: var(--ink-1); text-decoration: underline; text-underline-offset: 4px; }

@media (max-width: 899px) {
  .entrance { grid-template-columns: minmax(0, 1fr); grid-template-rows: auto 1fr; }
  .plate { padding: 24px clamp(20px, 5vw, 48px) 28px; }
  h1 { font-size: 34px; }
  h1 br { display: none; }
  .line { margin-top: 8px; font-size: 14px; }
  .desk { align-items: start; border: 0; border-top: 1px solid var(--border-ink); padding-block: 24px 40px; }
  .card { padding: 26px 22px 12px; }
}
@media (max-height: 740px) and (min-width: 900px) {
  .desk { padding-block: 20px; }
  .card { padding-block: 24px 10px; }
  h2 { margin-bottom: 14px; }
  .demo { margin-top: 20px; }
}
</style>
