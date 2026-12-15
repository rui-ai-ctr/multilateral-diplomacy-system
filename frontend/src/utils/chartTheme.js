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
  strong: '#cbcbc4',
  primary: ink('ink-1'),
  secondary: ink('ink-2'),
  muted: ink('ink-3'),
  accent: ink('ink-1'),
  red: ink('accent-vermilion'),
  redTint: '#fdf0ec',
  amber: ink('accent-amber')
}

// 炭黑、朱红、石墨三色之外不再加色相，同图多系列靠线型与标记区分，见 SERIES_MARKS。
// 赭石只表示临期，不用作系列色。
export const SERIES_PALETTE = ['#0B0B0C', '#E63312', '#6E6E6A', '#2E2E30']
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
  extraCssText: 'border-radius:14px;box-shadow:0 2px 6px rgba(11,11,12,.05),0 16px 40px rgba(11,11,12,.12);font-variant-numeric:tabular-nums;',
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

// ---------- 世界地图 ----------
// Equal Earth 等积投影（Šavrič、Patterson、Jenny，2018）：各国面积可比，
// 高纬国家不会像经纬度直铺那样被横向拉宽。
const A = [1.340264, -0.081106, 0.000893, 0.003796]
const M = Math.sqrt(3) / 2
const RAD = Math.PI / 180


// 在宽 960、高 420 的坐标系中，统一投影国界、经纬线与主办国坐标。
export const project = ([lng, lat]) => {
  const t = Math.asin(M * Math.sin(lat * RAD))
  const t2 = t * t
  const t6 = t2 * t2 * t2
  const y = t * (A[0] + A[1] * t2 + t6 * (A[2] + A[3] * t2))
  const dy = A[0] + 3 * A[1] * t2 + t6 * (7 * A[2] + 9 * A[3] * t2)
  return [480 + 165 * lng * RAD * Math.cos(t) / (M * dy), 233 - 165 * y]
}

const line = (points) => 'M' + points.map((p) => project(p).map((v) => v.toFixed(2)).join(',')).join('L')

export const graticule = [
  ...Array.from({ length: 25 }, (_, i) => line(Array.from({ length: 91 }, (_, j) => [(i - 12) * 20, 2 * j - 90]))),
  ...Array.from({ length: 9 }, (_, i) => line([[-240, i * 20 - 80], [240, i * 20 - 80]]))
].join('')

// 离线地图只转换一次。网络错误不缓存，以便手动刷新后重试。
let atlas
export const loadAtlas = async () => {
  if (atlas) return atlas
  const response = await fetch('/geo/world.json')
  if (!response.ok) throw new Error(`world.json ${response.status}`)
  const { features } = await response.json()
  atlas = features.map(({ properties, geometry }) => {
    const polygons = geometry.type === 'Polygon' ? [geometry.coordinates] : geometry.coordinates
    return { name: properties.name, path: polygons.flat().map((ring) => line(ring) + 'Z').join('') }
  })
  return atlas
}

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
