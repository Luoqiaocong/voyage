<script setup lang="ts">
/**
 * 高德地图路书（一期）：分天切换、彩色编号气泡、折线、深色皮肤、一键导航。
 *
 * - JS API Key 走 VITE_AMAP_JS_KEY（构建时注入）；安全密钥不进前端，
 *   由入口层 Caddy 的 /_AMapService/ 代理拼接（见 deploy/Caddyfile）。
 * - 没配 Key 或行程没有任何坐标时整块不渲染，页面保持原样。
 * - 卡片联动：父组件传 activeKey（`${day_no}-${index}`）高亮对应标点，
 *   点击标点 emit('select', key) 让父组件滚动到卡片。
 */
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import type { ItineraryPlan } from '@/api/itinerary'

const props = withDefaults(defineProps<{
  plan: ItineraryPlan
  activeKey?: string | null
}>(), { activeKey: null })

const emit = defineEmits<{ (e: 'select', key: string): void }>()

interface MapPoint {
  key: string
  dayNo: number
  index: number
  name: string
  kind: string
  lng: number
  lat: number
  address?: string | null
  poiId?: string | null
}

const KIND_COLOR: Record<string, string> = {
  attraction: '#1d6fe0',
  restaurant: '#f59e0b',
  hotel: '#16a34a',
  transport: '#0284c7',
  rest: '#64748b'
}

const points = computed<MapPoint[]>(() => {
  const out: MapPoint[] = []
  for (const day of props.plan.daily_plans ?? []) {
    ;(day.activities ?? []).forEach((act, i) => {
      if (act.lng == null || act.lat == null) return
      out.push({
        key: `${day.day_no}-${i}`,
        dayNo: day.day_no,
        index: out.filter((p) => p.dayNo === day.day_no).length + 1,
        name: act.name,
        kind: act.kind,
        lng: act.lng,
        lat: act.lat,
        address: act.address,
        poiId: act.poi_id
      })
    })
  }
  return out
})

const dayNos = computed(() => [...new Set(points.value.map((p) => p.dayNo))])
const selectedDay = ref<number | 'all'>('all')
const visiblePoints = computed(() =>
  selectedDay.value === 'all'
    ? points.value
    : points.value.filter((p) => p.dayNo === selectedDay.value)
)

const amapKey = (import.meta.env.VITE_AMAP_JS_KEY as string | undefined)?.trim()
const enabled = computed(() => Boolean(amapKey) && points.value.length > 0)

const mapEl = ref<HTMLElement | null>(null)
const loadError = ref(false)
let map: any = null
let overlays: any[] = []
let themeObserver: MutationObserver | null = null

function isDark(): boolean {
  return document.documentElement.dataset.theme === 'dark'
}

function loadAmap(): Promise<any> {
  const w = window as any
  if (w.AMap) return Promise.resolve(w.AMap)
  if (w.__amapLoading) return w.__amapLoading
  // 安全密钥走 nginx 代理拼接，前端只声明代理路径
  w._AMapSecurityConfig = { serviceHost: `${window.location.origin}/_AMapService` }
  w.__amapLoading = new Promise((resolve, reject) => {
    const script = document.createElement('script')
    script.src = `https://webapi.amap.com/maps?v=2.0&key=${encodeURIComponent(amapKey!)}`
    script.onload = () => resolve((window as any).AMap)
    script.onerror = reject
    document.head.appendChild(script)
  })
  return w.__amapLoading
}

function navUrl(p: MapPoint): string {
  const params = new URLSearchParams({
    to: `${p.lng},${p.lat},${p.name}`,
    mode: 'car',
    src: 'voyage',
    coordinate: 'gaode',
    callnative: '1'
  })
  if (p.poiId) params.set('poiid', p.poiId)
  return `https://uri.amap.com/navigation?${params.toString()}`
}

function escHtml(s: string): string {
  return s
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

function openPointInfo(AMap: any, p: MapPoint) {
  if (!map || !AMap) return
  const info = new AMap.InfoWindow({
    content: `<div class="amap-info"><b>${escHtml(p.name)}</b>${
      p.address ? `<p>${escHtml(p.address)}</p>` : ''
    }<a href="${navUrl(p)}" target="_blank" rel="noopener">高德导航</a></div>`,
    offset: new AMap.Pixel(0, -18)
  })
  info.open(map, [p.lng, p.lat])
}

function focusPoint(p: MapPoint) {
  emit('select', p.key)
  const AMap = (window as any).AMap
  if (map && AMap) {
    map.setZoomAndCenter(15, [p.lng, p.lat], false, 260)
    openPointInfo(AMap, p)
  }
}

async function render() {
  if (!enabled.value || !mapEl.value) return
  try {
    const AMap = await loadAmap()
    if (!map) {
      map = new AMap.Map(mapEl.value, {
        zoom: 12,
        mapStyle: isDark() ? 'amap://styles/dark' : 'amap://styles/whitesmoke'
      })
      themeObserver = new MutationObserver(() => {
        map?.setMapStyle(isDark() ? 'amap://styles/dark' : 'amap://styles/whitesmoke')
      })
      themeObserver.observe(document.documentElement, {
        attributes: true,
        attributeFilter: ['data-theme']
      })
    }
    map.remove(overlays)
    overlays = []
    const pts = visiblePoints.value
    // 按天折线（全部模式下每天一条，避免跨天乱连）
    for (const dayNo of [...new Set(pts.map((p) => p.dayNo))]) {
      const dayPts = pts.filter((p) => p.dayNo === dayNo)
      if (dayPts.length < 2) continue
      const line = new AMap.Polyline({
        path: dayPts.map((p) => [p.lng, p.lat]),
        strokeColor: '#1d6fe0',
        strokeWeight: 4,
        strokeOpacity: 0.75,
        showDir: true,
        lineJoin: 'round'
      })
      overlays.push(line)
    }
    for (const p of pts) {
      const color = KIND_COLOR[p.kind] ?? '#1d6fe0'
      const active = props.activeKey === p.key
      const marker = new AMap.Marker({
        position: [p.lng, p.lat],
        title: p.name,
        content: `<div class="amap-pin${active ? ' is-active' : ''}" style="background:${color}">${p.index}</div>`,
        offset: new AMap.Pixel(-14, -14)
      })
      marker.on('click', () => {
        emit('select', p.key)
        openPointInfo(AMap, p)
      })
      overlays.push(marker)
    }
    map.add(overlays)
    if (overlays.length) map.setFitView(overlays, false, [40, 40, 40, 40])
  } catch {
    loadError.value = true
  }
}

// flush: 'post' + 监听 mapEl：老行程异步补齐坐标后 enabled 由 false 变 true，
// 需等 <div ref="mapEl"> 挂载进 DOM 再初始化地图，避免空框白屏
watch([visiblePoints, () => props.activeKey, mapEl], render, { flush: 'post' })
onMounted(render)
onUnmounted(() => {
  themeObserver?.disconnect()
  map?.destroy?.()
  map = null
})
</script>

<template>
  <section v-if="enabled && !loadError" class="imap card" aria-label="行程地图">
    <header class="imap__head">
      <h2 class="imap__title">行程地图</h2>
      <div class="imap__days" role="tablist" aria-label="按天查看地图">
        <button
          type="button"
          class="imap__day"
          :class="{ 'is-active': selectedDay === 'all' }"
          @click="selectedDay = 'all'"
        >全部</button>
        <button
          v-for="d in dayNos"
          :key="d"
          type="button"
          class="imap__day"
          :class="{ 'is-active': selectedDay === d }"
          @click="selectedDay = d"
        >Day {{ d }}</button>
      </div>
    </header>
    <div ref="mapEl" class="imap__canvas"></div>
    <ul class="imap__list">
      <li v-for="p in visiblePoints" :key="p.key">
        <button type="button" class="imap__item" @click="focusPoint(p)">
          <span class="imap__no" :style="{ background: KIND_COLOR[p.kind] ?? '#1d6fe0' }">{{ p.index }}</span>
          <span class="imap__name">{{ p.name }}</span>
        </button>
        <a class="imap__nav" :href="navUrl(p)" target="_blank" rel="noopener">导航</a>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.imap { padding: 18px; margin-bottom: 16px; }
.imap__head {
  display: flex; flex-wrap: wrap; align-items: center;
  justify-content: space-between; gap: 10px; margin-bottom: 12px;
}
.imap__title { font-size: 1rem; font-weight: 700; }
.imap__days { display: flex; flex-wrap: wrap; gap: 6px; }
.imap__day {
  padding: 4px 12px; border-radius: 999px; font-size: 0.8rem;
  border: 1px solid var(--border); background: var(--panel); color: var(--text2);
  cursor: pointer;
}
.imap__day.is-active { background: var(--primary-soft); color: var(--prim); border-color: transparent; }
.imap__canvas { height: 380px; border-radius: 14px; overflow: hidden; }
.imap__list {
  list-style: none; margin: 12px 0 0; padding: 0;
  display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 8px;
}
.imap__list li { display: flex; align-items: center; gap: 8px; }
.imap__item {
  display: flex; align-items: center; gap: 8px; flex: 1; min-width: 0;
  background: none; border: none; cursor: pointer; text-align: left; color: var(--text);
  font-size: 0.86rem; padding: 4px 0;
}
.imap__no {
  flex: none; width: 22px; height: 22px; border-radius: 50%;
  color: #fff; font-size: 0.72rem; font-weight: 700;
  display: inline-flex; align-items: center; justify-content: center;
}
.imap__name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.imap__nav { flex: none; font-size: 0.78rem; color: var(--prim); }
@media (max-width: 720px) { .imap__canvas { height: 300px; } }
</style>

<style>
/* 高德 Marker content 不在组件作用域内，编号气泡样式放全局 */
.amap-pin {
  width: 28px; height: 28px; border-radius: 50%;
  color: #fff; font-size: 13px; font-weight: 700;
  display: flex; align-items: center; justify-content: center;
  border: 2px solid #fff; box-shadow: 0 2px 8px rgba(0, 0, 0, 0.35);
  cursor: pointer;
}
.amap-pin.is-active { transform: scale(1.25); }
.amap-info { font-size: 13px; line-height: 1.5; }
.amap-info p { color: #666; margin: 2px 0; }
</style>
