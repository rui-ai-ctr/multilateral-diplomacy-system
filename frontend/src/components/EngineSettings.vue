<template>
  <section class="engine-pane" aria-labelledby="engine-title">
    <div class="engine-head">
      <h2 id="engine-title">解析引擎</h2>
      <span class="engine-state" :class="{ on: config?.configured }">{{ config?.configured ? '已接入' : '内置规则' }}</span>
    </div>

    <div class="engine-body">
      <p v-if="config?.configured" class="engine-line">
        当前由 <strong>{{ config.engine }}</strong> 解析，密钥 <code>{{ config.masked_key }}</code>
      </p>
      <p v-else class="engine-line">
        现在不填密钥也能解析，由内置规则直接生成结果。接入 DeepSeek 后，识别会更完整、准确。
      </p>

      <el-form v-if="auth.isAdmin" label-position="top" :disabled="saving" @submit.prevent="save">
        <el-form-item label="DeepSeek API 密钥">
          <el-input
            v-model="form.api_key"
            type="password"
            show-password
            autocomplete="off"
            :placeholder="config?.configured ? '不更换密钥可留空' : 'sk-…'"
          />
        </el-form-item>
        <el-form-item label="模型">
          <el-select v-model="form.model">
            <el-option v-for="m in config?.models || [form.model]" :key="m" :label="m" :value="m" />
          </el-select>
        </el-form-item>
        <div class="engine-checks">
          <el-checkbox v-model="form.thinking">深度思考（更慢，适合长公报）</el-checkbox>
          <el-checkbox v-model="form.remember">记住密钥（以未加密文件存在运行本系统的电脑上）</el-checkbox>
        </div>
        <p v-if="error" class="engine-msg bad" role="alert">{{ error }}</p>
        <p v-else-if="message" class="engine-msg" role="status">{{ message }}</p>
        <div class="engine-actions">
          <el-button type="primary" native-type="submit" :loading="saving">
            {{ saving ? '正在验证…' : config?.configured ? '验证并更新' : '验证并连接' }}
          </el-button>
          <el-button v-if="config?.configured" @click="remove">移除密钥</el-button>
          <a href="https://platform.deepseek.com/api_keys" target="_blank" rel="noopener">获取密钥</a>
        </div>
      </el-form>
      <p v-else class="engine-line">密钥由管理员（admin）登录后填写。</p>
    </div>
  </section>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import http from '@/api/http'
import { useAuthStore } from '@/stores/auth'

const emit = defineEmits(['change'])
const auth = useAuthStore()
const config = ref(null)
const form = reactive({ api_key: '', model: 'deepseek-flash', thinking: false, remember: false })
const saving = ref(false)
const error = ref('')
const message = ref('')

const apply = (data) => {
  config.value = data
  form.model = data.models.includes(data.model) ? data.model : data.models[0]
  form.thinking = data.thinking
  form.remember = data.source === 'file'
  emit('change', data)
}

const reason = (err) => {
  const detail = err.response?.data?.detail
  return typeof detail === 'string' ? detail : '操作没有成功，请检查系统是否还在运行'
}

const run = async (request, done) => {
  if (saving.value) return
  saving.value = true
  error.value = message.value = ''
  try {
    const data = await request()
    form.api_key = ''
    apply(data)
    message.value = done(data)
  } catch (err) {
    error.value = reason(err)
  } finally {
    saving.value = false
  }
}

const save = () =>
  run(
    () => http.put('/ai-parser/config', { ...form }, { silent: true }),
    (d) => `连接成功${d.balance ? `，账户余额 ${d.balance}` : ''}${d.available ? '' : '。余额不足，暂时无法调用，请先充值'}`
  )

const remove = () =>
  run(() => http.delete('/ai-parser/config', { silent: true }), () => '密钥已移除，改用内置规则')

onMounted(async () => {
  try {
    apply(await http.get('/ai-parser/config', { silent: true }))
  } catch (err) {
    error.value = reason(err)
  }
})
</script>

<style scoped>
.engine-pane { background: var(--bg-surface); border: 1px solid var(--border-hair); border-top-color: var(--border-strong); border-radius: var(--radius-bento); }
.engine-head { display: flex; align-items: center; justify-content: space-between; padding: 14px 20px; border-bottom: 1px solid var(--border-hair); }
.engine-head h2 { margin: 0; font-size: 15px; font-weight: 700; }
.engine-state { padding: 2px 8px; border-radius: 4px; background: var(--bg-rail); font-size: 12px; font-weight: 600; color: var(--ink-2); }
.engine-state.on { background: var(--accent-done); color: #fff; }
.engine-body { padding: 18px 20px 20px; }
.engine-line { margin: 0 0 16px; font-size: 13px; line-height: 1.7; color: var(--ink-2); }
.engine-line:last-child { margin-bottom: 0; }
.engine-line code { font-size: 12px; }
.engine-checks { display: grid; gap: 4px; margin-bottom: 14px; }
.engine-checks :deep(.el-checkbox) { height: auto; margin: 0; align-items: flex-start; white-space: normal; }
.engine-checks :deep(.el-checkbox__input) { margin-top: 4px; }
.engine-checks :deep(.el-checkbox__label) { font-size: 13px; line-height: 1.6; }
.engine-msg { margin: 0 0 14px; font-size: 13px; line-height: 1.6; color: var(--ink-1); font-weight: 500; }
.engine-msg.bad { color: var(--accent-overdue); }
.engine-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 12px; }
.engine-actions .el-button { margin: 0; }
.engine-actions a { font-size: 13px; color: var(--accent-ocean); }
</style>
