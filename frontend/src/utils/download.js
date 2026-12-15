import { ElMessage } from 'element-plus'

const TOKEN_KEY = 'diplomacy_token'

const parseFilename = (disposition) => {
  if (!disposition) return ''
  const star = disposition.match(/filename\*=UTF-8''([^;]+)/i)
  if (star) return decodeURIComponent(star[1])
  const plain = disposition.match(/filename="?([^";]+)"?/i)
  return plain ? plain[1] : ''
}

const readErrorDetail = async (resp) => {
  try {
    const data = await resp.json()
    return typeof data.detail === 'string' ? data.detail : ''
  } catch {
    return ''
  }
}

/**
 * 带鉴权的文件下载：校验响应状态，失败时提示错误而不是保存损坏文件。
 * @returns {Promise<boolean>} 是否下载成功
 */
export async function downloadFile(url, fallbackName) {
  const token = localStorage.getItem(TOKEN_KEY)
  let resp
  try {
    resp = await fetch(url, { headers: token ? { Authorization: `Bearer ${token}` } : {} })
  } catch {
    ElMessage.error('网络异常，文件下载失败，请检查后端服务是否启动')
    return false
  }

  if (!resp.ok) {
    const detail = await readErrorDetail(resp)
    if (resp.status === 401) {
      ElMessage.error('登录已过期，请重新登录后再下载')
      localStorage.removeItem(TOKEN_KEY)
      localStorage.removeItem('diplomacy_user')
      setTimeout(() => (window.location.href = '/login'), 800)
    } else if (resp.status === 403) {
      ElMessage.error(detail || '权限不足，无法下载该文件')
    } else if (resp.status === 404) {
      ElMessage.error(detail || '下载资源不存在')
    } else {
      ElMessage.error(detail || `服务器错误（${resp.status}），文件生成失败`)
    }
    return false
  }

  const blob = await resp.blob()
  const href = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = href
  a.download = parseFilename(resp.headers.get('Content-Disposition')) || fallbackName
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(href), 1000)
  return true
}
