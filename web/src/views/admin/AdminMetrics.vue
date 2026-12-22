<script setup lang="ts">
/**
 * 运行指标（可观测性）。
 *
 * 这一页回答的是「优化到底有没有效」：调了提示词后结构校验通过率是否上升、
 * 接入缓存后命中率与工具延迟分位是否下降。没有这些数字，改动只能靠感觉。
 */
import { computed, onMounted, ref } from 'vue'
import { getMetrics, getMetricsTrend, type MetricsSnapshot, type MetricsTrendPoint } from '@/api/admin'
import LineChart from '@/components/charts/LineChart.vue'
import TravelIcon from '@/components/TravelIcon.vue'
import { useUiStore } from '@/stores/ui'

const ui = useUiStore()

const loading = ref(true)
const snap = ref<MetricsSnapshot | null>(null)
const trend = ref<MetricsTrendPoint[]>([])
const days = ref(7)

function pct(v: number | undefined): string {
  if (v === undefined || v === null) return '—'
  return `${(v * 100).toFixed(1)}%`
}

/** 分位标签 le_500 → ≤500ms；gt_10000 → >10000ms */
function latencyLabel(label: string | null | undefined): string {
  if (!label) return '—'
  if (label.startsWith('le_')) return `≤ ${label.slice(3)}ms`
  if (label.startsWith('gt_')) return `> ${label.slice(3)}ms`
  return label
}

const toolRows = computed(() => {
  const tools = snap.value?.tools ?? {}
  return Object.entries(tools).map(([name, m]) => ({
    name,
    calls: m.calls ?? 0,
    hitRate: m.cache_hit_rate ?? 0,
    errRate: m.error_rate ?? 0,
    p50: latencyLabel(m.p50),
    p95: latencyLabel(m.p95),
    avg: m.avg_ms !== undefined ? `${m.avg_ms} ms` : '—'
  }))
})

const ex = computed(() => snap.value?.extraction)
const chat = computed(() => snap.value?.chat)
const cache = computed(() => snap.value?.cache)

const trendPoints = computed(() => ({
  calls: trend.value.map((t) => ({ label: t.date, value: t.tool_calls })),
  cache: trend.value.map((t) => ({ label: t.date, value: Math.round(t.cache_hit_rate * 100) })),
  pass: trend.value.map((t) => ({ label: t.date, value: Math.round(t.extract_pass_rate * 100) }))
}))

async function load() {
  loading.value = true
  try {
    const [s, t] = await Promise.all([getMetrics(), getMetricsTrend(days.value)])
    snap.value = s
    trend.value = t.trend
  } catch (e: any) {
    ui.toast(e?.message ?? '指标加载失败', 'error')
  } finally {
    loading.value = false
  }
}

async function switchDays(next: number) {
  days.value = next
  try {
    trend.value = (await getMetricsTrend(next)).trend
  } catch (e: any) {
    ui.toast(e?.message ?? '趋势加载失败', 'error')
  }
}

onMounted(load)
</script>

<template>
  <div class="metrics">
    <div v-if="loading" class="metrics__skeleton" aria-label="正在加载运行指标">
      <div class="metrics__cards">
        <div v-for="n in 4" :key="n" class="mcard mcard--skel">
          <span class="sk-line sk-line--sm"></span>
          <span class="sk-line sk-line--lg"></span>
          <span class="sk-line sk-line--xs"></span>
        </div>
      </div>
      <div class="card metrics__panel">
        <span class="sk-line sk-line--md"></span>
        <div class="sk-box"></div>
      </div>
    </div>

    <template v-else-if="snap && !snap.available">
      <p class="empty">指标暂不可用（Redis 读取失败）。</p>
    </template>

    <template v-else-if="snap">
      <!-- 概览 -->
      <div class="metrics__cards">
        <div class="mcard">
          <div class="mcard__top">
            <p class="mcard__label">工具调用</p>
            <span class="glow-badge glow-badge--blue" aria-hidden="true">
              <TravelIcon name="activity" :size="17" />
            </span>
          </div>
          <p class="mcard__value tabular-nums">{{ snap.counters?.['tool.total.calls'] ?? 0 }}</p>
          <p class="mcard__sub">今日累计 · 含各层子 Agent 与 MCP 工具</p>
        </div>
        <div class="mcard">
          <div class="mcard__top">
            <p class="mcard__label">缓存命中率</p>
            <span class="glow-badge glow-badge--emerald" aria-hidden="true">
              <TravelIcon name="spark" :size="17" />
            </span>
          </div>
          <p class="mcard__value tabular-nums">{{ pct(cache?.hit_rate) }}</p>
          <p class="mcard__sub">{{ cache?.hit ?? 0 }} / {{ cache?.total ?? 0 }} 次</p>
        </div>
        <div class="mcard">
          <div class="mcard__top">
            <p class="mcard__label">结构校验通过率</p>
            <span class="glow-badge glow-badge--violet" aria-hidden="true">
              <TravelIcon name="shield" :size="17" />
            </span>
          </div>
          <p class="mcard__value tabular-nums">{{ pct(ex?.pass_rate) }}</p>
          <p class="mcard__sub">{{ ex?.ok ?? 0 }} / {{ ex?.total ?? 0 }} 次提取</p>
        </div>
        <div class="mcard">
          <div class="mcard__top">
            <p class="mcard__label">对话错误率</p>
            <span class="glow-badge glow-badge--rose" aria-hidden="true">
              <TravelIcon name="clock" :size="17" />
            </span>
          </div>
          <p class="mcard__value tabular-nums">{{ pct(chat?.error_rate) }}</p>
          <p class="mcard__sub">{{ chat?.errors ?? 0 }} / {{ chat?.total ?? 0 }} 次对话</p>
        </div>
      </div>

      <!-- 提取路径 -->
      <section class="card metrics__panel">
        <header class="metrics__head">
          <h2>结构化提取路径</h2>
          <span class="metrics__hint">反映模型通道对强制工具调用的支持情况</span>
        </header>
        <div class="paths">
          <div class="paths__item">
            <span class="paths__dot paths__dot--ok"></span>
            <span>工具调用路径</span>
            <strong>{{ ex?.via_tool_call ?? 0 }}</strong>
          </div>
          <div class="paths__item">
            <span class="paths__dot paths__dot--warn"></span>
            <span>提示词回退路径</span>
            <strong>{{ ex?.via_fallback ?? 0 }}</strong>
          </div>
          <div class="paths__item">
            <span class="paths__dot"></span>
            <span>工具路径占比</span>
            <strong>{{ pct(ex?.tool_call_ratio) }}</strong>
          </div>
        </div>
      </section>

      <!-- 工具明细 -->
      <section class="card metrics__panel">
        <header class="metrics__head">
          <h2>工具调用明细</h2>
        </header>
        <div class="table-wrap" tabindex="0" role="region" aria-label="工具调用明细">
          <table class="table">
            <thead>
              <tr>
                <th>工具</th>
                <th>调用</th>
                <th>缓存命中率</th>
                <th>错误率</th>
                <th>P50</th>
                <th>P95</th>
                <th>均值</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in toolRows" :key="row.name">
                <td class="table__mono">{{ row.name }}</td>
                <td class="tabular-nums">{{ row.calls }}</td>
                <td class="tabular-nums">{{ pct(row.hitRate) }}</td>
                <td class="tabular-nums">{{ pct(row.errRate) }}</td>
                <td class="table__mono tabular-nums">{{ row.p50 }}</td>
                <td class="table__mono tabular-nums">{{ row.p95 }}</td>
                <td class="table__mono tabular-nums">{{ row.avg }}</td>
              </tr>
              <tr v-if="!toolRows.length">
                <td colspan="7" class="table__empty">今日暂无工具调用</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p class="metrics__note">
          延迟为近似分位：后端按固定桶计数（≤100ms / ≤500ms / ≤1s / ≤3s / ≤10s / &gt;10s），
          因此这里显示的是「落在哪个桶以内」，而非毫秒级精确值。
        </p>
      </section>

      <!-- 趋势 -->
      <section class="card metrics__panel">
        <header class="metrics__head">
          <h2>指标趋势</h2>
          <div class="metrics__segments">
            <button
              v-for="d in [7, 14, 30]"
              :key="d"
              class="seg"
              :class="{ 'seg--on': days === d }"
              @click="switchDays(d)"
            >
              {{ d }} 天
            </button>
          </div>
        </header>
        <div class="metrics__charts">
          <div>
            <p class="metrics__chart-title">工具调用次数</p>
            <LineChart :points="trendPoints.calls" unit="次" :dots="false" />
          </div>
          <div>
            <p class="metrics__chart-title">缓存命中率（%）</p>
            <LineChart :points="trendPoints.cache" unit="%" :dots="false" />
          </div>
          <div>
            <p class="metrics__chart-title">结构校验通过率（%）</p>
            <LineChart :points="trendPoints.pass" unit="%" :dots="false" />
          </div>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.metrics__skeleton { display: flex; flex-direction: column; gap: 6px; }
.mcard--skel { display: flex; flex-direction: column; gap: 10px; min-height: 106px; }
.sk-line {
  display: block;
  height: 12px;
  border-radius: 6px;
  background: linear-gradient(90deg, var(--panel2) 25%, var(--hairline) 45%, var(--panel2) 65%);
  background-size: 300% 100%;
  animation: metricsSkel 1.3s ease infinite;
}
.sk-line--sm { width: 46%; }
.sk-line--md { width: 28%; height: 14px; margin-bottom: 16px; }
.sk-line--lg { width: 60%; height: 24px; }
.sk-line--xs { width: 58%; height: 10px; }
.sk-box {
  height: 160px;
  border-radius: 12px;
  background: linear-gradient(90deg, var(--panel2) 25%, var(--hairline) 45%, var(--panel2) 65%);
  background-size: 300% 100%;
  animation: metricsSkel 1.3s ease infinite;
}
@keyframes metricsSkel {
  0% { background-position: 100% 50%; }
  100% { background-position: 0 50%; }
}

.metrics__cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(176px, 1fr));
  gap: 16px;
  margin-bottom: 20px;
}
.mcard {
  background: var(--panel);
  border: 1px solid var(--hairline);
  border-radius: var(--r-m);
  padding: 18px 20px;
  box-shadow: var(--shadow-sm);
  transition: transform 0.18s, box-shadow 0.18s;
}
.mcard:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow);
}
.mcard__top { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 8px; }
.mcard__label { font-size: 0.78rem; font-weight: 600; color: var(--text3); margin: 0; }
.mcard__value {
  font-family: var(--font-display);
  font-size: 1.56rem;
  font-weight: 800;
  letter-spacing: -0.025em;
  font-variant-numeric: tabular-nums;
}
.mcard__sub { margin-top: 6px; font-size: 0.75rem; color: var(--text3); }

.metrics__panel { padding: 20px 22px; margin-bottom: 20px; }
.metrics__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
  flex-wrap: wrap;
}
.metrics__head h2 { font-size: 0.98rem; font-weight: 700; }
.metrics__hint { font-size: 0.75rem; color: var(--text3); }

.paths { display: flex; flex-wrap: wrap; gap: 12px; }
.paths__item {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 9px 14px;
  border-radius: 10px;
  background: var(--panel2);
  border: 1px solid var(--hairline);
  font-size: 0.84rem;
  color: var(--text2);
}
.paths__item strong { color: var(--text); font-family: var(--mono); }
.paths__dot { width: 8px; height: 8px; border-radius: 50%; background: var(--text3); }
.paths__dot--ok { background: var(--success); }
.paths__dot--warn { background: var(--warn); }

.table-wrap {
  overflow: auto;
  max-block-size: min(460px, 70vh);
  border-radius: 10px;
  border: 1px solid var(--hairline);
}
.table { width: 100%; border-collapse: separate; border-spacing: 0; font-size: 0.84rem; }
.table thead { position: sticky; top: 0; z-index: 1; }
.table th {
  text-align: left;
  font-weight: 600;
  color: var(--text3);
  font-size: 0.75rem;
  padding: 11px 14px;
  background: var(--panel2);
  border-bottom: 1px solid var(--hairline);
  white-space: nowrap;
}
.table td {
  padding: 11px 14px;
  border-bottom: 1px solid var(--hairline);
  transition: background-color 0.14s;
}
.table tbody tr:last-child td { border-bottom: none; }
.table tbody tr:hover td { background: var(--panel2); }
.table__mono { font-family: var(--mono); font-size: 0.8rem; }
.table__empty { text-align: center; color: var(--text3); padding: 28px 0; }

.metrics__note { margin-top: 12px; font-size: 0.74rem; color: var(--text3); line-height: 1.6; }

.metrics__segments {
  display: inline-flex;
  gap: 2px;
  padding: 3px;
  border-radius: 10px;
  background: var(--panel2);
  border: 1px solid var(--hairline);
}
.seg {
  padding: 5px 12px;
  border-radius: 7px;
  border: none;
  background: transparent;
  font-size: 0.78rem;
  font-weight: 550;
  color: var(--text2);
  transition: background-color 0.16s, color 0.16s, box-shadow 0.16s;
}
.seg:hover { color: var(--text); }
.seg--on {
  background: var(--panel);
  color: var(--prim);
  font-weight: 650;
  box-shadow: var(--shadow-sm);
}

/*
 * 三张图固定三列：auto-fit 在容器约 800px 时会排成 2+1，
 * 第三张独占一行、右侧大片空白。窄屏再降为单列。
 */
.metrics__charts {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 22px;
}
@media (max-width: 1080px) {
  .metrics__charts { grid-template-columns: minmax(0, 1fr); }
}
.metrics__chart-title { font-size: 0.8rem; color: var(--text2); margin-bottom: 6px; }
</style>
