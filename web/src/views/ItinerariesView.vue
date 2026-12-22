<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import AppNavbar from '@/components/AppNavbar.vue'
import AppFooter from '@/components/AppFooter.vue'
import BackToTop from '@/components/BackToTop.vue'
import SharePanel from '@/components/SharePanel.vue'
import TravelIcon from '@/components/TravelIcon.vue'
import { deleteItinerary, listItineraries, type ItineraryDetail } from '@/api/itinerary'
import { useUiStore } from '@/stores/ui'
import { formatDateTime } from '@/utils/datetime'
import { PAGE_COPY } from '@/constants/copy'
import { preferenceTone } from '@/utils/preferenceTone'
import { parseTransport } from '@/utils/transportParse'
import { resolveCityCover } from '@/utils/cityCover'

const PAGE_SIZE = 12

type TripStatus = 'upcoming' | 'planning' | 'done'
type FilterKey = 'all' | TripStatus
type SortKey = 'updated' | 'depart-asc' | 'depart-desc' | 'created-desc' | 'created-asc' | 'budget-asc' | 'budget-desc' | 'days-desc'

const STATUS_META: Record<TripStatus, { label: string; cls: string }> = {
  upcoming: { label: '即将出发', cls: 'st--upcoming' },
  planning: { label: '规划中', cls: 'st--planning' },
  done: { label: '已完成', cls: 'st--done' }
}

const router = useRouter()
const ui = useUiStore()
const items = ref<ItineraryDetail[]>([])
const loading = ref(true)
const page = ref(1)
const total = ref(0)
const keyword = ref('')
const query = ref('')
const activeFilter = ref<FilterKey>('all')
const sortBy = ref<SortKey>('updated')
const deletingId = ref<number | null>(null)
const openMenuId = ref<number | null>(null)
const shareTarget = ref<ItineraryDetail | null>(null)

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / PAGE_SIZE)))
const hasPrev = computed(() => page.value > 1)
const hasNext = computed(() => page.value < totalPages.value)
const isEmpty = computed(() => !loading.value && items.value.length === 0 && !query.value)
const isNoMatch = computed(() => !loading.value && items.value.length === 0 && !!query.value)

function parseIsoDay(raw?: string | null): Date | null {
  if (!raw) return null
  const m = raw.match(/(\d{4})-(\d{1,2})-(\d{1,2})/)
  if (!m) return null
  const d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]))
  return Number.isNaN(d.getTime()) ? null : d
}

function deriveStatus(it: ItineraryDetail): TripStatus {
  const firstDate = parseIsoDay(it.plan.daily_plans?.[0]?.date)
  if (!firstDate) return 'planning'
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  const days = Math.max(1, it.plan.days || it.plan.daily_plans?.length || 1)
  const endDate = new Date(firstDate)
  endDate.setDate(endDate.getDate() + days - 1)
  if (endDate < today) return 'done'
  const diffDays = (firstDate.getTime() - today.getTime()) / 86400000
  if (diffDays <= 30) return 'upcoming'
  return 'planning'
}

const enrichedCards = computed(() =>
  items.value.map((it) => {
    const transport = parseTransport(it.plan.transport)
    const status = deriveStatus(it)
    const firstDate = it.plan.daily_plans?.[0]?.date?.trim() || ''
    const firstTheme = it.plan.daily_plans?.[0]?.theme?.trim() || ''
    const activityCount = (it.plan.daily_plans ?? []).reduce(
      (sum, d) => sum + (d.activities?.length ?? 0),
      0
    )
    return {
      it,
      status,
      statusMeta: STATUS_META[status],
      cover: resolveCityCover(it.plan.destination, firstTheme),
      transport,
      startDate: firstDate,
      firstTheme,
      activityCount,
      prefs: (it.plan.preferences ?? []).slice(0, 3),
      extraPrefs: Math.max((it.plan.preferences ?? []).length - 3, 0)
    }
  })
)

const statusCounts = computed(() => {
  const c = { all: enrichedCards.value.length, upcoming: 0, planning: 0, done: 0 }
  for (const item of enrichedCards.value) c[item.status] += 1
  return c
})

const visibleCards = computed(() => {
  const base =
    activeFilter.value === 'all'
      ? enrichedCards.value
      : enrichedCards.value.filter((c) => c.status === activeFilter.value)

  const list = [...base]
  if (sortBy.value === 'depart-asc' || sortBy.value === 'depart-desc') {
    // 出发日期取行程第一天；没排日期的沉底，不参与先后比较
    const dir = sortBy.value === 'depart-asc' ? 1 : -1
    list.sort((a, b) => {
      const da = parseIsoDay(a.startDate)?.getTime()
      const db = parseIsoDay(b.startDate)?.getTime()
      if (da == null && db == null) return 0
      if (da == null) return 1
      if (db == null) return -1
      return (da - db) * dir
    })
  } else if (sortBy.value === 'created-desc' || sortBy.value === 'created-asc') {
    const dir = sortBy.value === 'created-desc' ? -1 : 1
    list.sort(
      (a, b) =>
        (new Date(a.it.created_at).getTime() - new Date(b.it.created_at).getTime()) * dir
    )
  } else if (sortBy.value === 'budget-asc') {
    list.sort((a, b) => (a.it.plan.budget ?? Number.MAX_SAFE_INTEGER) - (b.it.plan.budget ?? Number.MAX_SAFE_INTEGER))
  } else if (sortBy.value === 'budget-desc') {
    list.sort((a, b) => (b.it.plan.budget ?? -1) - (a.it.plan.budget ?? -1))
  } else if (sortBy.value === 'days-desc') {
    list.sort((a, b) => (b.it.plan.days ?? 0) - (a.it.plan.days ?? 0))
  }
  return list
})

const filterTabs: { key: FilterKey; label: string }[] = [
  { key: 'all', label: '全部' },
  { key: 'upcoming', label: '即将出发' },
  { key: 'planning', label: '规划中' },
  { key: 'done', label: '已完成' }
]

/** 搜索关键词高亮：把标题按关键词切段，命中段用 <mark> 渲染（模板插值，无 XSS） */
function highlightParts(text: string): { text: string; hit: boolean }[] {
  const q = query.value.trim()
  if (!q) return [{ text, hit: false }]
  const lower = text.toLowerCase()
  const needle = q.toLowerCase()
  const parts: { text: string; hit: boolean }[] = []
  let i = 0
  for (;;) {
    const j = lower.indexOf(needle, i)
    if (j === -1) break
    if (j > i) parts.push({ text: text.slice(i, j), hit: false })
    parts.push({ text: text.slice(j, j + needle.length), hit: true })
    i = j + needle.length
  }
  if (i < text.length) parts.push({ text: text.slice(i), hit: false })
  return parts.length ? parts : [{ text, hit: false }]
}

function go(id: number) {
  openMenuId.value = null
  router.push(`/itineraries/${id}`)
}

function toggleCardMenu(id: number) {
  openMenuId.value = openMenuId.value === id ? null : id
}

function openShareModal(it: ItineraryDetail) {
  openMenuId.value = null
  shareTarget.value = it
}

function closeShareModal() {
  shareTarget.value = null
}

async function load() {
  loading.value = true
  try {
    const data = await listItineraries({
      page: page.value,
      page_size: PAGE_SIZE,
      q: query.value
    })
    items.value = data.itineraries
    total.value = data.total
    page.value = data.page
  } catch (e: any) {
    ui.toast(e?.message ?? '行程列表加载失败', 'error')
  } finally {
    loading.value = false
  }
}

function applySearch() {
  query.value = keyword.value.trim()
  page.value = 1
  void load()
}

function gotoPage(next: number) {
  if (next < 1 || next > totalPages.value) return
  page.value = next
  void load()
}

async function removeCard(it: ItineraryDetail) {
  openMenuId.value = null
  const dest = it.plan.destination || '未命名'
  const sure = await ui.confirm(`确定删除「${dest}」的行程吗？`)
  if (!sure) return
  deletingId.value = it.id
  try {
    await deleteItinerary(it.id)
    ui.toast('行程已删除', 'success')
    if (items.value.length === 1 && page.value > 1) page.value -= 1
    await load()
  } catch (err: any) {
    ui.toast(err?.message ?? '删除失败', 'error')
  } finally {
    deletingId.value = null
  }
}

function onDocPointerDown(e: PointerEvent) {
  if (openMenuId.value === null) return
  const target = e.target as HTMLElement | null
  if (target?.closest('.trip__menu-wrap')) return
  openMenuId.value = null
}

function onDocKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape') {
    if (openMenuId.value !== null) openMenuId.value = null
    if (shareTarget.value) shareTarget.value = null
  }
}

let searchTimer: number | null = null
watch(keyword, () => {
  if (searchTimer) window.clearTimeout(searchTimer)
  searchTimer = window.setTimeout(() => {
    searchTimer = null
    const next = keyword.value.trim()
    if (next === query.value) return
    applySearch()
  }, 320)
})

onMounted(() => {
  document.addEventListener('pointerdown', onDocPointerDown)
  document.addEventListener('keydown', onDocKeydown)
  void load()
})

onUnmounted(() => {
  document.removeEventListener('pointerdown', onDocPointerDown)
  document.removeEventListener('keydown', onDocKeydown)
  if (searchTimer) {
    window.clearTimeout(searchTimer)
    searchTimer = null
  }
})
</script>

<template>
  <div class="it-page">
    <AppNavbar />
    <main id="main" tabindex="-1">
      <div class="container page">
        <div class="page-head">
          <div>
            <p class="eyebrow">MY ROUTES</p>
            <h1 class="page-title">我的行程</h1>
            <p class="section-sub">AI 从对话里整理好的出行方案，支持随时调整与一键分享</p>
          </div>
          <span v-if="total > 0" class="it-count tabular-nums">共 {{ total }} 份行程</span>
        </div>

        <!-- 搜索 + 状态筛选 + 排序工具栏 -->
        <div class="it-controls">
          <form class="it-search" @submit.prevent="applySearch">
            <span class="it-search__ico" aria-hidden="true">
              <TravelIcon name="search" :size="16" />
            </span>
            <input
              v-model="keyword"
              class="it-search__input"
              type="search"
              placeholder="搜索目的地、车次或关键词…"
              aria-label="搜索行程"
            />
            <button v-if="keyword" class="it-search__clear" type="button" aria-label="清空搜索词" @click="keyword = ''; applySearch()">
              ✕
            </button>
          </form>

          <div class="it-filters" role="group" aria-label="按行程状态筛选">
            <button
              v-for="tab in filterTabs"
              :key="tab.key"
              type="button"
              class="it-filter"
              :class="{ 'is-active': activeFilter === tab.key }"
              @click="activeFilter = tab.key"
            >
              <span>{{ tab.label }}</span>
              <span class="it-filter__num tabular-nums">{{ statusCounts[tab.key] }}</span>
            </button>
          </div>

          <select v-model="sortBy" class="it-sort" aria-label="排序方式">
            <option value="updated">按最近更新</option>
            <option value="depart-asc">出发日期从近到远</option>
            <option value="depart-desc">出发日期从远到近</option>
            <option value="created-desc">创建时间从新到旧</option>
            <option value="created-asc">创建时间从旧到新</option>
            <option value="budget-asc">预算从低到高</option>
            <option value="budget-desc">预算从高到低</option>
            <option value="days-desc">天数从多到少</option>
          </select>
        </div>

        <!-- 加载态 -->
        <div v-if="loading" class="empty">
          <span class="loader-route" aria-hidden="true">
            <svg viewBox="0 0 120 24" fill="none">
              <path id="loadPath" d="M2 20 C 30 4, 60 4, 118 20" stroke="currentColor" stroke-width="1.6" stroke-dasharray="3 6" stroke-linecap="round" />
              <circle r="4" fill="currentColor">
                <animateMotion dur="1.5s" repeatCount="indefinite">
                  <mpath href="#loadPath" />
                </animateMotion>
              </circle>
            </svg>
          </span>
          <p>{{ PAGE_COPY.itinerariesLoading }}</p>
        </div>

        <!-- 搜索无结果 -->
        <div v-else-if="isNoMatch" class="card empty empty--rich">
          <h3>没有匹配的行程</h3>
          <p>换个目的地关键词试试，或清空搜索查看全部。</p>
          <button class="btn btn-ghost btn-gap" type="button" @click="keyword = ''; applySearch()">
            清空搜索
          </button>
        </div>

        <!-- 空状态 -->
        <div v-else-if="isEmpty" class="card empty empty--rich">
          <span class="empty__art" aria-hidden="true">
            <svg viewBox="0 0 120 96" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
              <path d="M10 78 L 40 34 L 60 62 L 78 38 L 110 78 Z" />
              <circle cx="92" cy="22" r="9" />
              <path d="M14 88 h 92" stroke-dasharray="4 7" />
              <path d="M30 88 C 50 70, 70 70, 96 84" stroke-dasharray="2 7" opacity="0.6" />
            </svg>
          </span>
          <h3>{{ PAGE_COPY.itinerariesEmptyTitle }}</h3>
          <p>{{ PAGE_COPY.itinerariesEmptyDesc }}</p>
          <RouterLink to="/chat" class="btn btn-cta btn-gap">
            <TravelIcon name="compass" :size="17" />
            {{ PAGE_COPY.itinerariesEmptyCta }}
          </RouterLink>
        </div>

        <!-- 筛选无结果 -->
        <div v-else-if="!visibleCards.length" class="card empty empty--rich">
          <h3>该状态下暂无行程</h3>
          <p>切换上方状态标签，或重新开始一段新的规划。</p>
          <button class="btn btn-ghost btn-gap" type="button" @click="activeFilter = 'all'">
            查看全部行程
          </button>
        </div>

        <!-- 3 列实景卡片网格 -->
        <div v-else class="trip-grid">
          <article
            v-for="c in visibleCards"
            :key="c.it.id"
            class="trip"
            tabindex="0"
            @click="go(c.it.id)"
            @keydown.enter="go(c.it.id)"
          >
            <div class="trip__cover">
              <img
                v-if="c.cover.image"
                :src="c.cover.image"
                :alt="c.cover.alt"
                loading="lazy"
              />
              <div
                v-else
                class="trip__cover-fallback"
                :style="{ background: c.cover.gradient }"
              >
                <span class="trip__cover-sub">{{ c.cover.sublabel }}</span>
                <span class="trip__cover-city">{{ c.cover.label }}</span>
              </div>

              <span class="trip__status" :class="c.statusMeta.cls">
                <i class="trip__status-dot" aria-hidden="true"></i>
                {{ c.statusMeta.label }}
              </span>

              <!-- 右上角更多操作菜单 -->
              <div class="trip__menu-wrap" @click.stop>
                <button
                  type="button"
                  class="trip__more"
                  :aria-expanded="openMenuId === c.it.id"
                  aria-haspopup="menu"
                  :aria-label="`${c.it.plan.destination} 更多操作`"
                  @click="toggleCardMenu(c.it.id)"
                >
                  ···
                </button>
                <div v-if="openMenuId === c.it.id" class="trip__menu" role="menu">
                  <button
                    type="button"
                    class="trip__menu-item"
                    role="menuitem"
                    @click="openShareModal(c.it)"
                  >
                    <TravelIcon name="spark" :size="14" />
                    分享行程
                  </button>
                  <button
                    type="button"
                    class="trip__menu-item trip__menu-item--danger"
                    role="menuitem"
                    :disabled="deletingId === c.it.id"
                    @click="removeCard(c.it)"
                  >
                    <TravelIcon name="edit" :size="14" />
                    {{ deletingId === c.it.id ? '删除中…' : '删除行程' }}
                  </button>
                </div>
              </div>

              <span class="trip__days tabular-nums">{{ c.it.plan.days }} 天</span>
            </div>

            <div class="trip__body">
              <h3 class="trip__title"><template v-for="(part, pi) in highlightParts(c.it.plan.destination)" :key="pi"><mark v-if="part.hit" class="trip__hl">{{ part.text }}</mark><template v-else>{{ part.text }}</template></template></h3>

              <div class="trip__meta">
                <span>
                  <TravelIcon name="map" :size="13" />
                  {{ c.transport.primary?.from ? `${c.transport.primary.from} → ${c.it.plan.destination}` : c.it.plan.destination }}
                </span>
                <span>
                  <TravelIcon name="clock" :size="13" />
                  {{ c.startDate || formatDateTime(c.it.updated_at).slice(0, 10) }}
                </span>
                <span v-if="c.activityCount > 0">
                  <TravelIcon name="compass" :size="13" />
                  {{ c.activityCount }} 项安排
                </span>
              </div>

              <div v-if="c.prefs.length" class="trip__prefs">
                <span
                  v-for="p in c.prefs"
                  :key="p"
                  class="ptag"
                  :class="`ptag--${preferenceTone(p)}`"
                >{{ p }}</span>
                <span v-if="c.extraPrefs" class="ptag ptag--plain">+{{ c.extraPrefs }}</span>
              </div>

              <footer class="trip__foot">
                <span class="trip__budget tabular-nums">
                  <template v-if="c.it.plan.budget != null">
                    <small>预算</small> ¥{{ c.it.plan.budget.toLocaleString() }}
                  </template>
                  <template v-else>
                    <small>预算待定</small>
                  </template>
                </span>
                <span class="trip__go">
                  查看详情
                  <TravelIcon name="arrow-right" :size="14" />
                </span>
              </footer>
            </div>
          </article>

          <!-- 末尾虚线「规划下一段旅程」卡片 -->
          <RouterLink to="/chat" class="trip-add">
            <span class="trip-add__ico" aria-hidden="true">
              <TravelIcon name="plus" :size="24" />
            </span>
            <strong>规划下一段旅程</strong>
            <span>告诉 AI 想去的城市与天数，30 秒生成详细方案</span>
          </RouterLink>
        </div>

        <nav v-if="total > PAGE_SIZE" class="it-pager" aria-label="行程分页">
          <button class="btn btn-ghost btn--sm" type="button" :disabled="!hasPrev" @click="gotoPage(page - 1)">
            上一页
          </button>
          <span class="it-pager__info tabular-nums">第 {{ page }} / {{ totalPages }} 页 · 共 {{ total }} 份</span>
          <button class="btn btn-ghost btn--sm" type="button" :disabled="!hasNext" @click="gotoPage(page + 1)">
            下一页
          </button>
        </nav>
      </div>
    </main>

    <!-- 分享弹窗：复用现有真实 SharePanel 组件 -->
    <Teleport to="body">
      <template v-if="shareTarget">
        <div class="share-backdrop" aria-hidden="true" @click="closeShareModal"></div>
        <div
          class="share-dialog"
          role="dialog"
          aria-modal="true"
          :aria-label="`分享 ${shareTarget.plan.destination}`"
        >
          <header class="share-dialog__head">
            <div>
              <h2>分享「{{ shareTarget.plan.destination }}」</h2>
              <p>生成加密或免密链接，同行伙伴免登录也能直接查看</p>
            </div>
            <button
              type="button"
              class="share-dialog__close"
              aria-label="关闭分享弹窗"
              @click="closeShareModal"
            >
              ✕
            </button>
          </header>
          <div class="share-dialog__body">
            <SharePanel :itinerary-id="shareTarget.id" />
          </div>
        </div>
      </template>
    </Teleport>

    <AppFooter />
    <BackToTop />
  </div>
</template>

<style scoped>
.it-page {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}
.it-page > main {
  flex: 1;
}
.it-page .page {
  padding-top: calc(var(--nav-h) + 18px);
}
.it-count {
  display: inline-flex;
  align-items: center;
  padding: 6px 14px;
  border-radius: 999px;
  background: var(--panel);
  border: 1px solid var(--border);
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--text2);
}

/* ==================== 筛选工具栏 ==================== */
.it-controls {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 24px;
}

.it-search {
  position: relative;
  display: flex;
  align-items: center;
  flex: 1;
  min-width: 220px;
  background: var(--panel);
  border: 1px solid var(--border);
  border-radius: 999px;
  padding: 0 14px;
  transition: border-color 0.2s, box-shadow 0.2s;
}
.it-search:focus-within {
  border-color: var(--prim);
  box-shadow: 0 0 0 3px var(--primary-soft);
}
.it-search__ico {
  color: var(--text3);
  display: inline-flex;
  margin-right: 8px;
}
.it-search__input {
  flex: 1;
  min-width: 0;
  border: none;
  background: transparent;
  padding: 10px 0;
  font-size: 0.88rem;
  color: var(--text);
  outline: none;
}
.it-search__input::placeholder { color: var(--text3); }
.it-search__clear {
  border: none;
  background: transparent;
  color: var(--text3);
  font-size: 0.78rem;
  padding: 4px 6px;
  border-radius: 50%;
}
.it-search__clear:hover { color: var(--text); background: var(--panel2); }

.it-filters {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.it-filter {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: var(--panel);
  color: var(--text2);
  font-size: 0.82rem;
  font-weight: 500;
  transition: background-color 0.18s, border-color 0.18s, color 0.18s;
}
.it-filter:hover { border-color: var(--blue-300); color: var(--text); }
.it-filter.is-active {
  background: var(--primary);
  border-color: var(--primary);
  color: #fff;
  font-weight: 600;
}
.it-filter__num {
  font-size: 0.74rem;
  opacity: 0.78;
}

.it-sort {
  padding: 9px 14px;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: var(--panel);
  color: var(--text2);
  font-size: 0.82rem;
  font-weight: 500;
  cursor: pointer;
}
.it-sort:focus {
  outline: none;
  border-color: var(--prim);
  box-shadow: 0 0 0 3px var(--primary-soft);
}

/* ==================== 3 列实景行程卡片网格 ==================== */
.trip-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 20px;
}

.trip {
  position: relative;
  display: flex;
  flex-direction: column;
  background: var(--panel);
  border: 1px solid var(--hairline);
  border-radius: var(--r-l);
  box-shadow: var(--shadow-sm);
  cursor: pointer;
  overflow: hidden;
  transition: transform 0.24s cubic-bezier(0.2, 0.7, 0.2, 1), box-shadow 0.24s, border-color 0.24s;
}
.trip:hover,
.trip:focus-visible {
  transform: translateY(-4px);
  box-shadow: var(--shadow-lift);
  border-color: var(--blue-200);
  outline: none;
}

.trip__cover {
  position: relative;
  height: 176px;
  overflow: hidden;
  background: var(--panel2);
}
.trip__cover img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
  transition: transform 0.45s cubic-bezier(0.2, 0.7, 0.2, 1);
}
.trip:hover .trip__cover img { transform: scale(1.04); }

.trip__cover-fallback {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  padding: 18px 20px;
  color: #fff;
}
.trip__cover-sub {
  font-size: 0.68rem;
  font-weight: 700;
  letter-spacing: 0.14em;
  opacity: 0.72;
}
.trip__cover-city {
  margin-top: 2px;
  font-size: 1.75rem;
  font-weight: 800;
  letter-spacing: -0.02em;
  line-height: 1.15;
  text-shadow: 0 2px 10px rgba(0, 0, 0, 0.24);
}

/* 左上状态徽标 */
.trip__status {
  position: absolute;
  top: 12px;
  left: 12px;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 0.74rem;
  font-weight: 600;
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
}
.trip__status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
}
.st--upcoming {
  background: rgba(16, 185, 129, 0.9);
  color: #fff;
}
.st--planning {
  background: rgba(29, 111, 224, 0.9);
  color: #fff;
}
.st--done {
  background: rgba(15, 23, 42, 0.68);
  color: #e2e8f0;
}

/* 右下天数胶囊 */
.trip__days {
  position: absolute;
  right: 12px;
  bottom: 12px;
  padding: 4px 10px;
  border-radius: 999px;
  background: rgba(15, 23, 42, 0.65);
  color: #fff;
  font-size: 0.75rem;
  font-weight: 600;
  backdrop-filter: blur(6px);
  -webkit-backdrop-filter: blur(6px);
}

/* 右上角三点菜单 */
.trip__menu-wrap {
  position: absolute;
  top: 10px;
  right: 10px;
  z-index: 4;
}
.trip__more {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  border: none;
  background: rgba(15, 23, 42, 0.54);
  color: #fff;
  font-size: 0.95rem;
  letter-spacing: 0.04em;
  display: grid;
  place-items: center;
  backdrop-filter: blur(6px);
  -webkit-backdrop-filter: blur(6px);
  transition: background-color 0.18s;
}
.trip__more:hover { background: rgba(15, 23, 42, 0.8); }

.trip__menu {
  position: absolute;
  top: calc(100% + 6px);
  right: 0;
  min-width: 136px;
  padding: 5px;
  border-radius: 12px;
  background: var(--panel);
  border: 1px solid var(--border);
  box-shadow: var(--shadow-md);
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.trip__menu-item {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 8px 10px;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: var(--text);
  font-size: 0.82rem;
  font-weight: 500;
  text-align: left;
}
.trip__menu-item:hover:not(:disabled) { background: var(--panel2); }
.trip__menu-item--danger { color: var(--danger); }
.trip__menu-item--danger:hover:not(:disabled) { background: rgba(229, 72, 77, 0.1); }

/* 卡片正文 */
.trip__body {
  flex: 1;
  display: flex;
  flex-direction: column;
  padding: 16px 18px 18px;
}
.trip__title {
  font-family: var(--font-display);
  font-size: 1.15rem;
  font-weight: 700;
  color: var(--text);
  line-height: 1.3;
  letter-spacing: -0.01em;
}
.trip__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 14px;
  margin-top: 9px;
  font-size: 0.8rem;
  color: var(--text2);
}
.trip__meta > span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  min-width: 0;
  /* 日期/路线不许在中间断行，整段换到下一行 */
  white-space: nowrap;
}
.trip__meta :deep(svg) { color: var(--text3); flex-shrink: 0; }

.trip__prefs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 12px;
}

.trip__foot {
  margin-top: auto;
  padding-top: 14px;
  border-top: 1px solid var(--hairline);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.trip__budget {
  white-space: nowrap;
  font-size: 1.02rem;
  font-weight: 700;
  color: var(--text);
}
.trip__budget small {
  font-size: 0.74rem;
  font-weight: 500;
  color: var(--text3);
  margin-right: 3px;
}
.trip__go {
  /* 「查看详情」不许被挤成两行 */
  white-space: nowrap;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--prim);
  transition: gap 0.18s;
}
.trip:hover .trip__go { gap: 7px; }

/* 虚线新增卡片 */
.trip-add {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  gap: 8px;
  min-height: 290px;
  padding: 28px 22px;
  border: 1.5px dashed var(--border-strong);
  border-radius: var(--r-l);
  background: transparent;
  color: var(--text2);
  transition: border-color 0.2s, background-color 0.2s, color 0.2s, transform 0.2s;
}
.trip-add:hover {
  border-color: var(--prim);
  background: var(--primary-soft);
  color: var(--prim);
  transform: translateY(-3px);
}
.trip-add__ico {
  width: 48px;
  height: 48px;
  border-radius: 50%;
  background: var(--panel);
  border: 1px solid var(--border);
  display: grid;
  place-items: center;
  color: var(--prim);
  margin-bottom: 4px;
}
.trip-add strong { font-size: 0.96rem; color: var(--text); }
.trip-add span { font-size: 0.8rem; color: var(--text3); max-width: 22ch; line-height: 1.55; }

/* 分页 */
.it-pager {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 14px;
  margin: 28px 0 8px;
  flex-wrap: wrap;
}
.it-pager__info { font-size: 0.84rem; color: var(--text2); }

/* 加载态与空状态 */
.btn-gap { margin-top: 18px; }
.loader-route {
  display: block;
  width: 120px;
  height: 24px;
  margin: 0 auto 14px;
  color: var(--prim);
}
.empty--rich { padding: 56px 24px; }
.empty__art {
  display: block;
  width: 128px;
  height: 102px;
  margin: 0 auto 20px;
  color: var(--prim);
  opacity: 0.85;
}
.empty__art svg { width: 100%; height: 100%; }
.empty--rich h3 { font-family: var(--font-display); font-size: 1.3rem; }
.empty--rich p { max-width: 32em; margin: 8px auto 0; line-height: 1.75; }

/* 分享弹窗 */
.share-backdrop {
  position: fixed;
  inset: 0;
  z-index: 90;
  background: rgba(14, 26, 41, 0.56);
  backdrop-filter: blur(4px);
}
.share-dialog {
  position: fixed;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  z-index: 95;
  width: min(680px, calc(100vw - 28px));
  max-height: calc(100vh - 48px);
  display: flex;
  flex-direction: column;
  background: var(--panel);
  border: 1px solid var(--border);
  border-radius: var(--r-l);
  box-shadow: var(--shadow-lg);
  overflow: hidden;
}
.share-dialog__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 18px 22px;
  border-bottom: 1px solid var(--border);
}
.share-dialog__head h2 { font-size: 1.08rem; font-weight: 700; }
.share-dialog__head p { font-size: 0.8rem; color: var(--text3); margin-top: 3px; }
.share-dialog__close {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  border: 1px solid var(--border);
  background: var(--panel2);
  color: var(--text2);
  display: grid;
  place-items: center;
  flex-shrink: 0;
}
.share-dialog__close:hover { color: var(--text); border-color: var(--prim); }
.share-dialog__body {
  padding: 18px 22px 22px;
  overflow-y: auto;
}

@media (max-width: 1040px) {
  .trip-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 680px) {
  .it-controls { flex-direction: column; align-items: stretch; }
  .trip-grid { grid-template-columns: 1fr; gap: 16px; }
  .trip-add { min-height: 180px; }
}
.trip__hl {
  background: var(--gold-soft); color: inherit;
  border-radius: 3px; padding: 0 1px;
}
</style>
