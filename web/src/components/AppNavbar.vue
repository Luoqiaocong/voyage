<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { formatAccountEmail } from '@/api/user'
import { useUserStore } from '@/stores/user'
import { canAccessAdmin, roleLabel } from '@/utils/role'
import { useLogout } from '@/composables/useLogout'
import ThemeToggle from '@/components/ThemeToggle.vue'
import TravelIcon from '@/components/TravelIcon.vue'

const user = useUserStore()
const route = useRoute()
const open = ref(false)
const scrolled = ref(false)
const scrollY = ref(0)

/** 首页与对话页本身已有明确主 CTA，顶栏不再放重复的「进入规划」主按钮，避免同屏双主按钮打架 */
const showTopPlanCta = computed(() => route.path === '/itineraries')

const isHome = computed(() => route.path === '/')
const isItineraryDetail = computed(() => route.path.startsWith('/itineraries/'))
const isProfile = computed(() => route.path === '/profile')
const isAuthPage = computed(() => route.path === '/login' || route.path === '/forgot')

/**
 * 顶部有深色实景大图/横幅的页面（首页 Hero、行程详情 Hero、个人资料洱海横幅）：
 * 未滚出实景区域前启用「深景通透模式」（极薄液态玻璃 + 亮白字），让风景真正在玻璃后透出来。
 */
const overScenicHero = computed(() => {
  if (isHome.value) return true
  if (open.value) return false
  if (isItineraryDetail.value) return scrollY.value < 150
  if (isProfile.value) return scrollY.value < 120
  return false
})

/**
 * 灵动岛自动收起模式：仅在对话页 (/chat) 与行程页 (/itineraries*) 启用，
 * 进入短暂展示后自动缩为顶部居中的灵动岛胶囊，悬停或点击丝滑展开，不抢内容视野。
 */
const isIslandRoute = computed(
  () => route.path === '/chat' || route.path === '/itineraries' || isItineraryDetail.value
)
const islandCollapsed = ref(false)
const navShellRef = ref<HTMLElement | null>(null)
const navHovered = ref(false)
const navFocused = ref(false)
let islandTimer: number | null = null

const islandLabel = computed(() => {
  if (route.path === '/chat') return '规划'
  if (isItineraryDetail.value) return '行程详情'
  if (route.path === '/itineraries') return '行程'
  return 'Voyage'
})

function clearIslandTimer() {
  if (islandTimer !== null) {
    window.clearTimeout(islandTimer)
    islandTimer = null
  }
}

function scheduleIslandCollapse(delayMs = 2200) {
  clearIslandTimer()
  if (!isIslandRoute.value) {
    islandCollapsed.value = false
    return
  }
  islandTimer = window.setTimeout(() => {
    islandTimer = null
    if (isIslandRoute.value && !navHovered.value && !navFocused.value && !menuOpen.value && !open.value) {
      islandCollapsed.value = true
    }
  }, delayMs)
}

function expandIsland() {
  clearIslandTimer()
  islandCollapsed.value = false
}

function onShellEnter() {
  navHovered.value = true
  if (isIslandRoute.value) expandIsland()
}

function onShellLeave() {
  navHovered.value = false
  if (isIslandRoute.value && !menuOpen.value && !open.value && !navFocused.value) {
    scheduleIslandCollapse(1000)
  }
}

function onShellFocusIn() {
  navFocused.value = true
  if (isIslandRoute.value) expandIsland()
}

function onShellFocusOut(e: FocusEvent) {
  const next = e.relatedTarget as Node | null
  if (navShellRef.value && next && navShellRef.value.contains(next)) return
  navFocused.value = false
  if (isIslandRoute.value && !navHovered.value && !menuOpen.value && !open.value) {
    scheduleIslandCollapse(900)
  }
}

/**
 * 导航项配置。
 *
 * ## 为什么未登录时不显示「首页」
 *
 * Logo 本身就是「回首页」的通用入口（这也是用户点它的第一直觉）。
 * 未登录时整条主导航只有「首页」一项，而它指向的正是当前所在的页面 ——
 * 一个占据主导航位置、却只指向当下的链接，读起来像是导航没做完。
 * 未登录时干脆不显示主导航，让首屏的焦点落在右侧的行动按钮上。
 *
 * 已登录时才出现主导航，此时「首页」是**从别的页面回到首页**的入口，
 * 与「规划」「行程」并列有意义。
 */
const links = [
  { label: '首页', to: '/', auth: false, icon: 'compass' },
  /*
   * 「规划」而不是「助手」：这一页用户做的事是**规划行程**（描述需求、
   * 排日程、查车次），「助手」描述的是工具的身份而不是用户的目的。
   * 图标同步从 chat（对话气泡）换成 route（路线）—— 气泡强调「聊天」，
   * 容易让人以为只是个聊天框；路线强调「排出行程」这个结果。
   * 与「行程」也不撞：规划 = 生成，行程 = 已生成的收藏。
   */
  { label: '规划', to: '/chat', auth: true, icon: 'route' },
  { label: '行程', to: '/itineraries', auth: true, icon: 'map' }
]

/**
 * 桌面端要显示的主导航项。
 *
 * 未登录：一项都不显示（见上）；已登录：全部显示。
 * 移动端抽屉另有自己的判断（未登录时改为展示行动按钮），
 * 两处需求不同，故不用同一个 computed。
 */
const desktopLinks = computed(() => (user.isLoggedIn ? links : []))

/**
 * 管理台入口：**两种管理员**都展示。
 *
 * 原先写的是 role === 'admin'，引入 super_admin 后超管反而看不到入口 ——
 * 后端放行而界面不给入口，表现为「我明明是管理员却没有管理台」。
 * 判断收敛到 utils/role.ts，避免再次漏改。
 *
 * 这只是「界面不展示」，真正的拦截在后端（/admin 统一挂了 get_current_admin）。
 */
const showAdmin = computed(() => canAccessAdmin(user.userInfo?.role))

/* ---------------- 账号菜单 ---------------- */
const menuOpen = ref(false)
const menuWrap = ref<HTMLElement | null>(null)
const mobileDrawerRef = ref<HTMLElement | null>(null)

/** 头像完整地址：后端只存文件名，需拼上 CDN 前缀 */
const AVATAR_BASE = 'https://yunimg.heiseven.top/voyage-avatar/'
const avatarUrl = computed(() => {
  const a = user.userInfo?.avatar
  return a ? `${AVATAR_BASE}${a}` : ''
})

/*
 * 头像加载失败兜底：头像在自建图床域名下，DNS/证书出问题时整站头像会破图
 * （2026-12 实测发生过）。失败就切回昵称首字占位，地址变化时重置再试。
 */
const avatarBroken = ref(false)
watch(avatarUrl, () => {
  avatarBroken.value = false
})
const showAvatarImg = computed(() => Boolean(avatarUrl.value) && !avatarBroken.value)

/** 无头像时用昵称/邮箱首字母兜底，避免菜单入口是个空白圆 */
const initial = computed(() => {
  const fallbackEmail = user.userInfo?.has_real_email !== false ? user.userInfo?.email : ''
  const name = user.userInfo?.username || fallbackEmail || '?'
  return name.slice(0, 1).toUpperCase()
})
const accountSubtitle = computed(() => formatAccountEmail(user.userInfo))

/**
 * 角色标识：只在管理员时显示。
 *
 * 普通用户不显示 —— 给每个人都挂一个「普通用户」标签等于没有信息量，
 * 反而占位置。管理员才需要一眼确认自己的身份（避免误以为权限丢失）。
 */
const roleBadge = computed(() =>
  canAccessAdmin(user.userInfo?.role) ? roleLabel(user.userInfo?.role) : ''
)

function closeMenu() {
  menuOpen.value = false
}

/** 点击导航/菜单外部：关闭账号菜单与移动抽屉；在灵动岛页面若已展开也顺手收回灵动岛 */
function onDocClick(e: MouseEvent) {
  const target = e.target as Node
  const inMobileDrawer = Boolean(mobileDrawerRef.value && mobileDrawerRef.value.contains(target))
  const inShell = Boolean(navShellRef.value && navShellRef.value.contains(target))

  if (menuOpen.value) {
    const el = menuWrap.value
    if (!inMobileDrawer && el && !el.contains(target)) menuOpen.value = false
  }
  if (open.value && !inShell && !inMobileDrawer) {
    open.value = false
  }
  if (isIslandRoute.value && !islandCollapsed.value && !open.value) {
    if (!inShell && !inMobileDrawer) {
      navHovered.value = false
      clearIslandTimer()
      islandCollapsed.value = true
    }
  }
}

/** Esc 收起：键盘用户需要退路，不能只靠点空白 */
function onDocKey(e: KeyboardEvent) {
  if (e.key === 'Escape') {
    if (menuOpen.value) menuOpen.value = false
    else if (open.value) open.value = false
    else if (isIslandRoute.value && !islandCollapsed.value) {
      clearIslandTimer()
      islandCollapsed.value = true
    }
  }
}

const { doLogout } = useLogout()

function close() {
  open.value = false
}

function onScroll() {
  scrollY.value = window.scrollY
  scrolled.value = window.scrollY > 24
  if (
    isIslandRoute.value &&
    !islandCollapsed.value &&
    window.scrollY > 36 &&
    !navHovered.value &&
    !menuOpen.value &&
    !open.value
  ) {
    clearIslandTimer()
    islandCollapsed.value = true
  }
}

watch(
  () => route.path,
  () => {
    open.value = false
    menuOpen.value = false
    scrollY.value = window.scrollY
    scrolled.value = window.scrollY > 24
    if (isIslandRoute.value) {
      islandCollapsed.value = false
      scheduleIslandCollapse(2400)
    } else {
      clearIslandTimer()
      islandCollapsed.value = false
    }
  },
  { immediate: true }
)

watch([menuOpen, open], ([m, o]) => {
  if (m || o) {
    clearIslandTimer()
    islandCollapsed.value = false
  } else if (isIslandRoute.value && !navHovered.value && !navFocused.value) {
    scheduleIslandCollapse(900)
  }
})

onMounted(() => {
  window.addEventListener('scroll', onScroll, { passive: true })
  onScroll()

  // 账号菜单与灵动岛的「点击外部收起 / Esc 收起」
  document.addEventListener('pointerdown', onDocClick)
  document.addEventListener('keydown', onDocKey)

  // userInfo 只存在内存中，整页刷新后会丢失；而「管理台」入口的显隐依赖它。
  // 这里主动补一次（store 内部有缓存，已加载过就不会重复请求）。
  if (user.isLoggedIn && !user.userInfo) {
    user.fetchUserInfo()
  }
})

onUnmounted(() => {
  clearIslandTimer()
  window.removeEventListener('scroll', onScroll)
  document.removeEventListener('pointerdown', onDocClick)
  document.removeEventListener('keydown', onDocKey)
})
</script>

<template>
  <header
    class="nav"
    :class="{
      'nav--scrolled': scrolled,
      'nav--open': open,
      'nav--home': isHome,
      'nav--scenic': overScenicHero,
      'nav--island': isIslandRoute && islandCollapsed
    }"
  >
    <div
      ref="navShellRef"
      class="nav__inner"
      @mouseenter="onShellEnter"
      @mouseleave="onShellLeave"
      @focusin="onShellFocusIn"
      @focusout="onShellFocusOut"
    >
      <!-- 灵动岛收起态：丝滑收缩为顶部居中胶囊，悬停或点击展开完整导航 -->
      <button
        v-if="isIslandRoute && islandCollapsed"
        type="button"
        class="nav__island-pill"
        aria-label="展开导航栏"
        :aria-expanded="false"
        @click="expandIsland"
      >
        <span class="nav__island-mark" aria-hidden="true">
          <img src="/voyage-icon-3.png?v=2" alt="" />
        </span>
        <span class="nav__island-label">{{ islandLabel }}</span>
        <span class="nav__island-dot" aria-hidden="true"></span>
      </button>

      <template v-else>
        <RouterLink to="/" class="brand" @click="close">
          <span class="brand__mark" aria-hidden="true">
            <!-- 站点图标 voyage-icon-3.png（64x64，6 KB）。
                 导航栏的标记只显示 34px，用 64px 源图即可覆盖 2 倍屏，
                 体积也比 128px 版本小得多；128px 那两个版本留给
                 登录页（voyage-icon-1）与对话页头像（voyage-icon-2）。 -->
            <img src="/voyage-icon-3.png?v=2" alt="" />
          </span>
          <span class="brand__text">Voyage <em>AI</em></span>
        </RouterLink>

        <nav v-if="desktopLinks.length" class="nav__links" aria-label="主导航">
          <RouterLink
            v-for="l in desktopLinks"
            :key="l.to"
            :to="l.to"
            @click="close"
          >
            {{ l.label }}
          </RouterLink>
        </nav>

        <div class="nav__actions">
          <ThemeToggle />
          <template v-if="user.isLoggedIn">
            <RouterLink
              v-if="showTopPlanCta"
              to="/chat"
              class="btn btn-cta btn--sm"
              @click="close"
            >
              <TravelIcon name="plus" :size="14" />
              新建行程
            </RouterLink>

            <!--
              账号菜单（桌面端）。
              信息区（头像/昵称/邮箱）与操作区分层：信息区带浅底与头像，
              一眼看清「当前是谁」；操作项独立成组，退出登录再单独一组。
            -->
            <div ref="menuWrap" class="usermenu">
              <button
                type="button"
                class="usermenu__btn"
                :class="{ 'is-open': menuOpen }"
                :aria-expanded="menuOpen"
                aria-haspopup="menu"
                aria-label="账号菜单"
                @click="menuOpen = !menuOpen"
              >
                <img
                  v-if="showAvatarImg"
                  class="usermenu__avatar"
                  @error="avatarBroken = true"
                  :src="avatarUrl"
                  alt=""
                />
                <span v-else class="usermenu__avatar usermenu__avatar--initial">
                  {{ initial }}
                </span>
              </button>

              <Transition name="um">
                <div v-if="menuOpen" class="usermenu__panel" role="menu">
                  <!-- 信息区：浅底 + 大一圈的头像，与操作项形成明确层次 -->
                  <div class="usermenu__head">
                    <img v-if="showAvatarImg" class="usermenu__head-avatar" :src="avatarUrl" alt="" @error="avatarBroken = true" />
                    <span v-else class="usermenu__head-avatar usermenu__avatar--initial">
                      {{ initial }}
                    </span>
                    <div class="usermenu__head-text">
                      <p class="usermenu__name">
                        {{ user.userInfo?.username || '未设置昵称' }}
                      </p>
                      <p class="usermenu__email" :title="accountSubtitle">
                        {{ accountSubtitle }}
                      </p>
                    </div>
                    <span v-if="roleBadge" class="usermenu__role">{{ roleBadge }}</span>
                  </div>

                  <div class="usermenu__group">
                    <RouterLink
                      to="/profile"
                      class="usermenu__item"
                      role="menuitem"
                      @click="closeMenu"
                    >
                      <span class="usermenu__ico"><TravelIcon name="user" :size="16" /></span>
                      <span class="usermenu__label">个人资料</span>
                      <TravelIcon name="arrow-right" :size="14" class="usermenu__go" />
                    </RouterLink>

                    <RouterLink
                      v-if="showAdmin"
                      to="/admin"
                      class="usermenu__item"
                      role="menuitem"
                      @click="closeMenu"
                    >
                      <span class="usermenu__ico"><TravelIcon name="gear" :size="16" /></span>
                      <span class="usermenu__label">管理台</span>
                      <TravelIcon name="arrow-right" :size="14" class="usermenu__go" />
                    </RouterLink>
                  </div>

                  <!-- 退出登录单独一组，用分割线隔开；悬停才转警示色 -->
                  <div class="usermenu__group usermenu__group--foot">
                    <button
                      type="button"
                      class="usermenu__item usermenu__item--danger"
                      role="menuitem"
                      @click="closeMenu(); doLogout()"
                    >
                      <span class="usermenu__ico"><TravelIcon name="sign-out" :size="16" /></span>
                      <span class="usermenu__label">退出登录</span>
                    </button>
                  </div>
                </div>
              </Transition>
            </div>
          </template>
          <template v-else-if="!isAuthPage">
            <!--
              未登录：只保留**一个**入口「开始规划」。
              已在登录/找回密码页时不重复显示指向 /login 的按钮。
            -->
            <RouterLink to="/login" class="btn btn-primary btn--sm" @click="close">
              开始规划
            </RouterLink>
          </template>
        </div>

        <button
          type="button"
          class="nav__toggle"
          :aria-expanded="open"
          aria-label="切换导航菜单"
          @click="open = !open"
        >
          <span></span>
          <span></span>
          <span></span>
        </button>
      </template>
    </div>

    <div v-if="open" ref="mobileDrawerRef" class="nav__mobile">
      <div class="nav__mobile-links">
        <RouterLink
          v-for="l in links"
          v-show="!l.auth || user.isLoggedIn"
          :key="l.to"
          :to="l.to"
          class="nav__mobile-link"
          @click="close"
        >
          <TravelIcon :name="l.icon" :size="16" />
          {{ l.label }}
        </RouterLink>
      </div>

      <div class="nav__mobile-theme">
        <span class="nav__mobile-theme-label">外观主题</span>
        <ThemeToggle />
      </div>

      <div class="nav__mobile-actions">
        <template v-if="user.isLoggedIn">
          <div class="nav__mobile-menu" role="menu" aria-label="账号与控制台入口">
            <div class="usermenu__head">
              <img v-if="showAvatarImg" class="usermenu__head-avatar" :src="avatarUrl" alt="" @error="avatarBroken = true" />
              <span v-else class="usermenu__head-avatar usermenu__avatar--initial">
                {{ initial }}
              </span>
              <div class="usermenu__head-text">
                <p class="usermenu__name">{{ user.userInfo?.username || '未设置昵称' }}</p>
                <p class="usermenu__email" :title="accountSubtitle">
                  {{ accountSubtitle }}
                </p>
              </div>
              <span v-if="roleBadge" class="usermenu__role">{{ roleBadge }}</span>
            </div>

            <div class="usermenu__group">
              <RouterLink to="/profile" class="usermenu__item" role="menuitem" @click="closeMenu(); close()">
                <TravelIcon name="user" :size="16" />
                <span class="usermenu__label">个人资料</span>
                <TravelIcon name="arrow-right" :size="14" class="usermenu__go" />
              </RouterLink>
              <RouterLink
                v-if="showAdmin"
                to="/admin"
                class="usermenu__item"
                role="menuitem"
                @click="closeMenu(); close()"
              >
                <TravelIcon name="gear" :size="16" />
                <span class="usermenu__label">管理台</span>
                <TravelIcon name="arrow-right" :size="14" class="usermenu__go" />
              </RouterLink>
            </div>

            <div class="usermenu__group usermenu__group--foot">
              <button
                type="button"
                class="usermenu__item usermenu__item--danger"
                role="menuitem"
                @click="closeMenu(); close(); doLogout()"
              >
                <TravelIcon name="sign-out" :size="16" />
                <span class="usermenu__label">退出登录</span>
              </button>
            </div>
          </div>
        </template>
        <template v-else-if="!isAuthPage">
          <RouterLink to="/login" class="btn btn-primary btn--sm nav__mobile-full" @click="close">
            开始规划
          </RouterLink>
        </template>
      </div>
    </div>
  </header>
</template>

<style scoped>
/* ==================== 全站悬浮空气感半透明胶囊 + 灵动岛导航栏 ==================== */
.nav {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  z-index: 60;
  padding: 12px 18px 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  background: transparent;
  pointer-events: none;
  --pill-track: rgba(15, 23, 42, 0.06);
  --pill-border: rgba(15, 23, 42, 0.1);
  --pill-ring: rgba(30, 41, 59, 0.55);
  transition: padding-top 0.38s cubic-bezier(0.32, 0.72, 0, 1);
}
.nav--home {
  position: absolute;
}
.nav--island {
  padding-top: 9px;
}

.nav__inner {
  pointer-events: auto;
  width: 100%;
  max-width: 1060px;
  margin: 0 auto;
  padding: 0 12px 0 20px;
  height: 54px;
  border-radius: 999px;
  /* 空气感半透明：仅柔和 blur，不加 saturate 避免背景偏色变实心蓝 */
  background: rgba(255, 255, 255, 0.42);
  -webkit-backdrop-filter: blur(12px);
  backdrop-filter: blur(12px);
  border: 1px solid rgba(15, 23, 42, 0.07);
  box-shadow: 0 4px 20px rgba(15, 23, 42, 0.05);
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  align-items: center;
  gap: 16px;
  transition:
    max-width 0.44s cubic-bezier(0.32, 0.72, 0, 1),
    height 0.4s cubic-bezier(0.32, 0.72, 0, 1),
    padding 0.38s cubic-bezier(0.32, 0.72, 0, 1),
    box-shadow 0.28s ease,
    background-color 0.28s ease,
    border-color 0.28s ease;
}
.nav--scrolled .nav__inner {
  background: rgba(255, 255, 255, 0.56);
  box-shadow: 0 6px 24px rgba(15, 23, 42, 0.07);
}

/* 深景实景图（首页 Hero / 行程详情 Hero / 个人资料横幅）：几乎无底色的空气感真透明 */
.nav--scenic {
  --pill-track: rgba(255, 255, 255, 0.1);
  --pill-border: rgba(255, 255, 255, 0.22);
  --pill-ring: rgba(255, 255, 255, 0.85);
}
.nav--scenic .nav__inner {
  background: rgba(255, 255, 255, 0.04);
  -webkit-backdrop-filter: blur(10px);
  backdrop-filter: blur(10px);
  border-color: rgba(255, 255, 255, 0.14);
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.08);
}
.nav--scenic .brand__text {
  color: rgba(255, 255, 255, 0.96);
  text-shadow: 0 1px 4px rgba(8, 15, 32, 0.2);
}
.nav--scenic .nav__links a {
  color: rgba(255, 255, 255, 0.78);
}
.nav--scenic .nav__links a:hover {
  color: #ffffff;
  background: rgba(255, 255, 255, 0.08);
}
.nav--scenic .nav__links a.router-link-active {
  color: #ffffff;
  background: rgba(255, 255, 255, 0.13);
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.15);
}
.nav--scenic .nav__toggle {
  background: rgba(255, 255, 255, 0.08);
  border-color: rgba(255, 255, 255, 0.2);
  color: #ffffff;
}
.nav--scenic .nav__island-label {
  color: rgba(255, 255, 255, 0.94);
}

:root[data-theme='dark'] .nav {
  --pill-track: rgba(255, 255, 255, 0.1);
  --pill-border: rgba(255, 255, 255, 0.16);
  --pill-ring: #ffffff;
}
:root[data-theme='dark'] .nav__inner {
  background: rgba(15, 23, 42, 0.3);
  border-color: rgba(255, 255, 255, 0.12);
  box-shadow: 0 6px 24px rgba(0, 0, 0, 0.24);
}
:root[data-theme='dark'] .nav--scrolled .nav__inner {
  background: rgba(15, 23, 42, 0.44);
}
:root[data-theme='dark'] .nav--scenic .nav__inner {
  background: rgba(15, 23, 42, 0.12);
  border-color: rgba(255, 255, 255, 0.14);
}

/* ==================== 苹果灵动岛收起态 ==================== */
.nav--island .nav__inner {
  max-width: 138px;
  height: 36px;
  padding: 0 4px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0;
  cursor: pointer;
}
.nav--island .nav__inner:hover {
  max-width: 152px;
  border-color: rgba(37, 99, 235, 0.22);
  box-shadow: 0 6px 22px rgba(15, 23, 42, 0.1);
}
.nav--scenic.nav--island .nav__inner:hover {
  border-color: rgba(255, 255, 255, 0.28);
}
.nav__island-pill {
  width: 100%;
  height: 100%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  padding: 0 10px;
  border: none;
  border-radius: 999px;
  background: transparent;
  color: var(--text);
  cursor: pointer;
  white-space: nowrap;
  animation: islandPop 0.26s cubic-bezier(0.32, 0.72, 0, 1);
}
.nav__island-pill:focus-visible {
  outline: 2px solid var(--prim);
  outline-offset: -2px;
}
.nav__island-mark {
  width: 20px;
  height: 20px;
  border-radius: 6px;
  overflow: hidden;
  flex-shrink: 0;
  display: grid;
  place-items: center;
}
.nav__island-mark img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.nav__island-label {
  font-size: 0.78rem;
  font-weight: 650;
  letter-spacing: 0.01em;
  color: var(--text);
}
.nav__island-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--prim);
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.18);
  flex-shrink: 0;
  transition: transform 0.2s ease;
}
.nav--scenic .nav__island-dot {
  background: #60a5fa;
  box-shadow: 0 0 0 3px rgba(96, 165, 250, 0.28);
}
.nav__island-pill:hover .nav__island-dot {
  transform: scale(1.22);
}

/* 展开后的内容柔和淡入，配合容器弹簧变形 */
.nav:not(.nav--island) .brand,
.nav:not(.nav--island) .nav__links,
.nav:not(.nav--island) .nav__actions {
  animation: islandContentIn 0.24s ease;
}
@keyframes islandPop {
  from { opacity: 0; transform: scale(0.92); }
  to { opacity: 1; transform: scale(1); }
}
@keyframes islandContentIn {
  from { opacity: 0; }
  to { opacity: 1; }
}

/* 左侧品牌标识 */
.brand {
  grid-column: 1;
  justify-self: start;
  display: inline-flex;
  align-items: center;
  gap: 9px;
  flex-shrink: 0;
  padding: 4px 8px 4px 2px;
  border-radius: 999px;
  transition: opacity 0.18s ease;
}
.brand:hover { opacity: 0.86; }
.brand:focus-visible {
  outline: 2px solid var(--prim);
  outline-offset: 2px;
}

.brand__mark {
  width: 28px;
  height: 28px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  overflow: hidden;
  flex-shrink: 0;
}
.brand__mark img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.brand__text {
  font-family: Georgia, 'Times New Roman', var(--font-display), serif;
  font-size: 1.08rem;
  font-weight: 700;
  letter-spacing: -0.01em;
  color: var(--text);
}
.brand__text em {
  font-style: normal;
  color: inherit;
}

/* 中央导航项：纯文字 + 柔蓝选中胶囊 */
.nav__links {
  grid-column: 2;
  justify-self: center;
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 0.92rem;
}

.nav__links a {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 7px 22px;
  border-radius: 999px;
  color: var(--text2);
  font-weight: 500;
  transition: color 0.18s ease, background-color 0.18s ease;
}
.nav__links a:hover {
  color: var(--text);
  background: rgba(37, 99, 235, 0.06);
}
.nav__links a.router-link-active {
  color: #1d4ed8;
  font-weight: 600;
  background: rgba(59, 130, 246, 0.12);
}
:root[data-theme='dark'] .nav__links a.router-link-active {
  color: #93c5fd;
  background: rgba(59, 130, 246, 0.22);
}

/* 右侧操作区：主题胶囊 + 纯圆形头像 */
.nav__actions {
  grid-column: 3;
  justify-self: end;
  display: flex;
  gap: 12px;
  align-items: center;
}

.usermenu { position: relative; }

.usermenu__btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  padding: 0;
  border: 2px solid rgba(255, 255, 255, 0.92);
  border-radius: 50%;
  background: var(--panel);
  box-shadow: 0 1px 4px rgba(15, 23, 42, 0.14);
  cursor: pointer;
  overflow: hidden;
  transition: transform 0.16s ease, box-shadow 0.18s ease, border-color 0.18s ease;
}
:root[data-theme='dark'] .usermenu__btn {
  border-color: rgba(255, 255, 255, 0.2);
}
.usermenu__btn:hover,
.usermenu__btn.is-open {
  transform: scale(1.04);
  border-color: var(--prim);
  box-shadow: 0 3px 10px rgba(37, 99, 235, 0.2);
}
.usermenu__btn:focus-visible { outline: 2px solid var(--prim); outline-offset: 2px; }

.usermenu__avatar {
  width: 100%;
  height: 100%;
  border-radius: 50%;
  object-fit: cover;
  display: block;
  background: var(--surface-soft);
}
.usermenu__avatar--initial {
  display: grid;
  place-items: center;
  font-size: 0.84rem;
  font-weight: 700;
  color: var(--prim);
  background: linear-gradient(135deg, #dbeafe, #eff6ff);
}
.usermenu__caret {
  color: var(--text3);
  transition: transform 0.22s cubic-bezier(0.2, 0.7, 0.2, 1);
}
.usermenu__caret.is-open { transform: rotate(180deg); }

.usermenu__panel {
  position: absolute;
  z-index: 70;
  top: calc(100% + 10px);
  right: 0;
  width: 300px;
  max-width: calc(100vw - 24px);
  padding: 6px;
  border: 1px solid var(--line);
  border-radius: 14px;
  /* 两级阴影：近处一层收边，远处一层抬起。
     单层大模糊会显得灰扑扑，两层才有「浮起来」的实感。 */
  box-shadow:
    0 1px 2px rgba(16, 24, 40, 0.05),
    0 12px 28px -6px rgba(16, 24, 40, 0.16),
    0 24px 52px -12px rgba(16, 24, 40, 0.12);
  background: var(--panel);
  overflow: hidden;
}

/* ---------- 1. 信息区 ---------- */
.usermenu__head {
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 13px 12px 14px;
  border-radius: 10px 10px 0 0;
  /* 用主色极淡的渐变当「封面」，与下方操作区自然分层；
     必须走变量：写死浅色渐变时深色主题下昵称/邮箱是白字压白底，看不见 */
  background: linear-gradient(180deg, var(--panel2), var(--panel));
  border-bottom: 1px solid var(--hairline);
  margin-bottom: 6px;
}

.usermenu__head-avatar {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  object-fit: cover;
  flex-shrink: 0;
  display: grid;
  place-items: center;
  font-size: 1rem;
  font-weight: 700;
  box-shadow: 0 0 0 1px rgba(16, 24, 40, 0.06);
}

.usermenu__head-text { min-width: 0; flex: 1; }

.usermenu__name {
  font-size: 0.88rem;
  font-weight: 650;
  color: var(--text);
  letter-spacing: -0.01em;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.usermenu__email {
  margin-top: 3px;
  font-size: 0.73rem;
  color: var(--text3);
  /* 邮箱要能看全：允许在任意位置断行，而不是截断成前半截 */
  overflow-wrap: anywhere;
  line-height: 1.45;
}

/* 角色标识：只有管理员才渲染，普通用户挂个「普通用户」标签没有信息量 */
.usermenu__role {
  flex-shrink: 0;
  align-self: flex-start;
  margin-top: 2px;
  padding: 2px 7px;
  border-radius: 5px;
  font-size: 0.66rem;
  font-weight: 700;
  letter-spacing: 0.02em;
  color: var(--prim);
  background: var(--primary-soft);
  border: 1px solid var(--blue-200);
}

/* ---------- 2/3. 操作区与危险区 ---------- */
.usermenu__group { display: flex; flex-direction: column; gap: 1px; }
/* 危险区用分割线隔开：退出与上面两项性质不同，不该混在一组里 */
.usermenu__group--foot {
  margin-top: 6px;
  padding-top: 6px;
  border-top: 1px solid var(--hairline);
}

.usermenu__item {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 8px 10px;
  border: none;
  border-radius: 9px;
  background: transparent;
  font-size: 0.845rem;
  font-weight: 550;
  color: var(--text2);
  text-align: left;
  transition: background-color 0.15s, color 0.15s;
}
.usermenu__item:hover { background: var(--surface-soft); color: var(--text); }
.usermenu__item:focus-visible { outline: 2px solid var(--prim); outline-offset: -2px; }

/*
 * 图标放在固定尺寸的方形浅底里。
 * 为什么：图标直接裸放时，不同图标的视觉重量差异很大（齿轮比用户重），
 * 一行行看会觉得参差。统一容器后左边缘对齐、重量一致，是精致感的关键。
 */
.usermenu__ico {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  border-radius: 8px;
  flex-shrink: 0;
  color: var(--text2);
  background: var(--surface-soft);
  transition: background-color 0.15s, color 0.15s;
}
.usermenu__item:hover .usermenu__ico {
  background: var(--primary-soft);
  color: var(--prim);
}

.usermenu__label { flex: 1; }

/* 右侧进入指示：默认不可见，悬停时淡入并轻微右移 —— 暗示「会跳转」 */
.usermenu__go {
  color: var(--text3);
  opacity: 0;
  transform: translateX(-3px);
  transition: opacity 0.15s, transform 0.15s;
}
.usermenu__item:hover .usermenu__go { opacity: 0.7; transform: translateX(0); }

/*
 * 退出登录：默认与其它项完全一致，悬停才转警示色。
 * 常亮红色会让它成为菜单里最显眼的一项，而它恰恰最不该被误点。
 * 只有鼠标停在上面（说明确实是奔它去的）才给出警示语义。
 */
.usermenu__item--danger:hover {
  background: rgba(224, 82, 82, 0.07);
  color: var(--danger);
}
.usermenu__item--danger:hover .usermenu__ico {
  background: rgba(224, 82, 82, 0.11);
  color: var(--danger);
}

/* 当前所在页：只高亮图标容器，不给整行铺色，避免菜单里出现大色块 */
.usermenu__panel .router-link-active { color: var(--prim); font-weight: 650; }
.usermenu__panel .router-link-active .usermenu__ico {
  background: var(--primary-soft);
  color: var(--prim);
}

/* 菜单出入：4px 位移 + 淡入，配 cubic-bezier 让它「落」下来而不是弹出来 */
.um-enter-active { transition: opacity 0.18s ease, transform 0.18s cubic-bezier(0.2, 0.7, 0.2, 1); }
.um-leave-active { transition: opacity 0.12s ease, transform 0.12s ease; }
.um-enter-from,
.um-leave-to { opacity: 0; transform: translateY(-6px); }

@media (prefers-reduced-motion: reduce) {
  .usermenu__caret,
  .usermenu__go,
  .um-enter-active,
  .um-leave-active { transition: none; }
}

.nav__toggle {
  display: none;
  margin-left: auto;
  width: 40px;
  height: 40px;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: var(--panel);
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 5px;
  color: var(--text);
}
.nav__toggle span {
  width: 18px;
  height: 2px;
  border-radius: 2px;
  background: currentColor;
  transition: transform 0.22s ease, opacity 0.22s ease;
}
.nav--open .nav__toggle span:nth-child(1) { transform: translateY(7px) rotate(45deg); }
.nav--open .nav__toggle span:nth-child(2) { opacity: 0; }
.nav--open .nav__toggle span:nth-child(3) { transform: translateY(-7px) rotate(-45deg); }

.nav__mobile {
  display: none;
  pointer-events: auto;
  width: 100%;
  max-width: 1060px;
  max-height: calc(100dvh - 82px);
  overflow-y: auto;
  margin: 8px auto 0;
  border: 1px solid var(--border);
  border-radius: 20px;
  padding: 12px 16px 16px;
  background: var(--panel);
  box-shadow: 0 14px 36px rgba(15, 23, 42, 0.16);
  --pill-track: rgba(15, 23, 42, 0.08);
  --pill-border: rgba(15, 23, 42, 0.12);
  --pill-ring: rgba(30, 41, 59, 0.55);
}
:root[data-theme='dark'] .nav__mobile {
  --pill-track: rgba(255, 255, 255, 0.14);
  --pill-border: rgba(255, 255, 255, 0.2);
  --pill-ring: #ffffff;
}
.nav__mobile-links {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.nav__mobile-theme {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 10px;
  padding: 10px 4px;
  border-top: 1px solid var(--hairline);
}
.nav__mobile-theme-label {
  font-size: 0.88rem;
  font-weight: 550;
  color: var(--text2);
}

/*
 * 移动端抽屉里的导航项。
 * 当前页同样要高亮——桌面端刚做了胶囊+底线，移动端若不做，
 * 同一个站点的两套导航就会不一致（用户在不同宽度看到不同反馈）。
 * 抽屉里是竖排列表，用左侧一条竖线 + 背景染色的方式，
 * 比复用桌面的底部指示线更贴合这种版式。
 */
.nav__mobile-link {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 12px 12px;
  margin: 0 -12px;
  border-radius: 10px;
  font-size: 0.95rem;
  font-weight: 500;
  color: var(--text2);
  transition: background-color 0.18s ease, color 0.18s ease;
}
.nav__mobile-link :deep(svg) { color: var(--text3); transition: color 0.18s ease; }

.nav__mobile-link:hover {
  background: rgba(37, 99, 235, 0.06);
  color: var(--text);
}

.nav__mobile-link.router-link-active {
  background: var(--primary-soft);
  color: var(--prim);
  font-weight: 650;
}
.nav__mobile-link.router-link-active :deep(svg) { color: var(--prim); }

@media (prefers-reduced-motion: reduce) {
  .nav__mobile-link,
  .nav__mobile-link :deep(svg) { transition: none; }
}

.nav__mobile-actions { display: flex; gap: 10px; margin-top: 14px; flex-wrap: wrap; }

/* 「进入规划」占整行：它是移动端的主操作，与账号菜单并列会显得同等重要 */
.nav__mobile-full { width: 100%; justify-content: center; }

/* 移动端账号菜单：抽屉里不放浮层，改为内联展开 ——
   抽屉本身已是覆盖层，再叠一个浮层既不好点也容易误触外面 */
.nav__mobile-usermenu { width: 100%; }
.nav__mobile-usermenu > .btn { width: 100%; justify-content: center; }

/*
 * 内联面板直接复用桌面端的 .usermenu__head / __item 结构，
 * 但有两处必须覆盖：
 *   · 圆角与阴影 —— 浮层是独立卡片，内联面板是抽屉的一部分，不需要抬起
 *   · 图标容器（.usermenu__ico）—— 窄屏空间紧，省掉方形浅底，
 *     直接裸放图标但固定 16px 宽度，保证每行文字左边缘对齐
 */
.nav__mobile-menu {
  width: 100%;
  margin-top: 4px;
  padding: 6px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: var(--panel2);
}
.nav__mobile-menu .usermenu__head {
  border-radius: 8px 8px 0 0;
  padding: 11px 10px 12px;
}
.nav__mobile-menu .usermenu__item > :deep(svg:first-child) {
  flex-shrink: 0;
  width: 16px;
  color: var(--text3);
}
.nav__mobile-menu .usermenu__item:hover > :deep(svg:first-child) { color: var(--prim); }
.nav__mobile-menu .usermenu__item--danger:hover > :deep(svg:first-child) { color: var(--danger); }

@media (max-width: 860px) {
  .nav__inner { grid-template-columns: 1fr auto; padding: 0 10px 0 16px; }
  .nav__links { display: none; }
  .nav__actions { display: none; }
  .nav__toggle { grid-column: 2; justify-self: end; display: flex; border-radius: 999px; width: 38px; height: 38px; }
  .nav__mobile { display: block; }
}
</style>
