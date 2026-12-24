<script setup lang="ts">
/**
 * 管理台外壳（Shadcn/Linear × SoybeanAdmin 轻奢融合版）：
 * - 可折叠分组侧边栏 + 移动端抽屉
 * - 56px 吸顶命令栏：面包屑 + 实时 AI 通道状态胶囊 + 一键刷新 + 全屏切换 + 主题切换
 * - Soybean 风格多页签栏（Multi-Tabs Bar）：快速切换、可关闭、固定总览页
 * - 全套统一视觉 Token（.adm-shell 作用域下无缝贯穿所有子页，消除新旧拼接感）
 */
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'
import TravelIcon from '@/components/TravelIcon.vue'
import ThemeToggle from '@/components/ThemeToggle.vue'
import { getAiStatus, type AiPublicStatus } from '@/api/system'
import { useUserStore } from '@/stores/user'
import { roleLabel } from '@/utils/role'

interface NavItem {
  to: string
  label: string
  desc: string
  icon: string
  group: string
  exact?: boolean
  pinned?: boolean
}

const route = useRoute()
const router = useRouter()
const user = useUserStore()

const navGroups: { title: string; items: NavItem[] }[] = [
  {
    title: '概览与监控',
    items: [
      { to: '/admin', label: '控制台总览', desc: '核心指标、增长趋势与系统健康状态', icon: 'grid', group: '概览与监控', exact: true, pinned: true },
      { to: '/admin/metrics', label: '运行指标', desc: '工具延迟、缓存命中率与提取通过率', icon: 'activity', group: '概览与监控' }
    ]
  },
  {
    title: '业务运营',
    items: [
      { to: '/admin/users', label: '用户管理', desc: '成员检索、角色权限与账号启停控制', icon: 'users', group: '业务运营' },
      { to: '/admin/conversations', label: '会话洞察', desc: '活跃排行与 Token 消耗分布（不含内容）', icon: 'chat', group: '业务运营' }
    ]
  },
  {
    title: '系统与安全',
    items: [
      { to: '/admin/keys', label: '密钥与 AI 配置', desc: 'AI 供应商池、没 Token 公告与第三方集成密钥', icon: 'key', group: '系统与安全' },
      { to: '/admin/audit', label: '审计日志', desc: '管理端敏感写操作的全链路事务留痕', icon: 'file', group: '系统与安全' }
    ]
  }
]

const flatNav = navGroups.flatMap((g) => g.items)
const homeNav = flatNav[0]

const currentNav = computed(
  () => flatNav.find((n) => (n.exact ? route.path === n.to : route.path.startsWith(n.to))) ?? homeNav
)

const COLLAPSE_KEY = 'voyage:admin-side-collapsed'
const collapsed = ref(false)
const mobileOpen = ref(false)
const showSideText = computed(() => !collapsed.value || mobileOpen.value)
const aiStatus = ref<AiPublicStatus | null>(null)

/* ==================== Soybean 多页签栏 ==================== */
const openTabs = ref<NavItem[]>([homeNav])

function ensureTab(item: NavItem) {
  if (!openTabs.value.some((t) => t.to === item.to)) {
    openTabs.value = [...openTabs.value, item]
  }
}

watch(
  currentNav,
  (nav) => {
    if (nav) ensureTab(nav)
  },
  { immediate: true }
)

function closeTab(to: string) {
  const idx = openTabs.value.findIndex((t) => t.to === to)
  if (idx === -1 || openTabs.value[idx].pinned) return
  const wasActive = currentNav.value.to === to
  const next = openTabs.value.filter((t) => t.to !== to)
  openTabs.value = next.length ? next : [homeNav]
  if (wasActive) {
    const fallback = openTabs.value[Math.max(0, idx - 1)] ?? homeNav
    router.push(fallback.to)
  }
}

function closeOtherTabs() {
  const curr = currentNav.value
  openTabs.value = curr.to === homeNav.to ? [homeNav] : [homeNav, curr]
}

/* ==================== 一键刷新 & 全屏 ==================== */
const viewKey = ref(0)
const refreshing = ref(false)
const isFullscreen = ref(false)

function refreshCurrentView() {
  if (refreshing.value) return
  refreshing.value = true
  viewKey.value += 1
  void refreshAiStatus()
  setTimeout(() => {
    refreshing.value = false
  }, 520)
}

async function toggleFullscreen() {
  try {
    if (!document.fullscreenElement) {
      await document.documentElement.requestFullscreen()
    } else {
      await document.exitFullscreen()
    }
  } catch {
    /* 浏览器受限时静默忽略 */
  }
}

function onFullscreenChange() {
  isFullscreen.value = Boolean(document.fullscreenElement)
}

function isActive(n: NavItem): boolean {
  return n.exact ? route.path === n.to : route.path.startsWith(n.to)
}

function toggleCollapse() {
  collapsed.value = !collapsed.value
  try {
    localStorage.setItem(COLLAPSE_KEY, collapsed.value ? '1' : '0')
  } catch {
    /* 忽略受限存储 */
  }
}

async function refreshAiStatus() {
  try {
    aiStatus.value = await getAiStatus()
  } catch {
    /* 忽略瞬时网络失败 */
  }
}

function onAiStatusEvent() {
  void refreshAiStatus()
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && mobileOpen.value) mobileOpen.value = false
}

const displayName = computed(
  () => user.userInfo?.username || user.userInfo?.email || '管理员'
)
const initial = computed(() => displayName.value.slice(0, 1).toUpperCase())
const currentRole = computed(() => roleLabel(user.userInfo?.role))

onMounted(() => {
  try {
    collapsed.value = localStorage.getItem(COLLAPSE_KEY) === '1'
  } catch {
    collapsed.value = false
  }
  window.addEventListener('voyage:ai-status-updated', onAiStatusEvent)
  window.addEventListener('keydown', onKeydown)
  document.addEventListener('fullscreenchange', onFullscreenChange)
  void refreshAiStatus()
})

onUnmounted(() => {
  window.removeEventListener('voyage:ai-status-updated', onAiStatusEvent)
  window.removeEventListener('keydown', onKeydown)
  document.removeEventListener('fullscreenchange', onFullscreenChange)
})
</script>

<template>
  <div class="adm-shell" :class="{ 'is-collapsed': collapsed, 'is-mobile-open': mobileOpen }">
    <!-- 移动端遮罩 -->
    <div v-if="mobileOpen" class="adm-backdrop" aria-hidden="true" @click="mobileOpen = false"></div>

    <!-- 左侧分组侧边栏 -->
    <aside class="adm-side" aria-label="管理台导航">
      <div class="adm-brand">
        <RouterLink to="/admin" class="adm-logo" @click="mobileOpen = false">
          <span class="adm-logo__mark" aria-hidden="true">
            <img src="/voyage-icon-3.png?v=2" alt="" />
          </span>
          <span v-if="showSideText" class="adm-logo__text">Voyage <em>Console</em></span>
        </RouterLink>
      </div>

      <nav class="adm-nav">
        <div v-for="group in navGroups" :key="group.title" class="adm-nav__group">
          <p v-if="showSideText" class="adm-nav__label">{{ group.title }}</p>
          <RouterLink
            v-for="n in group.items"
            :key="n.to"
            :to="n.to"
            class="adm-nav__item"
            :class="{ 'is-active': isActive(n) }"
            :title="!showSideText ? n.label : undefined"
            @click="mobileOpen = false"
          >
            <TravelIcon :name="n.icon" :size="16" />
            <span v-if="showSideText" class="adm-nav__text">{{ n.label }}</span>
          </RouterLink>
        </div>
      </nav>

      <div class="adm-side__foot">
        <div class="adm-me" :title="displayName">
          <span class="adm-me__avatar" aria-hidden="true">{{ initial }}</span>
          <div v-if="showSideText" class="adm-me__info">
            <p class="adm-me__name">{{ displayName }}</p>
            <p class="adm-me__role">{{ currentRole }}</p>
          </div>
        </div>
        <RouterLink to="/" class="adm-back" :title="!showSideText ? '返回主站' : undefined" @click="mobileOpen = false">
          <TravelIcon name="arrow-left" :size="15" />
          <span v-if="showSideText">返回主站</span>
        </RouterLink>
      </div>
    </aside>

    <!-- 右侧主工作区 -->
    <div class="adm-main">
      <!-- 顶部命令栏 -->
      <header class="adm-header">
        <div class="adm-header__left">
          <button
            type="button"
            class="adm-icon-btn adm-icon-btn--desktop"
            :aria-label="collapsed ? '展开侧边栏' : '收起侧边栏'"
            :title="collapsed ? '展开侧边栏' : '收起侧边栏'"
            @click="toggleCollapse"
          >
            <TravelIcon name="panel" :size="16" />
          </button>
          <button
            type="button"
            class="adm-icon-btn adm-icon-btn--mobile"
            aria-label="打开管理导航"
            @click="mobileOpen = !mobileOpen"
          >
            <TravelIcon name="panel" :size="16" />
          </button>

          <nav class="adm-crumb" aria-label="当前位置">
            <span class="adm-crumb__root">{{ currentNav.group }}</span>
            <span class="adm-crumb__sep" aria-hidden="true">/</span>
            <span class="adm-crumb__curr">{{ currentNav.label }}</span>
          </nav>
        </div>

        <div class="adm-header__right">
          <!-- 实时 AI 通道状态胶囊：点一下直达密钥与 AI 配置中心 -->
          <RouterLink
            v-if="aiStatus"
            to="/admin/keys"
            class="adm-ai-pill"
            :class="aiStatus.available ? 'is-online' : 'is-paused'"
            :title="aiStatus.available ? 'AI 服务在线，点击管理密钥与模型' : 'AI 对话已暂停或未配置密钥，点击管理'"
          >
            <span class="adm-ai-pill__dot" aria-hidden="true"></span>
            <span class="adm-ai-pill__label">
              <template v-if="aiStatus.available">
                {{ aiStatus.active_provider_name || 'AI 在线' }}
                <em v-if="aiStatus.active_model">· {{ aiStatus.active_model }}</em>
              </template>
              <template v-else-if="aiStatus.paused">已暂停 · 没 Token 模式</template>
              <template v-else>未配置 AI 密钥</template>
            </span>
          </RouterLink>

          <button
            type="button"
            class="adm-icon-btn"
            :class="{ 'is-spinning': refreshing }"
            aria-label="刷新当前页面"
            title="刷新当前页面"
            @click="refreshCurrentView"
          >
            <TravelIcon name="refresh" :size="15" />
          </button>

          <button
            type="button"
            class="adm-icon-btn adm-icon-btn--desktop"
            :aria-label="isFullscreen ? '退出全屏' : '全屏显示'"
            :title="isFullscreen ? '退出全屏' : '全屏显示'"
            @click="toggleFullscreen"
          >
            <TravelIcon :name="isFullscreen ? 'minimize' : 'maximize'" :size="15" />
          </button>

          <ThemeToggle />

          <RouterLink to="/chat" class="adm-site-link">
            <TravelIcon name="compass" :size="14" />
            <span>去对话页</span>
          </RouterLink>
        </div>
      </header>

      <!-- Soybean 风格清爽多页签栏 -->
      <div class="adm-tabsbar" role="navigation" aria-label="已打开管理页面">
        <div class="adm-tabsbar__list">
          <div
            v-for="tab in openTabs"
            :key="tab.to"
            class="adm-tab"
            :class="{ 'is-active': isActive(tab) }"
          >
            <RouterLink :to="tab.to" class="adm-tab__link">
              <TravelIcon :name="tab.icon" :size="13" />
              <span>{{ tab.label }}</span>
            </RouterLink>
            <button
              v-if="!tab.pinned"
              type="button"
              class="adm-tab__close"
              :aria-label="`关闭 ${tab.label} 标签`"
              title="关闭标签"
              @click.stop="closeTab(tab.to)"
            >✕</button>
          </div>
        </div>
        <button
          v-if="openTabs.length > 2 || (openTabs.length === 2 && currentNav.to === homeNav.to)"
          type="button"
          class="adm-tabsbar__clear"
          title="关闭除当前与总览外的其他标签"
          @click="closeOtherTabs"
        >
          关闭其他
        </button>
      </div>

      <!-- 右侧独立滚动区：仅内容画布滚动，左侧导航 / 顶部命令栏 / 多页签栏纹丝不动 -->
      <div class="adm-scroll">
        <!-- 页面标题头（总览页有专属欢迎横幅，自动省略重复大标题） -->
        <div v-if="currentNav.to !== '/admin'" class="adm-subhead">
          <h1 class="adm-subhead__title">{{ currentNav.label }}</h1>
          <p class="adm-subhead__desc">{{ currentNav.desc }}</p>
        </div>

        <main id="main" tabindex="-1" class="adm-canvas" :class="{ 'adm-canvas--dash': currentNav.to === '/admin' }">
          <RouterView v-slot="{ Component }">
            <Transition name="adm-fade" mode="out-in">
              <component :is="Component" :key="`${route.path}:${viewKey}`" />
            </Transition>
          </RouterView>
        </main>
      </div>
    </div>
  </div>
</template>

<style scoped>
.adm-shell {
  --adm-bg: #f6f7f9;
  --adm-card: #ffffff;
  --adm-subtle: #f1f3f6;
  --adm-border: #e5e7eb;
  --adm-border-strong: #d1d5db;
  --adm-text: #0f172a;
  --adm-text2: #475569;
  --adm-text3: #64748b;
  --adm-accent: #18181b;
  --adm-accent-fg: #ffffff;
  --adm-brand: #2563eb;
  --adm-brand-soft: rgba(37, 99, 235, 0.09);
  --adm-radius: 12px;
  --adm-shadow: 0 1px 2px rgba(15, 23, 42, 0.04), 0 4px 12px rgba(15, 23, 42, 0.025);

  height: 100vh;
  height: 100dvh;
  overflow: hidden;
  display: grid;
  grid-template-columns: 244px minmax(0, 1fr);
  background: var(--adm-bg);
  color: var(--adm-text);
  transition: grid-template-columns 0.2s cubic-bezier(0.2, 0.7, 0.2, 1);
}
.adm-shell.is-collapsed {
  grid-template-columns: 68px minmax(0, 1fr);
}
:root[data-theme='dark'] .adm-shell {
  --adm-bg: #09090b;
  --adm-card: #121216;
  --adm-subtle: #1a1a20;
  --adm-border: #26262d;
  --adm-border-strong: #3a3a44;
  --adm-text: #fafafa;
  --adm-text2: #a1a1aa;
  --adm-text3: #71717a;
  --adm-accent: #fafafa;
  --adm-accent-fg: #09090b;
  --adm-brand: #60a5fa;
  --adm-brand-soft: rgba(96, 165, 250, 0.14);
  --adm-shadow: 0 1px 3px rgba(0, 0, 0, 0.4);
}

/* ==================== 左侧栏 ==================== */
.adm-side {
  height: 100%;
  min-height: 0;
  display: flex;
  flex-direction: column;
  padding: 14px 10px calc(14px + env(safe-area-inset-bottom));
  background: var(--adm-card);
  border-right: 1px solid var(--adm-border);
  z-index: 30;
  overflow: hidden;
}
.adm-brand {
  display: flex;
  align-items: center;
  height: 36px;
  padding: 0 8px;
  margin-bottom: 14px;
}
.adm-logo {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}
.adm-logo__mark {
  width: 28px;
  height: 28px;
  border-radius: 8px;
  overflow: hidden;
  border: 1px solid var(--adm-border);
  flex-shrink: 0;
}
.adm-logo__mark img { width: 100%; height: 100%; object-fit: cover; display: block; }
.adm-logo__text {
  font-size: 0.94rem;
  font-weight: 750;
  letter-spacing: -0.02em;
  color: var(--adm-text);
  white-space: nowrap;
}
.adm-logo__text em {
  font-style: normal;
  font-weight: 500;
  color: var(--adm-brand);
  margin-left: 2px;
}

.adm-nav {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 16px;
  overflow-y: auto;
  padding: 2px 0;
}
.adm-nav__group {
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.adm-nav__label {
  padding: 0 10px 4px;
  font-size: 0.68rem;
  font-weight: 600;
  letter-spacing: 0.05em;
  color: var(--adm-text3);
  text-transform: uppercase;
  white-space: nowrap;
}
.adm-nav__item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  height: 36px;
  padding: 0 11px;
  border-radius: 8px;
  font-size: 0.84rem;
  font-weight: 500;
  color: var(--adm-text2);
  white-space: nowrap;
  transition: background-color 0.14s, color 0.14s;
}
.adm-shell.is-collapsed .adm-nav__item {
  justify-content: center;
  padding: 0;
}
.adm-nav__item :deep(svg) { color: var(--adm-text3); flex-shrink: 0; transition: color 0.14s; }
.adm-nav__item:hover { background: var(--adm-subtle); color: var(--adm-text); }
.adm-nav__item:hover :deep(svg) { color: var(--adm-text); }
.adm-nav__item.is-active {
  background: var(--adm-brand-soft);
  color: var(--adm-brand);
  font-weight: 650;
}
.adm-nav__item.is-active :deep(svg) { color: var(--adm-brand); }

.adm-side__foot {
  margin-top: 10px;
  padding-top: 12px;
  border-top: 1px solid var(--adm-border);
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.adm-me {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 6px 8px;
  border-radius: 8px;
}
.adm-shell.is-collapsed .adm-me { justify-content: center; padding: 6px 0; }
.adm-me__avatar {
  width: 28px;
  height: 28px;
  border-radius: 8px;
  background: linear-gradient(135deg, #2563eb, #6366f1);
  color: #fff;
  font-size: 0.78rem;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.adm-me__info { min-width: 0; }
.adm-me__name {
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--adm-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.adm-me__role { font-size: 0.7rem; color: var(--adm-text3); }
.adm-back {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  height: 32px;
  border-radius: 8px;
  border: 1px solid var(--adm-border);
  background: transparent;
  color: var(--adm-text2);
  font-size: 0.78rem;
  font-weight: 500;
  white-space: nowrap;
  transition: background-color 0.14s, color 0.14s, border-color 0.14s;
}
.adm-back:hover {
  background: var(--adm-subtle);
  color: var(--adm-text);
  border-color: var(--adm-border-strong);
}

/* ==================== 右侧主区 ==================== */
.adm-main {
  min-width: 0;
  min-height: 0;
  height: 100%;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}
.adm-header {
  flex-shrink: 0;
  z-index: 22;
  height: 54px;
  padding: 0 24px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  background: color-mix(in srgb, var(--adm-card) 88%, transparent);
  backdrop-filter: blur(12px);
  border-bottom: 1px solid var(--adm-border);
}
.adm-header__left,
.adm-header__right {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}
.adm-icon-btn {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  border: 1px solid var(--adm-border);
  background: var(--adm-card);
  color: var(--adm-text2);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: background-color 0.14s, color 0.14s, border-color 0.14s;
}
.adm-icon-btn:hover {
  background: var(--adm-subtle);
  color: var(--adm-text);
  border-color: var(--adm-border-strong);
}
.adm-icon-btn.is-spinning :deep(svg) {
  animation: admSpin 0.52s linear;
}
@keyframes admSpin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}
.adm-icon-btn--mobile { display: none; }

.adm-crumb {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 0.82rem;
  min-width: 0;
}
.adm-crumb__root { color: var(--adm-text3); white-space: nowrap; }
.adm-crumb__sep { color: var(--adm-border-strong); }
.adm-crumb__curr {
  font-weight: 600;
  color: var(--adm-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.adm-ai-pill {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  height: 30px;
  padding: 0 11px;
  border-radius: 999px;
  border: 1px solid var(--adm-border);
  background: var(--adm-card);
  font-size: 0.75rem;
  font-weight: 500;
  color: var(--adm-text2);
  white-space: nowrap;
  transition: border-color 0.15s, background-color 0.15s;
}
.adm-ai-pill:hover { border-color: var(--adm-border-strong); background: var(--adm-subtle); }
.adm-ai-pill__dot { width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; }
.adm-ai-pill.is-online .adm-ai-pill__dot {
  background: #10b981;
  box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.18);
}
.adm-ai-pill.is-paused {
  border-color: rgba(217, 119, 6, 0.35);
  background: rgba(245, 158, 11, 0.08);
  color: #b45309;
}
:root[data-theme='dark'] .adm-ai-pill.is-paused { color: #fbbf24; }
.adm-ai-pill.is-paused .adm-ai-pill__dot { background: #f59e0b; }
.adm-ai-pill__label em {
  font-style: normal;
  font-family: var(--mono);
  font-size: 0.71rem;
  color: var(--adm-text3);
  margin-left: 3px;
}

.adm-site-link {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 11px;
  border-radius: 8px;
  border: 1px solid var(--adm-border);
  background: var(--adm-card);
  color: var(--adm-text2);
  font-size: 0.78rem;
  font-weight: 500;
  white-space: nowrap;
  transition: background-color 0.14s, color 0.14s;
}
.adm-site-link:hover { background: var(--adm-subtle); color: var(--adm-text); }

/* ==================== Soybean 风格多页签栏 ==================== */
.adm-tabsbar {
  flex-shrink: 0;
  z-index: 19;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  height: 42px;
  padding: 0 24px;
  background: color-mix(in srgb, var(--adm-bg) 90%, transparent);
  backdrop-filter: blur(8px);
  border-bottom: 1px solid var(--adm-border);
}
.adm-tabsbar__list {
  display: flex;
  align-items: center;
  gap: 6px;
  overflow-x: auto;
  scrollbar-width: none;
  padding: 4px 0;
}
.adm-tabsbar__list::-webkit-scrollbar { display: none; }
.adm-tab {
  display: inline-flex;
  align-items: center;
  height: 28px;
  border-radius: 7px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--adm-text2);
  font-size: 0.76rem;
  font-weight: 500;
  white-space: nowrap;
  transition: background-color 0.14s, color 0.14s, border-color 0.14s, box-shadow 0.14s;
}
.adm-tab:hover {
  background: var(--adm-card);
  border-color: var(--adm-border);
  color: var(--adm-text);
}
.adm-tab.is-active {
  background: var(--adm-card);
  border-color: var(--adm-border);
  color: var(--adm-brand);
  font-weight: 600;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.05);
}
.adm-tab__link {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 0 10px;
  height: 100%;
  color: inherit;
}
.adm-tab__close {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  margin-right: 4px;
  margin-left: -4px;
  border-radius: 50%;
  border: none;
  background: transparent;
  color: var(--adm-text3);
  font-size: 0.64rem;
  cursor: pointer;
  transition: background-color 0.12s, color 0.12s;
}
.adm-tab__close:hover {
  background: var(--adm-subtle);
  color: var(--adm-text);
}
.adm-tabsbar__clear {
  flex-shrink: 0;
  border: none;
  background: none;
  font-size: 0.74rem;
  color: var(--adm-text3);
  cursor: pointer;
  padding: 4px 6px;
  border-radius: 6px;
}
.adm-tabsbar__clear:hover { background: var(--adm-card); color: var(--adm-text); }

/* ==================== 页面子头与独立滚动画布 ==================== */
.adm-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overflow-x: hidden;
  -webkit-overflow-scrolling: touch;
  display: flex;
  flex-direction: column;
}
.adm-subhead {
  padding: 20px 24px 4px;
  max-width: 1380px;
  width: 100%;
  margin: 0 auto;
}
.adm-subhead__title {
  font-size: 1.32rem;
  font-weight: 700;
  letter-spacing: -0.025em;
  color: var(--adm-text);
  line-height: 1.25;
}
.adm-subhead__desc {
  margin-top: 3px;
  font-size: 0.81rem;
  color: var(--adm-text3);
}

.adm-canvas {
  flex: 1;
  width: 100%;
  max-width: 1380px;
  margin: 0 auto;
  padding: 16px 24px 56px;
}
.adm-canvas--dash {
  padding-top: 20px;
}

.adm-fade-enter-active,
.adm-fade-leave-active {
  transition: opacity 0.15s ease, transform 0.15s ease;
}
.adm-fade-enter-from { opacity: 0; transform: translateY(4px); }
.adm-fade-leave-to { opacity: 0; }

.adm-backdrop { display: none; }

@media (max-width: 960px) {
  .adm-shell,
  .adm-shell.is-collapsed {
    grid-template-columns: 1fr;
  }
  .adm-icon-btn--desktop { display: none; }
  .adm-icon-btn--mobile { display: inline-flex; }
  .adm-side {
    position: fixed;
    left: 0;
    top: 0;
    bottom: 0;
    height: 100vh;
    height: 100dvh;
    width: 248px;
    transform: translateX(-100%);
    transition: transform 0.2s ease;
    box-shadow: 0 16px 40px rgba(0, 0, 0, 0.22);
  }
  .adm-shell.is-mobile-open .adm-side { transform: translateX(0); }
  .adm-backdrop {
    display: block;
    position: fixed;
    inset: 0;
    background: rgba(9, 9, 11, 0.45);
    backdrop-filter: blur(2px);
    z-index: 25;
  }
  .adm-header { padding: 0 14px; }
  .adm-tabsbar { padding: 0 14px; }
  .adm-subhead { padding: 16px 14px 4px; }
  .adm-canvas { padding: 14px 14px calc(44px + env(safe-area-inset-bottom)); }
  .adm-ai-pill__label em { display: none; }
  .adm-shell.is-collapsed .adm-side .adm-nav__item,
  .adm-shell.is-collapsed .adm-side .adm-me {
    justify-content: flex-start;
    padding-left: 10px;
    padding-right: 10px;
  }
}

@media (max-width: 640px) {
  .adm-header { padding: 0 10px; gap: 8px; }
  .adm-header__left,
  .adm-header__right { gap: 6px; }
  .adm-crumb__root,
  .adm-crumb__sep { display: none; }
  .adm-crumb { font-size: 0.85rem; }
  .adm-ai-pill {
    max-width: 112px;
    padding: 0 8px;
    font-size: 0.72rem;
  }
  .adm-ai-pill__label {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .adm-site-link {
    width: 32px;
    padding: 0;
    justify-content: center;
  }
  .adm-site-link span { display: none; }
  .adm-tabsbar { padding: 0 10px; }
  .adm-subhead { padding: 14px 12px 2px; }
  .adm-canvas { padding: 12px 12px calc(44px + env(safe-area-inset-bottom)); }
}
</style>

<style>
/*
 * 统一管理台内部全部子页（概览 / 指标 / 用户 / 会话 / 密钥 / 审计）的
 * Shadcn/Linear × SoybeanAdmin 视觉语言，消除新旧拼接感，且严格隔离在 .adm-shell 内。
 */
.adm-shell .card,
.adm-shell .statcard,
.adm-shell .mcard,
.adm-shell .ccard,
.adm-shell .kpi,
.adm-shell .panel,
.adm-shell .tbl-card {
  background: var(--adm-card);
  border: 1px solid var(--adm-border);
  border-radius: var(--adm-radius);
  box-shadow: var(--adm-shadow);
}

.adm-shell .mcard,
.adm-shell .ccard {
  transition: transform 0.16s ease, border-color 0.16s ease, box-shadow 0.16s ease;
}
.adm-shell .mcard:hover,
.adm-shell .ccard:hover {
  transform: translateY(-2px);
  border-color: var(--adm-border-strong);
}

/* 统一工具栏与筛选表单控件 */
.adm-shell .toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  padding: 12px 14px;
  margin-bottom: 14px;
  border-radius: var(--adm-radius);
  background: var(--adm-card);
  border: 1px solid var(--adm-border);
  box-shadow: var(--adm-shadow);
}
.adm-shell .toolbar .input,
.adm-shell .toolbar .select,
.adm-shell .conv__sort {
  height: 36px;
  border-radius: 8px;
  border: 1px solid var(--adm-border);
  background: var(--adm-card);
  color: var(--adm-text);
  font-size: 0.82rem;
}
.adm-shell .toolbar .input:focus,
.adm-shell .toolbar .select:focus {
  border-color: var(--adm-brand);
  box-shadow: 0 0 0 3px var(--adm-brand-soft);
  outline: none;
}

/* 统一表格质感 */
.adm-shell .table-wrap {
  border-radius: calc(var(--adm-radius) - 2px);
}
.adm-shell table th {
  font-size: 0.74rem;
  font-weight: 600;
  color: var(--adm-text3);
  letter-spacing: 0.02em;
  background: var(--adm-subtle);
  border-bottom: 1px solid var(--adm-border);
  padding-top: 11px;
  padding-bottom: 11px;
}
.adm-shell table td {
  border-bottom: 1px solid var(--adm-border);
  font-size: 0.82rem;
}
.adm-shell table tbody tr {
  transition: background-color 0.12s;
}
.adm-shell table tbody tr:hover {
  background: color-mix(in srgb, var(--adm-subtle) 65%, transparent);
}

/* 统一分页栏 */
.adm-shell .pager {
  border-top: 1px solid var(--adm-border);
  padding: 12px 16px;
}

/* 统一卡片快捷跳转链接 */
.adm-shell .dash__keys-link {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 10px;
  border-radius: 7px;
  border: 1px solid var(--adm-border);
  background: var(--adm-card);
  color: var(--adm-text2);
  font-size: 0.76rem;
  font-weight: 600;
  transition: background-color 0.14s, color 0.14s, border-color 0.14s;
}
.adm-shell .dash__keys-link:hover {
  background: var(--adm-subtle);
  color: var(--adm-text);
  border-color: var(--adm-border-strong);
}

/* 柔光图标徽章（跨 Dashboard / Metrics / Conversations 复用） */
.adm-shell .glow-badge {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.adm-shell .glow-badge--blue {
  background: linear-gradient(135deg, rgba(37, 99, 235, 0.16), rgba(99, 102, 241, 0.1));
  color: #2563eb;
}
.adm-shell .glow-badge--emerald {
  background: linear-gradient(135deg, rgba(16, 185, 129, 0.16), rgba(20, 184, 166, 0.1));
  color: #059669;
}
.adm-shell .glow-badge--violet {
  background: linear-gradient(135deg, rgba(124, 58, 237, 0.16), rgba(168, 85, 247, 0.1));
  color: #7c3aed;
}
.adm-shell .glow-badge--amber {
  background: linear-gradient(135deg, rgba(245, 158, 11, 0.18), rgba(234, 88, 12, 0.1));
  color: #d97706;
}
.adm-shell .glow-badge--rose {
  background: linear-gradient(135deg, rgba(225, 29, 72, 0.14), rgba(244, 63, 94, 0.08));
  color: #e11d48;
}
:root[data-theme='dark'] .adm-shell .glow-badge--blue { color: #60a5fa; }
:root[data-theme='dark'] .adm-shell .glow-badge--emerald { color: #34d399; }
:root[data-theme='dark'] .adm-shell .glow-badge--violet { color: #c084fc; }
:root[data-theme='dark'] .adm-shell .glow-badge--amber { color: #fbbf24; }
:root[data-theme='dark'] .adm-shell .glow-badge--rose { color: #fb7185; }
</style>
