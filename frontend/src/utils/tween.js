import { ref, watch, onBeforeUnmount } from 'vue'

/**
 * Smoothly interpolates numeric display values with cubic ease-out,
 * respecting prefers-reduced-motion.
 */
export function useTweenNumber(sourceGetter, duration = 360) {
  const display = ref(Number(sourceGetter()) || 0)
  let rafId = 0

  const stop = () => {
    if (rafId) {
      cancelAnimationFrame(rafId)
      rafId = 0
    }
  }

  watch(
    sourceGetter,
    (nextVal) => {
      const target = Number(nextVal) || 0
      const reduced = typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
      if (reduced || duration <= 0) {
        stop()
        display.value = target
        return
      }
      const start = display.value
      const diff = target - start
      if (diff === 0) return
      stop()
      const t0 = performance.now()
      const step = (now) => {
        const p = Math.min(1, (now - t0) / duration)
        const eased = 1 - Math.pow(1 - p, 3)
        display.value = Math.round(start + diff * eased)
        if (p < 1) {
          rafId = requestAnimationFrame(step)
        } else {
          display.value = target
          rafId = 0
        }
      }
      rafId = requestAnimationFrame(step)
    },
    { immediate: true }
  )

  onBeforeUnmount(stop)
  return display
}
