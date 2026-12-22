<script setup lang="ts">
/**
 * 管理台外壳（Shadcn Admin × Vercel × Linear 极简现代风）：
 * - 可折叠分组侧边栏 + 移动端抽屉
 * - 56px 吸顶命令栏：面包屑 + 实时 AI 通道状态胶囊 + 主题切换
 * - 浅/深色双态精致细边框与统一表面层级（.adm-shell 作用域下透传至各子页）
 */
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'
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
}

const route = useRoute()
const user = useUserStore()

const navGroups: { title: string; items: NavItem[] }[] = [
  {
    title: '概览与监控',
    items: [
      { to: '/admin', label: '控制台总览', desc: '核心指标、增长趋势与系统健康状态', icon: 'grid', group: '概览与监控', exact: true },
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

const currentNav = computed(
  () => flatNav.find((n) => (n.exact ? route.path === n.to : route.path.startsWith(n.to))) ?? flatNav[0]
)

const COLLAPSE_KEY = 'voyage:admin-side-collapsed'
const collapsed = ref(false)
const mobileOpen = ref(false)
const aiStatus = ref<AiPublicStatus | null>(null)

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
  void refreshAiStatus()
})

onUnmounted(() => {
  window.removeEventListener('voyage:ai-status-updated', onAiStatusEvent)
  window.removeEventListener('keydown', onKeydown)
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
          <span v-if="!collapsed" class="adm-logo__text">Voyage <em>Console</em></span>
        </RouterLink>
      </div>

      <nav class="adm-nav">
        <div v-for="group in navGroups" :key="group.title" class="adm-nav__group">
          <p v-if="!collapsed" class="adm-nav__label">{{ group.title }}</p>
          <RouterLink
            v-for="n in group.items"
            :key="n.to"
            :to="n.to"
            class="adm-nav__item"
            :class="{ 'is-active': isActive(n) }"
            :title="collapsed ? n.label : undefined"
            @click="mobileOpen = false"
          >
            <TravelIcon :name="n.icon" :size="16" />
            <span v-if="!collapsed" class="adm-nav__text">{{ n.label }}</span>
          </RouterLink>
        </div>
      </nav>

      <div class="adm-side__foot">
        <div class="adm-me" :title="displayName">
          <span class="adm-me__avatar" aria-hidden="true">{{ initial }}</span>
          <div v-if="!collapsed" class="adm-me__info">
            <p class="adm-me__name">{{ displayName }}</p>
            <p class="adm-me__role">{{ currentRole }}</p>
          </div>
        </div>
        <RouterLink to="/" class="adm-back" :title="collapsed ? '返回主站' : undefined">
          <TravelIcon name="arrow-left" :size="15" />
          <span v-if="!collapsed">返回主站</span>
        </RouterLink>
      </div>
    </aside>

    <!-- 右侧主工作区 -->
    <div class="adm-main">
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

          <ThemeToggle />

          <RouterLink to="/chat" class="adm-site-link">
            <TravelIcon name="compass" :size="14" />
            <span>去对话页</span>
          </RouterLink>
        </div>
      </header>

      <div class="adm-subhead">
        <h1 class="adm-subhead__title">{{ currentNav.label }}</h1>
        <p class="adm-subhead__desc">{{ currentNav.desc }}</p>
      </div>

      <main id="main" tabindex="-1" class="adm-canvas">
        <RouterView />
      </main>
    </div>
  </div>
</template>

<style scoped>
.adm-shell {
  --adm-bg: #fafafa;
  --adm-card: #ffffff;
  --adm-subtle: #f4f4f5;
  --adm-border: #e4e4e7;
  --adm-border-strong: #d4d4d8;
  --adm-text: #09090b;
  --adm-text2: #52525b;
  --adm-text3: #71717a;
  --adm-accent: #18181b;
  --adm-accent-fg: #ffffff;
  --adm-brand: #2563eb;
  --adm-brand-soft: rgba(37, 99, 235, 0.08);
  --adm-radius: 10px;
  --adm-shadow: 0 1px 2px rgba(9, 9, 11, 0.04);

  min-height: 100vh;
  display: grid;
  grid-template-columns: 244px minmax(0, 1fr);
  background: var(--adm-bg);
  color: var(--adm-text);
  transition: grid-template-columns 0.2s cubic-bezier(0.2, 0.7, 0.2, 1);
}
.adm-shell.is-collapsed {
  grid-template-columns: 66px minmax(0, 1fr);
}
:root[data-theme='dark'] .adm-shell {
  --adm-bg: #09090b;
  --adm-card: #111114;
  --adm-subtle: #18181b;
  --adm-border: #27272a;
  --adm-border-strong: #3f3f46;
  --adm-text: #fafafa;
  --adm-text2: #a1a1aa;
  --adm-text3: #71717a;
  --adm-accent: #fafafa;
  --adm-accent-fg: #09090b;
  --adm-brand: #60a5fa;
  --adm-brand-soft: rgba(96, 165, 250, 0.14);
  --adm-shadow: 0 1px 2px rgba(0, 0, 0, 0.35);
}

/* ==================== 左侧栏 ==================== */
.adm-side {
  position: sticky;
  top: 0;
  height: 100vh;
  display: flex;
  flex-direction: column;
  padding: 14px 10px;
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
  border-radius: 7px;
  overflow: hidden;
  border: 1px solid var(--adm-border);
  flex-shrink: 0;
}
.adm-logo__mark img { width: 100%; height: 100%; object-fit: cover; display: block; }
.adm-logo__text {
  font-size: 0.92rem;
  font-weight: 700;
  letter-spacing: -0.015em;
  color: var(--adm-text);
  white-space: nowrap;
}
.adm-logo__text em {
  font-style: normal;
  font-weight: 500;
  color: var(--adm-text3);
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
  gap: 2px;
}
.adm-nav__label {
  padding: 0 10px 5px;
  font-size: 0.69rem;
  font-weight: 600;
  letter-spacing: 0.05em;
  color: var(--adm-text3);
  text-transform: uppercase;
  white-space: nowrap;
}
.adm-nav__item {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 34px;
  padding: 0 10px;
  border-radius: 7px;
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
.adm-nav__item :deep(svg) { color: var(--adm-text3); flex-shrink: 0; }
.adm-nav__item:hover { background: var(--adm-subtle); color: var(--adm-text); }
.adm-nav__item:hover :deep(svg) { color: var(--adm-text); }
.adm-nav__item.is-active {
  background: var(--adm-subtle);
  color: var(--adm-text);
  font-weight: 600;
  box-shadow: inset 0 0 0 1px var(--adm-border);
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
  border-radius: 7px;
  background: var(--adm-accent);
  color: var(--adm-accent-fg);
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
  border-radius: 7px;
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
  display: flex;
  flex-direction: column;
}
.adm-header {
  position: sticky;
  top: 0;
  z-index: 20;
  height: 56px;
  padding: 0 28px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  background: color-mix(in srgb, var(--adm-card) 86%, transparent);
  backdrop-filter: blur(12px);
  border-bottom: 1px solid var(--adm-border);
}
.adm-header__left,
.adm-header__right {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}
.adm-icon-btn {
  width: 32px;
  height: 32px;
  border-radius: 7px;
  border: 1px solid var(--adm-border);
  background: var(--adm-card);
  color: var(--adm-text2);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: background-color 0.14s, color 0.14s;
}
.adm-icon-btn:hover { background: var(--adm-subtle); color: var(--adm-text); }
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
  font-size: 0.76rem;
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
  font-size: 0.72rem;
  color: var(--adm-text3);
  margin-left: 3px;
}

.adm-site-link {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 12px;
  border-radius: 7px;
  border: 1px solid var(--adm-border);
  background: var(--adm-card);
  color: var(--adm-text2);
  font-size: 0.78rem;
  font-weight: 500;
  white-space: nowrap;
  transition: background-color 0.14s, color 0.14s;
}
.adm-site-link:hover { background: var(--adm-subtle); color: var(--adm-text); }

.adm-subhead {
  padding: 22px 28px 6px;
  max-width: 1360px;
  width: 100%;
  margin: 0 auto;
}
.adm-subhead__title {
  font-size: 1.38rem;
  font-weight: 700;
  letter-spacing: -0.025em;
  color: var(--adm-text);
  line-height: 1.25;
}
.adm-subhead__desc {
  margin-top: 3px;
  font-size: 0.82rem;
  color: var(--adm-text3);
}

.adm-canvas {
  flex: 1;
  width: 100%;
  max-width: 1360px;
  margin: 0 auto;
  padding: 16px 28px 56px;
}

.adm-backdrop {
  display: none;
}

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
  .adm-header { padding: 0 16px; }
  .adm-subhead { padding: 18px 16px 4px; }
  .adm-canvas { padding: 14px 16px 44px; }
  .adm-ai-pill__label em { display: none; }
}
</style>

<style>
/*
 * 统一管理台内部卡片、表格、按钮与徽章的 Shadcn / Linear 精修样式。
 * 仅作用于 .adm-shell 内部，不影响主站 C 端页面。
 */
.adm-shell .card,
.adm-shell .statcard,
.adm-shell .kpi,
.adm-shell .panel,
.adm-shell .tbl-card,
.adm-shell .stat-card {
  border-color: var(--adm-border);
  border-radius: var(--adm-radius);
  background: var(--adm-card);
  box-shadow: var(--adm-shadow);
}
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
  transition: background-color 0.14s, color 0.14s;
}
.adm-shell .dash__keys-link:hover {
  background: var(--adm-subtle);
  color: var(--adm-text);
}
.adm-shell table th {
  font-size: 0.74rem;
  font-weight: 600;
  color: var(--adm-text3);
  letter-spacing: 0.02em;
  background: var(--adm-subtle);
  border-bottom: 1px solid var(--adm-border);
}
.adm-shell table td {
  border-bottom: 1px solid var(--adm-border);
}
.adm-shell table tbody tr:hover {
  background: color-mix(in srgb, var(--adm-subtle) 65%, transparent);
}
</style>
