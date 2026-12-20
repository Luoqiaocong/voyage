<script setup lang="ts">
/**
 * 管理台外壳：固定侧边栏 + 顶部信息栏 + 宽画布主区。
 *
 * 权限说明：这里只负责「界面不展示」，真正的拦截在后端
 * （/admin 路由统一挂了 get_current_admin，非管理员返回 10105）。
 */
import { computed } from 'vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'
import TravelIcon from '@/components/TravelIcon.vue'
import ThemeToggle from '@/components/ThemeToggle.vue'
import { useUserStore } from '@/stores/user'
import { roleLabel } from '@/utils/role'

const route = useRoute()
const user = useUserStore()

const nav = [
  { to: '/admin', label: '概览', desc: '核心指标、增长趋势与系统健康状态', icon: 'grid', exact: true },
  { to: '/admin/metrics', label: '运行指标', desc: '工具调用延迟、缓存命中与结构提取质量', icon: 'activity' },
  { to: '/admin/users', label: '用户管理', desc: '成员检索、角色权限与账号启停控制', icon: 'users' },
  { to: '/admin/conversations', label: '会话洞察', desc: '聚合活跃排行与 Token 消耗分布（不含内容）', icon: 'chat' },
  { to: '/admin/audit', label: '审计日志', desc: '管理端敏感写操作的全链路事务留痕', icon: 'file' }
]

const currentNav = computed(
  () => nav.find((n) => (n.exact ? route.path === n.to : route.path.startsWith(n.to))) ?? nav[0]
)

const displayName = computed(
  () => user.userInfo?.username || user.userInfo?.email || '管理员'
)
const initial = computed(() => displayName.value.slice(0, 1).toUpperCase())
const currentRole = computed(() => roleLabel(user.userInfo?.role))
</script>

<template>
  <div class="admin">
    <aside class="admin__side" aria-label="管理台导航">
      <div class="admin__brand">
        <RouterLink to="/admin" class="admin__logo">
          <span class="admin__logo-mark" aria-hidden="true">
            <img src="/voyage-icon-3.png?v=2" alt="" />
          </span>
          <span class="admin__logo-text">Voyage <em>AI</em></span>
        </RouterLink>
        <span class="admin__badge">控制台</span>
      </div>

      <nav class="admin__nav">
        <RouterLink
          v-for="n in nav"
          :key="n.to"
          :to="n.to"
          class="admin__link"
          :class="{ 'is-active': route.path === n.to || (!n.exact && route.path.startsWith(n.to)) }"
        >
          <TravelIcon :name="n.icon" :size="16" />
          <span>{{ n.label }}</span>
        </RouterLink>
      </nav>

      <div class="admin__foot">
        <div class="admin__me">
          <span class="admin__avatar" aria-hidden="true">{{ initial }}</span>
          <div class="admin__me-info">
            <p class="admin__who" :title="displayName">{{ displayName }}</p>
            <p class="admin__role">{{ currentRole }}</p>
          </div>
        </div>

        <RouterLink to="/" class="admin__back">
          <TravelIcon name="arrow-left" :size="15" />
          访问前端
        </RouterLink>
      </div>
    </aside>

    <div class="admin__workspace">
      <header class="admin__topbar">
        <div class="admin__topbar-title">
          <h1 class="admin__h1">{{ currentNav.label }}</h1>
          <p class="admin__desc">{{ currentNav.desc }}</p>
        </div>
        <div class="admin__topbar-ops">
          <ThemeToggle />
          <RouterLink to="/" class="admin__top-back">
            <TravelIcon name="compass" :size="15" />
            <span>返回站点</span>
          </RouterLink>
        </div>
      </header>

      <main id="main" tabindex="-1" class="admin__content">
        <RouterView />
      </main>
    </div>
  </div>
</template>

<style scoped>
.admin {
  min-height: 100vh;
  display: grid;
  grid-template-columns: 240px minmax(0, 1fr);
  background: var(--bg);
}

/* ==================== 左侧固定侧边栏 ==================== */
.admin__side {
  position: sticky;
  top: 0;
  height: 100vh;
  display: flex;
  flex-direction: column;
  padding: 20px 14px 18px;
  background: var(--panel);
  border-right: 1px solid var(--hairline);
}

.admin__brand {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 2px 8px 18px;
  margin-bottom: 10px;
  border-bottom: 1px solid var(--hairline);
}
.admin__logo {
  display: inline-flex;
  align-items: center;
  gap: 9px;
}
.admin__logo-mark {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  overflow: hidden;
  box-shadow: var(--shadow-sm);
  flex-shrink: 0;
}
.admin__logo-mark img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.admin__logo-text {
  font-family: var(--font-display);
  font-size: 0.98rem;
  font-weight: 750;
  color: var(--text);
}
.admin__logo-text em {
  font-style: normal;
  color: var(--prim);
}
.admin__badge {
  font-size: 0.68rem;
  font-weight: 700;
  letter-spacing: 0.04em;
  padding: 3px 8px;
  border-radius: 999px;
  background: var(--primary-soft);
  color: var(--prim);
}

.admin__nav {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 3px;
  overflow-y: auto;
}
.admin__link {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 10px;
  font-size: 0.88rem;
  font-weight: 500;
  color: var(--text2);
  transition: background-color 0.16s, color 0.16s;
}
.admin__link :deep(svg) {
  color: var(--text3);
  transition: color 0.16s;
}
.admin__link:hover {
  background: var(--panel2);
  color: var(--text);
}
.admin__link:hover :deep(svg) {
  color: var(--text2);
}
.admin__link.is-active {
  background: var(--primary-soft);
  color: var(--prim);
  font-weight: 650;
}
.admin__link.is-active :deep(svg) {
  color: var(--prim);
}

.admin__foot {
  margin-top: 14px;
  padding-top: 14px;
  border-top: 1px solid var(--hairline);
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.admin__me {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border-radius: 11px;
  background: var(--panel2);
  border: 1px solid var(--hairline);
}
.admin__avatar {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: var(--primary-soft);
  color: var(--prim);
  font-size: 0.85rem;
  font-weight: 750;
  display: grid;
  place-items: center;
  flex-shrink: 0;
}
.admin__me-info {
  min-width: 0;
  flex: 1;
}
.admin__who {
  font-size: 0.82rem;
  font-weight: 650;
  color: var(--text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.admin__role {
  font-size: 0.7rem;
  color: var(--text3);
  margin-top: 1px;
}

.admin__back {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  height: 38px;
  padding: 0 14px;
  border: 1px solid var(--border);
  border-radius: 999px;
  background: var(--panel);
  font-size: 0.83rem;
  font-weight: 600;
  color: var(--text2);
  transition: background-color 0.16s, border-color 0.16s, color 0.16s;
}
.admin__back:hover {
  background: var(--panel2);
  border-color: var(--prim);
  color: var(--prim);
}

/* ==================== 右侧主工作区 ==================== */
.admin__workspace {
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.admin__topbar {
  position: sticky;
  top: 0;
  z-index: 30;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 14px 32px;
  background: var(--nav-bg);
  backdrop-filter: blur(14px);
  -webkit-backdrop-filter: blur(14px);
  border-bottom: 1px solid var(--hairline);
}
.admin__topbar-title {
  min-width: 0;
}
.admin__h1 {
  font-family: var(--font-display);
  font-size: 1.25rem;
  font-weight: 750;
  line-height: 1.25;
  color: var(--text);
}
.admin__desc {
  margin-top: 2px;
  font-size: 0.78rem;
  color: var(--text3);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.admin__topbar-ops {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}
.admin__top-back {
  display: none;
  align-items: center;
  gap: 6px;
  padding: 7px 13px;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: var(--panel);
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--text2);
}
.admin__top-back:hover {
  border-color: var(--prim);
  color: var(--prim);
}

.admin__content {
  width: 100%;
  max-width: 1360px;
  margin-inline: auto;
  padding: 26px 32px 64px;
}

@media (max-width: 900px) {
  .admin {
    grid-template-columns: 1fr;
  }
  .admin__side {
    position: static;
    height: auto;
    padding: 14px 16px 12px;
    border-right: none;
    border-bottom: 1px solid var(--hairline);
  }
  .admin__brand {
    padding: 0 2px 12px;
    margin-bottom: 10px;
  }
  .admin__nav {
    flex-direction: row;
    overflow-x: auto;
    gap: 6px;
    scrollbar-width: none;
  }
  .admin__nav::-webkit-scrollbar { display: none; }
  .admin__link {
    flex: none;
    padding: 8px 12px;
    border-radius: 999px;
    font-size: 0.82rem;
  }
  .admin__foot {
    display: none;
  }
  .admin__topbar {
    padding: 12px 18px;
  }
  .admin__top-back {
    display: inline-flex;
  }
  .admin__content {
    padding: 20px 18px 48px;
  }
}
</style>
