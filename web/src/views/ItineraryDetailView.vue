<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppNavbar from '@/components/AppNavbar.vue'
import BackToTop from '@/components/BackToTop.vue'
import ItineraryMap from '@/components/ItineraryMap.vue'
import SharePanel from '@/components/SharePanel.vue'
import TravelIcon from '@/components/TravelIcon.vue'
import {
  deleteItinerary,
  enrichItineraryMap,
  exportItineraryCalendar,
  exportItineraryMarkdown,
  getItinerary,
  openItineraryPrintView,
  updateItinerary,
  type ItineraryActivity,
  type ItineraryDay,
  type ItineraryDetail
} from '@/api/itinerary'
import { useUiStore } from '@/stores/ui'
import { groupBySlot, sortGroupsBySlot } from '@/utils/messageParse'
import { preferenceTone } from '@/utils/preferenceTone'
import { parseTransport } from '@/utils/transportParse'
import {
  needsMapOrPhotoEnrich,
  resolveActivityRealPhoto,
  resolveActivitySymbol
} from '@/utils/activityVisual'
import { resolveCityCover } from '@/utils/cityCover'

const route = useRoute()
const router = useRouter()
const ui = useUiStore()

const id = Number(route.params.id)
const detail = ref<ItineraryDetail | null>(null)
const loading = ref(true)
const saving = ref(false)
const activeDayNo = ref<number>(1)

const detailTransport = computed(() => parseTransport(detail.value?.plan.transport))

const heroCover = computed(() =>
  resolveCityCover(
    detail.value?.plan.destination,
    detail.value?.plan.daily_plans?.[0]?.theme
  )
)

const dateRangeText = computed(() => {
  const days = detail.value?.plan.daily_plans ?? []
  const first = days[0]?.date?.trim()
  const last = days[days.length - 1]?.date?.trim()
  if (first && last && first !== last) return `${first} ~ ${last}`
  return first || ''
})

/** 记录加载失败的外链实景图，自动降级为语义符号卡片，绝不出现裂图 */
const failedPhotos = ref<Set<string>>(new Set())

function onPhotoError(url: string) {
  if (failedPhotos.value.has(url)) return
  const next = new Set(failedPhotos.value)
  next.add(url)
  failedPhotos.value = next
}

/** 按天归组，并为每条活动预先解析真实高德实景图与语义符号兜底 */
const groupedDays = computed(() =>
  (detail.value?.plan.daily_plans ?? []).map((day) => ({
    day,
    groups: sortGroupsBySlot(
      groupBySlot(day.activities, (a: ItineraryActivity) => a.time_slot)
    ).map((grp) => ({
      ...grp,
      enriched: grp.items.map((act) => {
        const rawUrl = resolveActivityRealPhoto(act)
        const photoUrl = rawUrl && !failedPhotos.value.has(rawUrl) ? rawUrl : null
        return {
          act,
          photoUrl,
          symbol: resolveActivitySymbol(act)
        }
      })
    }))
  }))
)

/** 动态汇总费用分布（住宿 + 活动明细），全真实数据不造假 */
const budgetBreakdown = computed(() => {
  const plan = detail.value?.plan
  if (!plan) return null
  const buckets = {
    hotel: 0,
    transport: 0,
    attraction: 0,
    restaurant: 0,
    other: 0
  }
  const nights = Math.max(1, (plan.days || 1) - 1)
  if (plan.accommodation?.cost) {
    buckets.hotel += Number(plan.accommodation.cost) * nights
  }
  for (const d of plan.daily_plans ?? []) {
    for (const a of d.activities ?? []) {
      const c = Number(a.cost) || 0
      if (c <= 0) continue
      if (a.kind === 'hotel') buckets.hotel += c
      else if (a.kind === 'transport') buckets.transport += c
      else if (a.kind === 'attraction') buckets.attraction += c
      else if (a.kind === 'restaurant') buckets.restaurant += c
      else buckets.other += c
    }
  }
  const sum = buckets.hotel + buckets.transport + buckets.attraction + buckets.restaurant + buckets.other
  if (sum <= 0 && !plan.budget) return null
  const totalBase = Math.max(sum, plan.budget || 0, 1)
  const items = [
    { key: 'hotel', label: '住宿', value: buckets.hotel, color: '#1d6fe0' },
    { key: 'transport', label: '交通', value: buckets.transport, color: '#0284c7' },
    { key: 'attraction', label: '门票玩乐', value: buckets.attraction, color: '#0ea5e9' },
    { key: 'restaurant', label: '餐饮美食', value: buckets.restaurant, color: '#f59e0b' },
    { key: 'other', label: '其他', value: buckets.other, color: '#64748b' }
  ].filter((x) => x.value > 0)

  return {
    budget: plan.budget ?? null,
    estimated: sum,
    items: items.map((it) => ({
      ...it,
      pct: Math.max(4, Math.round((it.value / totalBase) * 100))
    }))
  }
})

const showShare = ref(false)
const exporting = ref<'ics' | 'md' | 'print' | null>(null)
const editing = ref(false)
const edit = reactive({
  budget: null as number | null,
  preferences: [] as string[],
  transport: '',
  tips: [] as string[],
  accommodationName: '',
  accommodationDuration: 2,
  accommodationCost: 0,
  accommodationNote: ''
})
const editDays = ref<ItineraryDay[]>([])

const SLOT_OPTIONS = [
  { value: 'morning', label: '上午' },
  { value: 'afternoon', label: '下午' },
  { value: 'evening', label: '晚上' }
] as const
const KIND_OPTIONS = [
  { value: 'attraction', label: '景点' },
  { value: 'restaurant', label: '美食' },
  { value: 'hotel', label: '住宿' },
  { value: 'transport', label: '交通' },
  { value: 'rest', label: '休整' }
] as const

const kindLabel: Record<string, string> = {
  attraction: '景点',
  restaurant: '美食',
  hotel: '住宿',
  transport: '交通',
  rest: '休整'
}

const exportTools = [
  { key: 'ics' as const, label: '日历文件 (.ics)', hint: '导入手机日历，自动带时段提醒', icon: 'clock' },
  { key: 'md' as const, label: 'Markdown 文档', hint: '纯文本格式，方便粘贴到笔记软件', icon: 'edit' },
  { key: 'print' as const, label: 'PDF / 打印版', hint: '打开清爽打印视图，可另存为 PDF', icon: 'map' }
]

const exportOpen = ref(false)
const exportWrap = ref<HTMLElement | null>(null)

function emptyActivity(): ItineraryActivity {
  return {
    time_slot: 'morning',
    kind: 'attraction',
    name: '',
    description: '',
    duration_hours: 2,
    cost: 0,
    note: null
  }
}

function cloneDays(days: ItineraryDay[] | undefined): ItineraryDay[] {
  return (days ?? []).map((d) => ({
    ...d,
    activities: (d.activities ?? []).map((a) => ({ ...a }))
  }))
}

function scrollToDay(dayNo: number) {
  activeDayNo.value = dayNo
  const el = document.getElementById(`day-${dayNo}`)
  if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

function askAiRefine() {
  if (!detail.value) return
  const dest = detail.value.plan.destination
  const prompt = `我想调整一下「${dest} ${detail.value.plan.days} 天」的行程，帮我看看节奏和预算还能怎么优化？`
  router.push({ path: '/chat', query: { example: prompt } })
}

async function pickExport(kind: 'ics' | 'md' | 'print') {
  exportOpen.value = false
  await doExport(kind)
}

function onDocPointerDown(e: PointerEvent) {
  if (!exportOpen.value) return
  const el = exportWrap.value
  if (el && !el.contains(e.target as Node)) exportOpen.value = false
}

function onDocKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && exportOpen.value) exportOpen.value = false
}

onMounted(async () => {
  document.addEventListener('pointerdown', onDocPointerDown)
  document.addEventListener('keydown', onDocKeydown)
  try {
    detail.value = await getItinerary(id)
    activeDayNo.value = detail.value.plan.daily_plans?.[0]?.day_no ?? 1
    syncEdit()
    // 缺坐标或实景图时静默补齐（后端写回缓存）；失败不打扰，卡片自动走语义符号兜底
    if (needsMapOrPhotoEnrich(detail.value.plan)) {
      const enriched = await enrichItineraryMap(id)
      if (enriched) detail.value = enriched
    }
  } catch (e: any) {
    ui.toast(e?.message ?? '行程加载失败', 'error')
  } finally {
    loading.value = false
  }
})

onUnmounted(() => {
  document.removeEventListener('pointerdown', onDocPointerDown)
  document.removeEventListener('keydown', onDocKeydown)
})

function syncEdit() {
  if (!detail.value) return
  const p = detail.value.plan
  edit.budget = p.budget ?? null
  edit.preferences = [...(p.preferences ?? [])]
  edit.transport = p.transport ?? ''
  edit.tips = [...(p.tips ?? [])]
  edit.accommodationName = p.accommodation?.name ?? ''
  edit.accommodationDuration = p.accommodation?.duration_hours ?? 2
  edit.accommodationCost = p.accommodation?.cost ?? 0
  edit.accommodationNote = p.accommodation?.note ?? ''
  editDays.value = cloneDays(p.daily_plans)
}

function addDay() {
  const n = editDays.value.length + 1
  editDays.value.push({
    day_no: n,
    date: null,
    theme: `第 ${n} 天`,
    activities: [emptyActivity()],
    summary: ''
  })
}

function removeDay(i: number) {
  editDays.value.splice(i, 1)
  editDays.value.forEach((d, idx) => {
    d.day_no = idx + 1
  })
}

function addActivity(dayIndex: number) {
  editDays.value[dayIndex].activities.push(emptyActivity())
}

function removeActivity(dayIndex: number, actIndex: number) {
  editDays.value[dayIndex].activities.splice(actIndex, 1)
}

function addChip(target: 'preferences' | 'tips') {
  const inputId = target === 'preferences' ? 'pref-input' : 'tip-input'
  const el = document.getElementById(inputId) as HTMLInputElement | HTMLTextAreaElement | null
  const v = el?.value.trim()
  if (!v) return
  if (target === 'preferences') edit.preferences.push(v)
  else edit.tips.push(v)
  if (el) el.value = ''
}

function removeChip(target: 'preferences' | 'tips', i: number) {
  if (target === 'preferences') edit.preferences.splice(i, 1)
  else edit.tips.splice(i, 1)
}

async function saveEdits() {
  if (!detail.value) return
  const days = editDays.value.map((d, i) => ({
    ...d,
    day_no: i + 1,
    theme: d.theme.trim() || `第 ${i + 1} 天`,
    summary: d.summary.trim(),
    date: d.date?.trim() || null,
    activities: d.activities
      .filter((a) => a.name.trim())
      .map((a) => ({
        ...a,
        name: a.name.trim(),
        description: a.description.trim(),
        duration_hours: Number(a.duration_hours) || 0,
        cost: Number(a.cost) || 0,
        note: a.note?.trim() || null
      }))
  }))
  if (!days.length) {
    ui.toast('至少保留一天行程', 'error')
    return
  }
  saving.value = true
  try {
    const accommodation: ItineraryActivity | null = edit.accommodationName.trim()
      ? {
          time_slot: 'evening',
          kind: 'hotel',
          name: edit.accommodationName.trim(),
          description: '住宿安排',
          duration_hours: Number(edit.accommodationDuration) || 2,
          cost: Number(edit.accommodationCost) || 0,
          note: edit.accommodationNote.trim() || null
        }
      : null
    const plan = {
      ...detail.value.plan,
      days: days.length,
      budget: edit.budget === null || Number.isNaN(Number(edit.budget)) ? null : Number(edit.budget),
      preferences: edit.preferences,
      transport: edit.transport.trim() || null,
      tips: edit.tips,
      accommodation,
      daily_plans: days
    }
    const updated = await updateItinerary(id, plan)
    detail.value = updated
    editing.value = false
    syncEdit()
    ui.toast('行程已保存', 'success')
  } catch (e: any) {
    ui.toast(e?.message ?? '保存失败', 'error')
  } finally {
    saving.value = false
  }
}

async function remove() {
  if (!detail.value) return
  const sure = await ui.confirm('确定删除「' + detail.value.plan.destination + '」的行程吗？')
  if (!sure) return
  try {
    await deleteItinerary(id)
    ui.toast('行程已删除', 'success')
    router.replace('/itineraries')
  } catch (e: any) {
    ui.toast(e?.message ?? '删除失败', 'error')
  }
}

async function doExport(kind: 'ics' | 'md' | 'print') {
  exporting.value = kind
  try {
    if (kind === 'ics') await exportItineraryCalendar(id)
    else if (kind === 'md') await exportItineraryMarkdown(id)
    else await openItineraryPrintView(id)
    if (kind !== 'print') ui.toast('导出已开始下载', 'success')
  } catch (e: any) {
    ui.toast(e?.message ?? '导出失败', 'error')
  } finally {
    exporting.value = null
  }
}

const budgetDraft = computed({
  get: () => (edit.budget == null ? '' : String(edit.budget)),
  set: (v: string) => {
    edit.budget = v.trim() === '' ? null : Number(v)
  }
})

function openEditor() {
  syncEdit()
  showShare.value = false
  exportOpen.value = false
  editing.value = true
}

function cancelEdit() {
  editing.value = false
  syncEdit()
}
</script>

<template>
  <div>
    <AppNavbar />
    <main id="main" tabindex="-1">
      <template v-if="loading">
        <div class="container page">
          <div class="empty"><p>正在展开你的行程手账…</p></div>
        </div>
      </template>

      <template v-else-if="detail">
        <!-- ==================== 全宽实景 Hero（overflow:hidden 只给背景层，不裁切下拉菜单） ==================== -->
        <header class="detail-hero">
          <div class="detail-hero__bg" aria-hidden="true">
            <img
              v-if="heroCover.image"
              :src="heroCover.image"
              :alt="heroCover.alt"
              class="detail-hero__img"
            />
            <div
              v-else
              class="detail-hero__grad"
              :style="{ background: heroCover.gradient }"
            ></div>
            <div class="detail-hero__scrim"></div>
          </div>

          <div class="container container--wide detail-hero__inner">
            <div class="hero-top">
              <RouterLink to="/itineraries" class="hero-back">
                <span aria-hidden="true">←</span>
                返回我的行程
              </RouterLink>
              <span class="hero-id tabular-nums">#{{ detail.id }}</span>
            </div>

            <div class="hero-main">
              <div class="hero-info">
                <h1 class="hero-title">{{ detail.plan.destination }}</h1>
                <div class="hero-pills">
                  <span class="hero-pill tabular-nums">{{ detail.plan.days }} 天行程</span>
                  <span v-if="dateRangeText" class="hero-pill tabular-nums">{{ dateRangeText }}</span>
                  <span v-if="detail.plan.budget != null" class="hero-pill tabular-nums">
                    预算 ¥{{ detail.plan.budget.toLocaleString() }}
                  </span>
                </div>
              </div>

              <div class="hero-acts">
                <template v-if="!editing">
                  <button
                    class="btn btn-cta btn--sm"
                    type="button"
                    :class="{ 'is-open': showShare }"
                    @click="showShare = !showShare"
                  >
                    <TravelIcon name="spark" :size="15" />
                    {{ showShare ? '收起分享' : '分享给同行人' }}
                  </button>

                  <button class="hero-btn" type="button" @click="askAiRefine">
                    <TravelIcon name="compass" :size="15" />
                    AI 追问调整
                  </button>

                  <button class="hero-btn" type="button" @click="openEditor">
                    <TravelIcon name="edit" :size="15" />
                    页内编辑
                  </button>

                  <!-- 导出下拉：挂载在无 overflow:hidden 的外层，不会被裁切 -->
                  <div ref="exportWrap" class="exp">
                    <button
                      class="hero-btn"
                      type="button"
                      :disabled="exporting !== null"
                      :aria-expanded="exportOpen"
                      aria-haspopup="menu"
                      @click="exportOpen = !exportOpen"
                    >
                      {{ exporting !== null ? '导出中…' : '导出' }}
                      <span class="exp__caret" :class="{ 'is-open': exportOpen }" aria-hidden="true"></span>
                    </button>

                    <Transition name="exp">
                      <div v-if="exportOpen" class="exp__menu" role="menu">
                        <button
                          v-for="t in exportTools"
                          :key="t.key"
                          class="exp__item"
                          type="button"
                          role="menuitem"
                          :disabled="exporting !== null"
                          @click="pickExport(t.key)"
                        >
                          <TravelIcon :name="t.icon" :size="15" />
                          <span class="exp__item-main">
                            <b>{{ t.label }}</b>
                            <i>{{ t.hint }}</i>
                          </span>
                        </button>
                      </div>
                    </Transition>
                  </div>

                  <button class="hero-btn hero-btn--danger" type="button" title="删除这份行程" @click="remove">
                    删除
                  </button>
                </template>

                <template v-else>
                  <button class="hero-btn" type="button" :disabled="saving" @click="cancelEdit">
                    取消
                  </button>
                  <button class="btn btn-cta btn--sm" type="button" :disabled="saving" @click="saveEdits">
                    {{ saving ? '保存中…' : '保存修改' }}
                  </button>
                </template>
              </div>
            </div>
          </div>
        </header>

        <div class="container container--wide detail-content">
          <!-- 分享面板 -->
          <div v-if="showShare && !editing" class="share-wrap">
            <SharePanel :itinerary-id="id" />
          </div>

          <!-- 高德地图路书：无坐标或未配 Key 时组件自动不渲染 -->
          <ItineraryMap v-if="!editing" :plan="detail.plan" />

          <!-- ==================== 展示态三栏布局：左侧浮动概览 / 中间时间线 / 右侧浮动住宿预算提醒 ==================== -->
          <div v-if="!editing" class="detail-layout">
            <aside class="detail-side detail-side--left" aria-label="行程概览与交通">
              <div class="ov__card ov__card--dest">
                <p class="ov__label">
                  <TravelIcon name="compass" :size="14" />目的地与节奏
                </p>
                <p class="ov__dest">{{ detail.plan.destination }}</p>
                <p class="ov__meta tabular-nums">
                  <span class="ov__days">{{ detail.plan.days }} 天</span>
                  <template v-if="detail.plan.budget != null">
                    <span class="ov__dot" aria-hidden="true">·</span>
                    <span>总预算 ¥{{ detail.plan.budget.toLocaleString() }}</span>
                  </template>
                </p>
              </div>
              <div class="ov__card">
                <p class="ov__label">
                  <TravelIcon name="train" :size="14" />往返交通
                </p>
                <template v-if="detailTransport.primary">
                  <div class="ticket">
                    <div class="ticket__route">
                      <span v-if="detailTransport.primary.from" class="ticket__station">
                        {{ detailTransport.primary.from }}
                      </span>
                      <TravelIcon name="arrow-right" :size="13" class="ticket__arrow" />
                      <span v-if="detailTransport.primary.to" class="ticket__station">
                        {{ detailTransport.primary.to }}
                      </span>
                      <span v-if="detailTransport.primary.trainNo" class="ticket__no">
                        {{ detailTransport.primary.trainNo }}
                      </span>
                      <span v-if="detailTransport.primary.recommended" class="ticket__rec">推荐</span>
                    </div>
                    <div class="ticket__facts tabular-nums">
                      <span v-if="detailTransport.primary.depart" class="ticket__time">
                        {{ detailTransport.primary.depart }} – {{ detailTransport.primary.arrive }}
                      </span>
                      <span v-if="detailTransport.primary.seat" class="ticket__seat">
                        {{ detailTransport.primary.seat }}
                      </span>
                      <span v-if="detailTransport.primary.price" class="ticket__price">
                        {{ detailTransport.primary.price }}
                      </span>
                    </div>

                    <ul v-if="detailTransport.alternatives.length" class="ticket__alts">
                      <li v-for="(alt, ai) in detailTransport.alternatives" :key="ai" class="ticket__alt tabular-nums">
                        <span class="ticket__alt-label">备选</span>
                        <span v-if="alt.trainNo" class="ticket__alt-no">{{ alt.trainNo }}</span>
                        <span v-if="alt.depart" class="ticket__alt-time">{{ alt.depart }}–{{ alt.arrive }}</span>
                        <span v-if="alt.to" class="ticket__alt-to">{{ alt.to }}</span>
                        <span v-if="alt.price" class="ticket__alt-price">{{ alt.price }}</span>
                      </li>
                    </ul>
                  </div>
                </template>
                <p v-else class="ov__plain">{{ detail.plan.transport || '未指定往返方式' }}</p>
              </div>
              <div v-if="detail.plan.preferences?.length" class="ov__card">
                <p class="ov__label">
                  <TravelIcon name="star" :size="14" />出行偏好
                </p>
                <div class="ov__tags">
                  <span
                    v-for="p in detail.plan.preferences"
                    :key="p"
                    class="ptag"
                    :class="`ptag--${preferenceTone(p)}`"
                  >{{ p }}</span>
                </div>
              </div>
            </aside>

            <div class="detail-main">
            <!-- ==================== 吸顶天数锚点栏 ==================== -->
            <nav
              v-if="!editing && groupedDays.length > 1"
              class="day-nav"
              aria-label="按天快速跳转"
            >
              <button
                v-for="entry in groupedDays"
                :key="entry.day.day_no"
                type="button"
                class="day-nav__pill"
                :class="{ 'is-active': activeDayNo === entry.day.day_no }"
                @click="scrollToDay(entry.day.day_no)"
              >
                <strong class="tabular-nums">Day {{ entry.day.day_no }}</strong>
                <span>{{ entry.day.theme }}</span>
              </button>
            </nav>

            <!-- ==================== 每日竖向时间线 ==================== -->
            <section
              v-for="entry in groupedDays"
              v-show="!editing"
              :id="'day-' + entry.day.day_no"
              :key="entry.day.day_no"
              class="day-block"
            >
              <header class="day-block__head">
                <span class="day-pill tabular-nums">Day {{ entry.day.day_no }}</span>
                <div>
                  <h2 class="day-block__theme">{{ entry.day.theme }}</h2>
                  <p class="day-block__date tabular-nums">{{ entry.day.date || '第 ' + entry.day.day_no + ' 天' }}</p>
                </div>
              </header>

              <div class="timeline">
                <template v-for="(grp, gi) in entry.groups" :key="gi">
                  <div
                    v-for="(item, ii) in grp.enriched"
                    :key="`${gi}-${ii}`"
                    class="tl-row"
                  >
                    <!-- 左侧时段列 -->
                    <div class="tl-slot">
                      <span v-if="ii === 0 && grp.label" class="tl-slot__tag">{{ grp.label }}</span>
                    </div>

                    <!-- 中间虚线与圆点 -->
                    <div class="tl-axis" aria-hidden="true">
                      <span class="tl-dot" :class="`tl-dot--${item.act.kind}`"></span>
                    </div>

                    <!-- 右侧统一两列卡片（左固定 120×88 视觉区，确保文字严格垂直对齐） -->
                    <article class="tl-card">
                      <div class="tl-media">
                        <img
                          v-if="item.photoUrl"
                          :src="item.photoUrl"
                          :alt="item.act.name"
                          loading="lazy"
                          referrerpolicy="no-referrer"
                          @error="onPhotoError(item.photoUrl)"
                        />
                        <div v-else class="tl-media__tile" :class="`tile--${item.symbol.tone}`">
                          <span class="tl-media__emoji" aria-hidden="true">{{ item.symbol.emoji }}</span>
                          <span>{{ item.symbol.label }}</span>
                        </div>
                      </div>

                      <div class="tl-body">
                        <div class="tl-body__top">
                          <h3>{{ item.act.name }}</h3>
                          <span class="tl-kind">{{ kindLabel[item.act.kind] || item.act.kind }}</span>
                        </div>
                        <p v-if="item.act.description" class="tl-desc">{{ item.act.description }}</p>
                        <div class="tl-meta tabular-nums">
                          <span v-if="item.act.duration_hours">
                            <TravelIcon name="clock" :size="13" />
                            约 {{ item.act.duration_hours }} 小时
                          </span>
                          <span class="tl-cost" :class="{ 'tl-cost--free': !item.act.cost }">
                            {{ item.act.cost ? `¥${item.act.cost}` : '免费' }}
                          </span>
                          <span v-if="item.act.note" class="tl-note">{{ item.act.note }}</span>
                        </div>
                      </div>
                    </article>
                  </div>
                </template>
              </div>

              <p v-if="entry.day.summary" class="day-block__summary">
                <strong>当日小结：</strong>{{ entry.day.summary }}
              </p>
            </section>
            </div>
            <aside class="detail-side detail-side--right" aria-label="住宿、费用与出行提醒">
              <div v-if="detail.plan.accommodation" class="ov__card">
                <p class="ov__label">
                  <TravelIcon name="bed" :size="14" />住宿建议
                </p>
                <p class="ov__stay-name">{{ detail.plan.accommodation.name }}</p>
                <p v-if="detail.plan.accommodation.description" class="ov__stay-desc">
                  {{ detail.plan.accommodation.description }}
                </p>
                <p class="ov__stay-facts tabular-nums">
                  <span v-if="detail.plan.accommodation.cost" class="ov__cost">
                    ¥{{ detail.plan.accommodation.cost }} / 晚
                  </span>
                  <span v-if="detail.plan.accommodation.note" class="ov__stay-note">
                    {{ detail.plan.accommodation.note }}
                  </span>
                </p>
              </div>
              <!-- ==================== 预算结构条 ==================== -->
              <section v-if="budgetBreakdown && !editing" class="card budget-card">
                <div class="budget-card__head">
                  <h2>费用分布概览</h2>
                  <div class="budget-card__nums tabular-nums">
                    <span v-if="budgetBreakdown.estimated > 0">
                      明细估算 <strong>¥{{ budgetBreakdown.estimated.toLocaleString() }}</strong>
                    </span>
                    <span v-if="budgetBreakdown.budget != null">
                      目标预算 <strong>¥{{ budgetBreakdown.budget.toLocaleString() }}</strong>
                    </span>
                  </div>
                </div>
                <div v-if="budgetBreakdown.items.length" class="budget-bar" aria-hidden="true">
                  <span
                    v-for="seg in budgetBreakdown.items"
                    :key="seg.key"
                    class="budget-bar__seg"
                    :style="{ width: seg.pct + '%', background: seg.color }"
                  ></span>
                </div>
                <div v-if="budgetBreakdown.items.length" class="budget-legend tabular-nums">
                  <span v-for="seg in budgetBreakdown.items" :key="seg.key" class="budget-legend__item">
                    <i class="budget-legend__dot" :style="{ background: seg.color }" aria-hidden="true"></i>
                    {{ seg.label }} ¥{{ seg.value.toLocaleString() }}
                  </span>
                </div>
              </section>
              <!-- ==================== 出行提醒 ==================== -->
              <section v-if="detail.plan.tips?.length && !editing" class="card tips-card">
                <h2>
                  <TravelIcon name="spark" :size="17" />
                  出行提醒
                </h2>
                <ul>
                  <li v-for="(t, i) in detail.plan.tips" :key="i">{{ t }}</li>
                </ul>
              </section>
            </aside>
          </div>

          <!-- ==================== 编辑模式 ==================== -->
          <section v-if="editing" class="card edit-panel">
            <h2 class="edit-panel__title">编辑行程信息</h2>

            <div class="edit-grid">
              <div class="field">
                <label for="budget">总预算（元）</label>
                <input id="budget" v-model="budgetDraft" class="input" type="number" min="0" placeholder="留空表示未知" />
              </div>
              <div class="field">
                <label for="transport">往返交通建议</label>
                <input id="transport" v-model="edit.transport" class="input" placeholder="如：广州→北京 高铁 G77 08:30-16:05" />
              </div>
            </div>

            <div class="field edit-field-gap">
              <label for="pref-input">旅行偏好（回车添加）</label>
              <div class="chip-input-row">
                <input id="pref-input" class="input" placeholder="如：美食 / 亲子 / 穷游" @keydown.enter.prevent="addChip('preferences')" />
              </div>
              <div class="chip-list">
                <span v-for="(p, i) in edit.preferences" :key="p" class="chip chip--removable">
                  {{ p }} <button class="chip-x" type="button" aria-label="移除偏好" @click="removeChip('preferences', i)">✕</button>
                </span>
              </div>
            </div>

            <div class="field edit-field-gap">
              <label for="tip-input">出行提醒（一行一条）</label>
              <div class="chip-input-row">
                <textarea id="tip-input" class="input" rows="2" placeholder="例如：故宫门票需提前 7 天预约"></textarea>
                <button class="btn btn-ghost btn--sm" type="button" @click="addChip('tips')">添加</button>
              </div>
              <ul class="tip-list">
                <li v-for="(t, i) in edit.tips" :key="i">
                  {{ t }} <button class="chip-x" type="button" aria-label="移除提醒" @click="removeChip('tips', i)">✕</button>
                </li>
              </ul>
            </div>

            <div class="field edit-field-gap">
              <label for="accommodation-name">住宿安排（名称留空则移除）</label>
              <div class="edit-grid">
                <input id="accommodation-name" v-model="edit.accommodationName" class="input" placeholder="酒店 / 民宿名称" />
                <div class="edit-grid edit-grid--2col">
                  <input
                    v-model.number="edit.accommodationDuration"
                    class="input"
                    type="number"
                    min="1"
                    step="0.5"
                    placeholder="停留小时"
                    aria-label="住宿停留小时"
                  />
                  <input
                    v-model.number="edit.accommodationCost"
                    class="input"
                    type="number"
                    min="0"
                    step="1"
                    placeholder="单人花费 / 晚"
                    aria-label="住宿单人花费（元/晚）"
                  />
                </div>
              </div>
              <textarea
                v-model="edit.accommodationNote"
                class="input"
                rows="2"
                style="margin-top:10px"
                placeholder="入住 / 退房日期等备注"
                aria-label="住宿备注（入住与退房日期等）"
              ></textarea>
            </div>
          </section>

          <section v-if="editing" class="card edit-panel day-editor">
            <div class="day-editor__head">
              <h2 class="edit-panel__title">每日安排</h2>
              <button class="btn btn-ghost btn--sm" type="button" @click="addDay">加一天</button>
            </div>
            <article v-for="(day, di) in editDays" :key="di" class="day-edit">
              <header class="day-edit__head">
                <span class="day-pill">Day {{ di + 1 }}</span>
                <input v-model="day.theme" class="input" placeholder="当天主题" aria-label="当天主题" />
                <input v-model="day.date" class="input day-edit__date" placeholder="日期，如 2026-10-01" aria-label="当天日期" />
                <button class="chip-x" type="button" :disabled="editDays.length <= 1" aria-label="删除这一天" @click="removeDay(di)">✕</button>
              </header>
              <div v-for="(act, ai) in day.activities" :key="ai" class="act-edit">
                <div class="act-edit__row">
                  <select v-model="act.time_slot" class="input" aria-label="时段">
                    <option v-for="s in SLOT_OPTIONS" :key="s.value" :value="s.value">{{ s.label }}</option>
                  </select>
                  <select v-model="act.kind" class="input" aria-label="类型">
                    <option v-for="k in KIND_OPTIONS" :key="k.value" :value="k.value">{{ k.label }}</option>
                  </select>
                  <input v-model="act.name" class="input act-edit__name" placeholder="地点 / 活动名称" aria-label="活动名称" />
                  <button class="chip-x" type="button" aria-label="删除活动" @click="removeActivity(di, ai)">✕</button>
                </div>
                <textarea v-model="act.description" class="input" rows="2" placeholder="简要描述" aria-label="活动描述"></textarea>
                <div class="act-edit__meta">
                  <input v-model.number="act.duration_hours" class="input" type="number" min="0" step="0.5" placeholder="小时" aria-label="时长小时" />
                  <input v-model.number="act.cost" class="input" type="number" min="0" step="1" placeholder="花费（元）" aria-label="花费" />
                  <input v-model="act.note" class="input" placeholder="备注（可选）" aria-label="活动备注" />
                </div>
              </div>
              <button class="btn btn-ghost btn--sm" type="button" @click="addActivity(di)">添加活动</button>
              <textarea v-model="day.summary" class="input" rows="2" placeholder="当天小结" aria-label="当天小结"></textarea>
            </article>
          </section>
        </div>
      </template>
    </main>

    <BackToTop />
  </div>
</template>

<style scoped>
/* ==================== 全宽实景 Hero ==================== */
.detail-hero {
  position: relative;
  color: #fff;
  padding: calc(var(--nav-h) + 18px) 0 68px;
  /* 不给外层设 overflow:hidden 或低 z-index，避免把导出下拉菜单锁在下方卡片后面 */
}
.detail-hero__bg {
  position: absolute;
  inset: 0;
  overflow: hidden;
  z-index: 0;
}
.detail-hero__img,
.detail-hero__grad {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.detail-hero__scrim {
  position: absolute;
  inset: 0;
  background:
    linear-gradient(180deg, transparent 76%, var(--bg) 100%),
    linear-gradient(
      180deg,
      rgba(14, 26, 41, 0.52) 0%,
      rgba(14, 26, 41, 0.72) 100%
    );
}
.detail-hero__inner {
  position: relative;
  /* 高于 .detail-content (z-index: 3) 保证导出菜单永远在卡片之上，低于 AppNavbar (z-index: 60) */
  z-index: 25;
}

.hero-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 20px;
}
.hero-back {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 14px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.14);
  border: 1px solid rgba(255, 255, 255, 0.24);
  color: #fff;
  font-size: 0.82rem;
  font-weight: 500;
  backdrop-filter: blur(8px);
  transition: background-color 0.18s;
}
.hero-back:hover { background: rgba(255, 255, 255, 0.24); }

.hero-id {
  font-size: 0.78rem;
  color: rgba(255, 255, 255, 0.72);
  font-family: var(--mono);
}

.hero-main {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 20px;
  flex-wrap: wrap;
}
.hero-title {
  font-family: var(--font-display);
  font-size: clamp(1.9rem, 3.4vw, 2.55rem);
  font-weight: 800;
  letter-spacing: -0.02em;
  line-height: 1.15;
  text-shadow: 0 2px 14px rgba(0, 0, 0, 0.28);
}
.hero-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
}
.hero-pill {
  padding: 4px 12px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.16);
  border: 1px solid rgba(255, 255, 255, 0.24);
  font-size: 0.8rem;
  font-weight: 600;
  backdrop-filter: blur(8px);
}

.hero-acts {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.hero-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  border-radius: 999px;
  border: 1px solid rgba(255, 255, 255, 0.28);
  background: rgba(255, 255, 255, 0.14);
  color: #fff;
  font-size: 0.82rem;
  font-weight: 500;
  backdrop-filter: blur(8px);
  transition: background-color 0.18s, border-color 0.18s;
}
.hero-btn:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.24);
  border-color: rgba(255, 255, 255, 0.45);
}
.hero-btn:disabled { opacity: 0.55; cursor: not-allowed; }
.hero-btn--danger:hover:not(:disabled) {
  background: rgba(229, 72, 77, 0.88);
  border-color: rgba(229, 72, 77, 0.95);
}

/* 导出下拉 */
.exp { position: relative; }
.exp__caret {
  width: 0;
  height: 0;
  margin-left: 2px;
  border-left: 4px solid transparent;
  border-right: 4px solid transparent;
  border-top: 5px solid currentColor;
  opacity: 0.8;
  transition: transform 0.2s ease;
}
.exp__caret.is-open { transform: rotate(180deg); }

.exp__menu {
  position: absolute;
  z-index: 45;
  top: calc(100% + 8px);
  right: 0;
  min-width: 244px;
  padding: 6px;
  border: 1px solid var(--hairline);
  border-radius: 14px;
  box-shadow: var(--shadow-lg);
  background: var(--panel);
  color: var(--text);
}
.exp__item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  width: 100%;
  padding: 9px 10px;
  border: none;
  border-radius: var(--r-s);
  background: transparent;
  text-align: left;
  color: var(--text);
  transition: background-color 0.16s ease;
}
.exp__item :deep(svg) { flex-shrink: 0; margin-top: 2px; color: var(--prim); }
.exp__item:hover:not(:disabled) { background: var(--primary-soft); }
.exp__item-main { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.exp__item-main b { font-size: 0.86rem; font-weight: 650; color: var(--text); }
.exp__item-main i { font-style: normal; font-size: 0.74rem; line-height: 1.45; color: var(--text3); }

.exp-enter-active,
.exp-leave-active { transition: opacity 0.16s ease, transform 0.16s ease; }
.exp-enter-from,
.exp-leave-to { opacity: 0; transform: translateY(-4px); }

/* ==================== 主体内容 ==================== */
.detail-content {
  position: relative;
  z-index: 3;
  padding-bottom: 64px;
}
.share-wrap {
  max-width: 1040px;
  margin: -28px auto 20px;
}

/* 展示态三栏对称浮动布局：左概览与交通 / 中每日时间线 / 右住宿费用与提醒，无内部滚动条 */
.detail-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  grid-template-areas: 'left' 'right' 'main';
  gap: 20px;
  align-items: start;
  margin-top: -34px;
}
.share-wrap + .detail-layout { margin-top: 0; }
.detail-main { grid-area: main; min-width: 0; }
.detail-side {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.detail-side--left { grid-area: left; }
.detail-side--right { grid-area: right; }
.detail-side .budget-card,
.detail-side .tips-card { margin-bottom: 0; }

/* 中等屏幕：左右概览卡片并排置于时间线上方，不挤占时间线也无内部滚动条 */
@media (min-width: 768px) and (max-width: 1279px) {
  .detail-layout {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    grid-template-areas:
      'left right'
      'main main';
    gap: 20px;
  }
}

/* 宽屏桌面：页面两侧粘性浮动，随主页面顺滑跟随，无独立滚动条 */
@media (min-width: 1280px) {
  .detail-layout {
    grid-template-columns: 280px minmax(0, 1fr) 296px;
    grid-template-areas: 'left main right';
    gap: 24px;
  }
  .detail-side--left,
  .detail-side--right {
    position: sticky;
    top: 60px;
  }
}
.ov__card {
  padding: 18px 20px;
  border-radius: 16px;
  background: var(--panel);
  border: 1px solid var(--hairline);
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04), 0 6px 18px rgba(15, 23, 42, 0.04);
  display: flex;
  flex-direction: column;
  justify-content: center;
}
:root[data-theme='dark'] .ov__card {
  background: var(--panel);
  box-shadow: var(--shadow-sm);
}
.ov__card--dest {
  position: relative;
  border-left: 3.5px solid var(--prim);
}
.ov__label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 0.8rem;
  font-weight: 700;
  color: var(--text3);
  letter-spacing: 0.02em;
}
.ov__label :deep(svg) { color: var(--prim); }
.ov__dest {
  margin-top: 8px;
  font-family: var(--font-display);
  font-size: 1.45rem;
  font-weight: 800;
  color: var(--text);
  line-height: 1.2;
}
.ov__meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 8px;
  font-size: 0.84rem;
  color: var(--text2);
}
.ov__days {
  padding: 2px 10px;
  border-radius: 999px;
  background: var(--primary-soft);
  color: var(--prim);
  font-size: 0.76rem;
  font-weight: 700;
}
.ov__dot { color: var(--text3); }
.ov__stay-name { margin-top: 8px; font-size: 0.98rem; font-weight: 700; color: var(--text); }
.ov__stay-desc { margin-top: 4px; font-size: 0.84rem; line-height: 1.6; color: var(--text2); }
.ov__stay-facts { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 8px; font-size: 0.8rem; color: var(--text3); }
.ov__cost { font-weight: 700; color: var(--text); }
.ov__plain { margin-top: 8px; font-size: 0.86rem; line-height: 1.65; color: var(--text2); }
.ov__tags { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }

/* 车票信息块 */
.ticket {
  position: relative;
  margin-top: 10px;
  padding: 12px 14px 12px 16px;
  border-radius: 12px;
  background: var(--panel2);
  border: 1px solid var(--border);
}
.ticket::before {
  content: '';
  position: absolute;
  left: 0;
  top: 10px;
  bottom: 10px;
  width: 3px;
  border-radius: 3px;
  background: var(--prim);
}
.ticket__route { display: flex; align-items: center; flex-wrap: wrap; gap: 7px; font-size: 0.9rem; font-weight: 650; color: var(--text); }
.ticket__arrow { color: var(--text3); flex-shrink: 0; }
.ticket__no {
  font-family: var(--mono);
  font-size: 0.8rem;
  font-weight: 700;
  padding: 1px 7px;
  border-radius: 6px;
  background: var(--panel);
  border: 1px solid var(--border);
  color: var(--prim);
}
.ticket__rec {
  padding: 1px 7px;
  border-radius: 6px;
  background: var(--gold-soft);
  color: var(--gold-600);
  font-size: 0.7rem;
  font-weight: 700;
}
.ticket__facts { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; margin-top: 7px; font-size: 0.79rem; color: var(--text2); }
.ticket__time { font-family: var(--mono); font-size: 0.78rem; }
.ticket__seat { padding: 1px 7px; border-radius: 5px; background: var(--panel); border: 1px solid var(--border); font-size: 0.72rem; }
.ticket__price { margin-left: auto; font-weight: 750; font-size: 0.86rem; color: var(--text); }
.ticket__alts { list-style: none; margin: 9px 0 0; padding: 9px 0 0; border-top: 1px dashed var(--border); display: flex; flex-direction: column; gap: 5px; }
.ticket__alt { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; font-size: 0.76rem; color: var(--text3); }
.ticket__alt-label { font-size: 0.68rem; padding: 0 5px; border-radius: 4px; background: var(--panel); border: 1px solid var(--border); }
.ticket__alt-no { font-family: var(--mono); font-weight: 650; }
.ticket__alt-time { font-family: var(--mono); font-size: 0.74rem; }
.ticket__alt-to { color: var(--text2); font-weight: 550; }
.ticket__alt-price { margin-left: auto; }

/* 预算结构条 */
.budget-card {
  padding: 18px 22px;
  margin-bottom: 22px;
}
.budget-card__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.budget-card__head h2 { font-size: 0.96rem; font-weight: 700; }
.budget-card__nums {
  display: flex;
  gap: 16px;
  font-size: 0.84rem;
  color: var(--text2);
}
.budget-card__nums strong { color: var(--text); font-weight: 700; margin-left: 4px; }
.budget-bar {
  display: flex;
  height: 10px;
  border-radius: 999px;
  overflow: hidden;
  background: var(--panel2);
  gap: 2px;
  margin-top: 12px;
}
.budget-bar__seg { border-radius: 999px; }
.budget-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 18px;
  margin-top: 12px;
  font-size: 0.79rem;
  color: var(--text2);
}
.budget-legend__item { display: inline-flex; align-items: center; gap: 6px; }
.budget-legend__dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }

/* ==================== 吸顶天数锚点栏 ==================== */
.day-nav {
  position: sticky;
  top: 56px;
  z-index: 15;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px;
  margin-bottom: 24px;
  border-radius: 999px;
  background: var(--panel);
  border: 1px solid var(--border);
  box-shadow: var(--shadow-sm);
  overflow-x: auto;
}
.day-nav__pill {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 7px 14px;
  border-radius: 999px;
  border: none;
  background: transparent;
  color: var(--text2);
  font-size: 0.82rem;
  white-space: nowrap;
  flex-shrink: 0;
  transition: background-color 0.18s, color 0.18s;
}
.day-nav__pill:hover { background: var(--panel2); color: var(--text); }
.day-nav__pill.is-active {
  background: var(--prim);
  color: #fff;
}
.day-nav__pill strong { font-weight: 700; }
.day-nav__pill span {
  max-width: 14ch;
  overflow: hidden;
  text-overflow: ellipsis;
  opacity: 0.88;
}

/* ==================== 每日竖向时间线 ==================== */
.day-block {
  scroll-margin-top: calc(var(--nav-h) + 74px);
  margin-bottom: 32px;
}
.day-block__head {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-bottom: 18px;
}
.day-pill {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 5px 14px;
  border-radius: 999px;
  background: var(--prim);
  color: #fff;
  font-size: 0.84rem;
  font-weight: 700;
  flex-shrink: 0;
}
.day-block__theme { font-size: 1.2rem; font-weight: 750; color: var(--text); line-height: 1.3; }
.day-block__date { font-size: 0.8rem; color: var(--text3); margin-top: 2px; }

.timeline {
  display: flex;
  flex-direction: column;
}
.tl-row {
  display: grid;
  grid-template-columns: 58px 24px 1fr;
  gap: 10px;
  align-items: stretch;
}
.tl-slot {
  padding-top: 16px;
  text-align: right;
}
.tl-slot__tag {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 6px;
  background: var(--primary-soft);
  color: var(--prim);
  font-size: 0.74rem;
  font-weight: 700;
}
.tl-axis {
  position: relative;
  display: flex;
  justify-content: center;
}
.tl-axis::before {
  content: '';
  position: absolute;
  top: 0;
  bottom: 0;
  width: 0;
  border-left: 2px dashed var(--border-strong);
}
.tl-row:first-child .tl-axis::before { top: 22px; }
.tl-row:last-child .tl-axis::before { bottom: calc(100% - 22px); }

.tl-dot {
  position: relative;
  z-index: 1;
  width: 12px;
  height: 12px;
  margin-top: 19px;
  border-radius: 50%;
  background: var(--prim);
  border: 2.5px solid var(--bg);
  box-shadow: 0 0 0 2px var(--blue-200);
}
.tl-dot--restaurant { background: #f59e0b; box-shadow: 0 0 0 2px rgba(245, 158, 11, 0.25); }
.tl-dot--hotel { background: #0f766e; box-shadow: 0 0 0 2px rgba(15, 118, 110, 0.25); }
.tl-dot--transport { background: #0284c7; box-shadow: 0 0 0 2px rgba(2, 132, 199, 0.25); }

.tl-card {
  display: grid;
  grid-template-columns: 120px 1fr;
  gap: 16px;
  padding: 14px;
  margin-bottom: 14px;
  border-radius: var(--r-m);
  background: var(--panel);
  border: 1px solid var(--border);
  box-shadow: var(--shadow-sm);
  transition: border-color 0.18s, box-shadow 0.18s;
}
.tl-card:hover {
  border-color: var(--blue-200);
  box-shadow: var(--shadow-md);
}
.tl-media {
  width: 120px;
  height: 88px;
  border-radius: 10px;
  overflow: hidden;
  flex-shrink: 0;
}
.tl-media img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.tl-media__tile {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 5px;
  font-size: 0.72rem;
  font-weight: 600;
  background: var(--primary-soft);
  color: var(--prim);
}
.tl-media__emoji {
  font-size: 1.75rem;
  line-height: 1;
}
.tile--restaurant { background: rgba(245, 158, 11, 0.12); color: #b45309; }
.tile--hotel { background: rgba(15, 118, 110, 0.12); color: #0f766e; }
.tile--transport { background: rgba(2, 132, 199, 0.12); color: #0369a1; }
.tile--rest { background: var(--panel2); color: var(--text2); }

:root[data-theme='dark'] .tile--restaurant { color: #fbbf24; }
:root[data-theme='dark'] .tile--hotel { color: #5eead4; }
:root[data-theme='dark'] .tile--transport { color: #38bdf8; }

.tl-body {
  min-width: 0;
  display: flex;
  flex-direction: column;
  justify-content: center;
}
.tl-body__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.tl-body__top h3 { font-size: 1rem; font-weight: 700; color: var(--text); }
.tl-kind {
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--panel2);
  border: 1px solid var(--border);
  font-size: 0.72rem;
  font-weight: 600;
  color: var(--text2);
  flex-shrink: 0;
}
.tl-desc {
  margin-top: 5px;
  font-size: 0.86rem;
  line-height: 1.6;
  color: var(--text2);
}
.tl-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px 14px;
  margin-top: 8px;
  font-size: 0.79rem;
  color: var(--text3);
}
.tl-meta > span { display: inline-flex; align-items: center; gap: 4px; }
.tl-cost { font-weight: 700; color: var(--text); }
.tl-cost--free { color: var(--success); }
.tl-note { font-style: italic; }

.day-block__summary {
  margin-top: 6px;
  padding: 12px 16px;
  border-radius: 12px;
  background: var(--panel);
  border: 1px dashed var(--border-strong);
  font-size: 0.86rem;
  color: var(--text2);
  line-height: 1.65;
}
.day-block__summary strong { color: var(--text); }

/* 出行提醒 */
.tips-card {
  padding: 20px 24px;
}
.tips-card h2 {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 1.05rem;
  margin-bottom: 12px;
}
.tips-card h2 :deep(svg) { color: var(--prim); }
.tips-card ul {
  margin: 0;
  padding-left: 1.2em;
  display: flex;
  flex-direction: column;
  gap: 7px;
  color: var(--text2);
  font-size: 0.88rem;
  line-height: 1.65;
}

/* ==================== 编辑表单（保留完整能力） ==================== */
.edit-panel { padding: 22px 24px; max-width: 1040px; margin: 20px auto; }
.edit-panel__title { font-size: 1.08rem; margin-bottom: 16px; }
.day-editor__head { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 8px; }
.day-editor__head .edit-panel__title { margin-bottom: 0; }
.day-edit { padding: 16px 0; border-top: 1px dashed var(--border); display: flex; flex-direction: column; gap: 10px; }
.day-edit:first-of-type { border-top: none; padding-top: 4px; }
.day-edit__head { display: grid; grid-template-columns: auto 1fr minmax(140px, 0.6fr) auto; gap: 10px; align-items: center; }
.day-edit__date { font-family: var(--mono); }
.act-edit { padding: 12px; border: 1px solid var(--border); border-radius: 12px; background: var(--panel2); display: flex; flex-direction: column; gap: 8px; }
.act-edit__row, .act-edit__meta { display: grid; gap: 8px; align-items: center; }
.act-edit__row { grid-template-columns: 110px 110px 1fr auto; }
.act-edit__meta { grid-template-columns: 110px 110px 1fr; }
.edit-grid { display: grid; grid-template-columns: 1fr 1.6fr; gap: 14px; }
.edit-grid--2col { grid-template-columns: 1fr 1fr; }
.edit-field-gap { margin-top: 16px; }
.chip-input-row { display: flex; gap: 10px; }
.chip-input-row .input { flex: 1; }
.chip-list { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
.chip--removable { gap: 8px; }
.chip-x { border: none; background: transparent; color: inherit; font-size: 0.74rem; padding: 0; display: grid; place-items: center; }
.chip-x:hover { color: var(--danger); }
.tip-list { list-style: none; margin: 10px 0 0; padding: 0; display: flex; flex-direction: column; gap: 6px; }
.tip-list li { display: flex; justify-content: space-between; gap: 10px; padding: 8px 12px; background: var(--panel2); border-radius: 8px; font-size: 0.88rem; }

@media (max-width: 820px) {
  .tl-row { grid-template-columns: 44px 18px 1fr; gap: 6px; }
  .tl-card { grid-template-columns: 1fr; gap: 10px; }
  .tl-media { width: 100%; height: 140px; }
  .exp__menu { right: auto; left: 0; max-width: calc(100vw - 32px); }
}
@media (max-width: 640px) {
  .detail-hero { padding: calc(var(--nav-h) + 18px) 0 54px; }
  .day-nav { top: 52px; scrollbar-width: none; }
  .day-nav::-webkit-scrollbar { display: none; }
  .tl-row { grid-template-columns: 36px 14px 1fr; gap: 5px; }
  .tl-slot__tag { font-size: 0.68rem; padding: 2px 4px; }
  .edit-grid, .edit-grid--2col, .day-edit__head, .act-edit__row, .act-edit__meta { grid-template-columns: 1fr; }
}
</style>
