import * as echarts from 'echarts/core'
import { RadarChart, ScatterChart } from 'echarts/charts'
import {
  GridComponent, LegendComponent, MarkAreaComponent, MarkLineComponent, RadarComponent, TooltipComponent
} from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

echarts.use([
  CanvasRenderer, RadarChart, ScatterChart, GridComponent, LegendComponent,
  MarkAreaComponent, MarkLineComponent, RadarComponent, TooltipComponent
])

// 与工作区的 CSS 变量同步，供 Canvas 图表使用。
const tokens = getComputedStyle(document.documentElement)
const ink = (name) => tokens.getPropertyValue('--' + name).trim()

export const INK = {
  canvas: ink('bg-surface'),
  popover: ink('bg-surface'),
  mat: ink('bg-surface'),
  hair: ink('border-hair'),
  strong: ink('border-strong'),
  primary: ink('ink-1'),
  secondary: ink('ink-2'),
  muted: ink('ink-3'),
  accent: ink('ink-1'),
  done: ink('accent-done'),
  red: ink('accent-overdue'),
  redTint: ink('risk-red-tint'),
  amber: ink('accent-amber')
}

// 海蓝、林地绿、沙黄、墨色四色，同图多系列再靠线型与标记区分，见 SERIES_MARKS。
// 土红只表示逾期与高风险，不用作系列色。
export const SERIES_PALETTE = ['#2a4570', '#5b8cc4', '#8593a6', '#16263f']
export const SERIES_MARKS = [
  { color: SERIES_PALETTE[0], line: 'solid', symbol: 'circle', hollow: false },
  { color: SERIES_PALETTE[1], line: 'solid', symbol: 'rect', hollow: false },
  { color: SERIES_PALETTE[2], line: [6, 4], symbol: 'triangle', hollow: false },
  { color: SERIES_PALETTE[3], line: [2, 3], symbol: 'circle', hollow: true }
]
export const FONT_SANS = ink('font-sans')

/** 提示框：白底细线，所有图表共用 */
export const tooltipStyle = (extra = {}) => ({
  backgroundColor: INK.popover,
  borderColor: INK.hair,
  borderWidth: 1,
  padding: [10, 14],
  transitionDuration: 0,
  confine: true,
  textStyle: { color: INK.primary, fontSize: 12, fontFamily: FONT_SANS },
  extraCssText: 'border-radius:10px;box-shadow:0 2px 6px rgba(16,28,48,.08),0 16px 40px rgba(16,28,48,.18);font-variant-numeric:tabular-nums;',
  ...extra
})

/**
 * 提示框正文。标题与行值都做 HTML 转义，业务数据可以直接传入。
 * @param {string} title
 * @param {Array<{label: string, value: string|number, color?: string}>} rows color 为数值文字颜色
 */
export const tooltipHtml = (title, rows = []) => {
  const esc = (v) => echarts.format.encodeHTML(String(v ?? ''))
  const lines = rows
    .map(
      (r) =>
        `<div style="display:flex;justify-content:space-between;gap:24px;line-height:1.7">` +
        `<span style="color:${INK.muted}">${esc(r.label)}</span>` +
        `<span style="color:${r.color || INK.primary}">${esc(r.value)}</span></div>`
    )
    .join('')
  return (
    `<div style="max-width:320px;white-space:normal;font-weight:600;margin-bottom:${rows.length ? 4 : 0}px">${esc(title)}</div>` + lines
  )
}

export const legendStyle = (extra = {}) => ({
  itemWidth: 8,
  itemHeight: 8,
  itemGap: 18,
  textStyle: { color: INK.secondary, fontSize: 12, fontFamily: FONT_SANS },
  inactiveColor: INK.strong,
  ...extra
})

export const axisLabel = (extra = {}) => ({ color: INK.muted, fontSize: 12, fontFamily: FONT_SANS, ...extra })

export const axisLine = { show: true, lineStyle: { color: INK.strong, width: 1 } }

export const gridLine = { show: true, lineStyle: { color: INK.hair, width: 1 } }

echarts.registerTheme('workspace', {
  color: SERIES_PALETTE,
  backgroundColor: INK.canvas,
  textStyle: { fontFamily: FONT_SANS, color: INK.secondary }
})

const observers = new WeakMap()

/** 创建图表，并让它跟随容器尺寸变化 */
export const createChart = (el) => {
  const chart = echarts.init(el, 'workspace')
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) chart.setOption({ animation: false })
  let frame = 0
  const observer = new ResizeObserver(() => {
    cancelAnimationFrame(frame)
    frame = requestAnimationFrame(() => {
      if (!chart.isDisposed() && el.clientWidth && el.clientHeight) chart.resize()
    })
  })
  observer.observe(el)
  observers.set(chart, () => {
    cancelAnimationFrame(frame)
    observer.disconnect()
  })
  return chart
}

/** 在 onBeforeUnmount 中调用：断开监听并释放实例 */
export const disposeChart = (chart) => {
  if (!chart || chart.isDisposed()) return
  observers.get(chart)?.()
  observers.delete(chart)
  chart.dispose()
}
