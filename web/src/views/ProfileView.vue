<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import AppNavbar from '@/components/AppNavbar.vue'
import AppFooter from '@/components/AppFooter.vue'
import BackToTop from '@/components/BackToTop.vue'
import MemoryPanel from '@/components/MemoryPanel.vue'
import TravelIcon from '@/components/TravelIcon.vue'
import { AVATAR_BASE_URL } from '@/constants'
import {
  bindEmail,
  changePassword,
  deleteAccount,
  formatAccountEmail,
  getAvatars,
  sendCode,
  updateProfile
} from '@/api/user'
import { countItineraries } from '@/api/itinerary'
import { listConversations } from '@/api/conversation'
import { listMemories } from '@/api/memory'
import { useUiStore } from '@/stores/ui'
import { useLogout } from '@/composables/useLogout'
import { canAccessAdmin, roleLabel } from '@/utils/role'
import { getPasswordRules, passwordWeakReason } from '@/utils/passwordRule'
import { useUserStore } from '@/stores/user'

type TabKey = 'profile' | 'memories' | 'security'

const router = useRouter()
const ui = useUiStore()
const user = useUserStore()

const activeTab = ref<TabKey>('profile')

const avatars = ref<string[]>([])
const username = ref('')
const avatar = ref('')
const savingProfile = ref(false)
const dirty = ref(false)
const pickerOpen = ref(false)
const loadingAvatars = ref(true)

/* ---------------- 注销账号弹窗 ---------------- */
const delOpen = ref(false)
const delCode = ref('')
const delConfirmText = ref('')
const deleting = ref(false)
const delSending = ref(false)
const delError = ref('')
const delCountdown = ref(0)
let delTimer: number | null = null

/* ---------------- 补绑真实邮箱 ---------------- */
const bindForm = reactive({ email: '', code: '' })
const bindSending = ref(false)
const bindingEmail = ref(false)
const bindError = ref('')
const bindCountdown = ref(0)
let bindTimer: number | null = null

const pwdForm = reactive({ current: '', next: '', confirm: '' })
const savingPwd = ref(false)
const showPwd = ref(false)

const footprint = reactive({ itineraries: 0, conversations: 0, memories: 0 })
const loadingFootprint = ref(true)

function onDocKeydown(e: KeyboardEvent) {
  if (e.key !== 'Escape') return
  if (pickerOpen.value) pickerOpen.value = false
  if (delOpen.value && !deleting.value) closeDeleteModal()
}

onMounted(async () => {
  document.addEventListener('keydown', onDocKeydown)
  const info = await user.fetchUserInfo(true)
  if (info) {
    username.value = info.username ?? ''
    avatar.value = info.avatar ?? ''
  }
  dirty.value = false

  const [lib, its, convs, mems] = await Promise.allSettled([
    getAvatars(),
    countItineraries(),
    listConversations(),
    listMemories(false)
  ])

  if (lib.status === 'fulfilled') avatars.value = lib.value.avatars
  else ui.toast('头像库加载失败，可稍后重试', 'error')
  loadingAvatars.value = false

  if (its.status === 'fulfilled') footprint.itineraries = its.value
  if (convs.status === 'fulfilled') footprint.conversations = convs.value.length
  if (mems.status === 'fulfilled') footprint.memories = mems.value.memories.length
  loadingFootprint.value = false
})

const avatarUrl = computed(() => (avatar.value ? AVATAR_BASE_URL + avatar.value : ''))

/*
 * 头像加载失败兜底：头像在自建图床域名下，DNS 出问题时整站破图
 * （2026-12 实测）。失败切昵称首字占位，alt 置空避免文字溢出圆形边框；
 * 头像库里单张失败则隐藏该图、只留按钮底色，同样不露文件名 alt。
 */
const avatarBroken = ref(false)
watch(avatarUrl, () => {
  avatarBroken.value = false
})
const brokenPickerAvatars = ref<Set<string>>(new Set())
function onPickerAvatarError(a: string) {
  brokenPickerAvatars.value = new Set(brokenPickerAvatars.value).add(a)
}
const hasRealEmail = computed(() => user.userInfo?.has_real_email !== false)
const accountEmailLabel = computed(() => formatAccountEmail(user.userInfo))
const displayName = computed(
  () =>
    user.userInfo?.username ||
    (hasRealEmail.value ? user.userInfo?.email?.split('@')[0] : '') ||
    '旅行者'
)
const initial = computed(() => displayName.value.slice(0, 1).toUpperCase())
const isAdmin = computed(() => canAccessAdmin(user.userInfo?.role))
const adminRoleLabel = computed(() => roleLabel(user.userInfo?.role))

const pwdStrength = computed(() => {
  const v = pwdForm.next
  if (!v) return { score: 0, label: '', hint: '' }

  let score = 0
  if (v.length >= 8) score++
  if (v.length >= 12) score++
  const kinds = [/[a-z]/, /[A-Z]/, /\d/, /[^A-Za-z0-9]/].filter((r) => r.test(v)).length
  if (kinds >= 2) score++
  if (kinds >= 3) score++

  if (/^(.)\1+$/.test(v) || /^(?:0123|1234|abcd|qwer|password|admin)/i.test(v)) {
    score = Math.min(score, 1)
  }

  const labels = ['太弱', '偏弱', '一般', '较强', '很强']
  const hints = [
    '至少 8 位，建议混合字母与数字',
    '再加长一些会更安全',
    '可以再加大小写或符号',
    '强度不错',
    '强度很好'
  ]
  const s = Math.min(score, 4)
  return { score: s, label: labels[s], hint: hints[s] }
})

const pwdRules = computed(() => getPasswordRules(pwdForm.next))
const pwdMismatch = computed(
  () => pwdForm.confirm.length > 0 && pwdForm.next !== pwdForm.confirm
)
const canSubmitPwd = computed(
  () =>
    !savingPwd.value &&
    pwdForm.current.length > 0 &&
    passwordWeakReason(pwdForm.next) === null &&
    pwdForm.next === pwdForm.confirm
)

function openPicker() {
  if (loadingAvatars.value) {
    ui.toast('头像库还在加载…', 'info')
    return
  }
  if (!avatars.value.length) {
    ui.toast('头像库暂时不可用', 'error')
    return
  }
  pickerOpen.value = true
}

function chooseAvatar(name: string) {
  avatar.value = name
  dirty.value = true
  pickerOpen.value = false
  activeTab.value = 'profile'
}

async function saveProfile() {
  if (!username.value.trim()) {
    ui.toast('昵称不能为空', 'error')
    return
  }
  savingProfile.value = true
  try {
    const patch: { username?: string; avatar?: string } = { username: username.value.trim() }
    if (avatar.value) patch.avatar = avatar.value
    const updated = await updateProfile(patch)
    user.$patch({ userInfo: updated })
    dirty.value = false
    ui.toast('资料已更新', 'success')
  } catch (e: any) {
    ui.toast(e?.message ?? '保存失败', 'error')
  } finally {
    savingProfile.value = false
  }
}

function resetProfile() {
  username.value = user.userInfo?.username ?? ''
  avatar.value = user.userInfo?.avatar ?? ''
  dirty.value = false
}

async function savePassword() {
  const pwdReason = passwordWeakReason(pwdForm.next)
  if (pwdReason) {
    ui.toast(pwdReason, 'error')
    return
  }
  if (pwdForm.next !== pwdForm.confirm) {
    ui.toast('两次输入的新密码不一致', 'error')
    return
  }
  savingPwd.value = true
  try {
    await changePassword(pwdForm.current, pwdForm.next)
    ui.toast('密码已修改，请重新登录', 'success', 4500)
    user.clearAuth()
    router.replace('/login')
  } catch (e: any) {
    ui.toast(e?.message ?? '修改失败', 'error')
  } finally {
    savingPwd.value = false
  }
}

const { doLogout } = useLogout()

async function handleLogout() {
  await doLogout()
}

function handleDeleteAccount() {
  delCode.value = ''
  delConfirmText.value = ''
  delError.value = ''
  delOpen.value = true
}

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

function startBindCountdown() {
  bindCountdown.value = 60
  stopBindTimer()
  bindTimer = window.setInterval(() => {
    bindCountdown.value -= 1
    if (bindCountdown.value <= 0) stopBindTimer()
  }, 1000)
}

function stopBindTimer() {
  if (bindTimer !== null) {
    window.clearInterval(bindTimer)
    bindTimer = null
  }
}

const bindSendText = computed(() =>
  bindCountdown.value > 0 ? `${bindCountdown.value}s 后重发` : '发送验证码'
)
const canSubmitBind = computed(
  () =>
    !bindingEmail.value &&
    EMAIL_RE.test(bindForm.email.trim()) &&
    bindForm.code.trim().length === 6
)

async function handleSendBindCode() {
  const target = bindForm.email.trim().toLowerCase()
  if (!EMAIL_RE.test(target)) {
    bindError.value = '请输入正确的邮箱地址'
    return
  }
  bindSending.value = true
  bindError.value = ''
  try {
    await sendCode(target)
    startBindCountdown()
    ui.toast(`验证码已发送至 ${target}`, 'success')
  } catch (e: any) {
    bindError.value = e?.message ?? '验证码发送失败，请稍后重试'
  } finally {
    bindSending.value = false
  }
}

async function handleBindEmail() {
  if (!canSubmitBind.value) return
  bindingEmail.value = true
  bindError.value = ''
  try {
    const updated = await bindEmail(bindForm.email.trim().toLowerCase(), bindForm.code.trim())
    user.$patch({ userInfo: updated })
    bindForm.email = ''
    bindForm.code = ''
    stopBindTimer()
    ui.toast('真实邮箱已绑定', 'success')
  } catch (e: any) {
    bindError.value = e?.message ?? '绑定失败，请稍后重试'
  } finally {
    bindingEmail.value = false
  }
}

async function handleSendDeleteCode() {
  const email = user.userInfo?.email
  if (!email) {
    delError.value = '无法获取账号邮箱，请刷新页面后重试'
    return
  }
  delSending.value = true
  delError.value = ''
  try {
    await sendCode(email)
    startDeleteCountdown()
    ui.toast(`验证码已发送至 ${email}`, 'success')
  } catch (e: any) {
    delError.value = e?.message ?? '验证码发送失败，请稍后重试'
  } finally {
    delSending.value = false
  }
}

function startDeleteCountdown() {
  delCountdown.value = 60
  stopDeleteTimer()
  delTimer = window.setInterval(() => {
    delCountdown.value -= 1
    if (delCountdown.value <= 0) stopDeleteTimer()
  }, 1000)
}

function stopDeleteTimer() {
  if (delTimer !== null) {
    window.clearInterval(delTimer)
    delTimer = null
  }
}

const delSendText = computed(() =>
  delCountdown.value > 0 ? `${delCountdown.value} 秒后重发` : '发送验证码'
)
const canConfirmDelete = computed(() => {
  if (deleting.value) return false
  return hasRealEmail.value
    ? delCode.value.trim().length === 6
    : delConfirmText.value.trim() === '确认注销'
})

function closeDeleteModal() {
  if (deleting.value) return
  delOpen.value = false
  stopDeleteTimer()
}

async function confirmDeleteAccount() {
  if (!canConfirmDelete.value) return
  deleting.value = true
  delError.value = ''
  try {
    await deleteAccount(
      hasRealEmail.value
        ? { code: delCode.value.trim() }
        : { confirm_text: delConfirmText.value.trim() }
    )
    stopDeleteTimer()
    delOpen.value = false
    user.clearAuth()
    ui.toast('账号已注销', 'success')
    router.replace('/')
  } catch (e: any) {
    delError.value = e?.message ?? '注销失败，请稍后重试'
  } finally {
    deleting.value = false
  }
}

onUnmounted(() => {
  document.removeEventListener('keydown', onDocKeydown)
  stopDeleteTimer()
  stopBindTimer()
})
</script>

<template>
  <div class="pf-page">
    <AppNavbar />

    <main id="main" tabindex="-1">
      <!-- ==================== 1. 大理洱海实景个人横幅 ==================== -->
      <header class="pf-banner">
        <div class="pf-banner__bg" aria-hidden="true">
          <img src="/scenes/dali-erhai.jpg" alt="" class="pf-banner__img" />
          <div class="pf-banner__scrim"></div>
        </div>

        <div class="container pf-banner__inner">
          <div class="pf-identity">
            <!-- 唯一头像更换入口：头像右下角相机徽标 -->
            <button
              class="pf-avatar"
              type="button"
              :aria-label="avatarUrl ? '更换头像' : '选择头像'"
              @click="openPicker"
            >
              <img v-if="avatarUrl && !avatarBroken" :src="avatarUrl" alt="" @error="avatarBroken = true" />
              <span v-else class="pf-avatar__initial">{{ initial }}</span>
              <span class="pf-avatar__cam" aria-hidden="true">
                <TravelIcon name="camera" :size="14" />
              </span>
            </button>

            <div class="pf-id-body">
              <h1 class="pf-name">
                {{ displayName }}
                <span v-if="isAdmin" class="pf-role">{{ adminRoleLabel }}</span>
              </h1>
              <p class="pf-email">{{ accountEmailLabel }}</p>
              <div class="pf-id-actions">
                <RouterLink to="/itineraries" class="pf-banner-link">
                  <TravelIcon name="map" :size="14" />
                  查看我的行程
                </RouterLink>
                <span v-if="dirty" class="pf-unsaved-pill">有未保存资料</span>
              </div>
            </div>
          </div>

          <div class="pf-stats" :class="{ 'is-loading': loadingFootprint }">
            <RouterLink to="/itineraries" class="pf-stat">
              <b class="tabular-nums">
              <span v-if="loadingFootprint" class="pf-stat__skel" aria-label="加载中"></span>
              <template v-else>{{ footprint.itineraries }}</template>
            </b>
              <span>行程方案</span>
            </RouterLink>
            <RouterLink to="/chat" class="pf-stat">
              <b class="tabular-nums">
              <span v-if="loadingFootprint" class="pf-stat__skel" aria-label="加载中"></span>
              <template v-else>{{ footprint.conversations }}</template>
            </b>
              <span>规划对话</span>
            </RouterLink>
            <button type="button" class="pf-stat" @click="activeTab = 'memories'">
              <b class="tabular-nums">
              <span v-if="loadingFootprint" class="pf-stat__skel" aria-label="加载中"></span>
              <template v-else>{{ footprint.memories }}</template>
            </b>
              <span>AI 记忆</span>
            </button>
          </div>
        </div>
      </header>

      <!-- ==================== 2. 锚定底线 Tab 栏与内容区 ==================== -->
      <div class="pf-tabbar">
        <div class="container">
          <div class="pf-tabs" role="tablist" aria-label="个人中心分区">
            <button
              id="tab-profile"
              type="button"
              role="tab"
              class="pf-tab"
              :class="{ 'is-active': activeTab === 'profile' }"
              :aria-selected="activeTab === 'profile'"
              @click="activeTab = 'profile'"
            >
              <TravelIcon name="edit" :size="15" />
              基本资料
              <span v-if="dirty" class="pf-tab__dot" aria-label="有未保存更改"></span>
            </button>

            <button
              id="tab-memories"
              type="button"
              role="tab"
              class="pf-tab"
              :class="{ 'is-active': activeTab === 'memories' }"
              :aria-selected="activeTab === 'memories'"
              @click="activeTab = 'memories'"
            >
              <TravelIcon name="spark" :size="15" />
              AI 长期记忆
              <span v-if="!loadingFootprint" class="pf-tab__count tabular-nums">{{ footprint.memories }}</span>
            </button>

            <button
              id="tab-security"
              type="button"
              role="tab"
              class="pf-tab"
              :class="{ 'is-active': activeTab === 'security' }"
              :aria-selected="activeTab === 'security'"
              @click="activeTab = 'security'"
            >
              <TravelIcon name="shield" :size="15" />
              账号与安全
            </button>
          </div>
        </div>
      </div>

      <div class="container pf-body">
        <!-- Tab 1: 基本资料 -->
        <section v-show="activeTab === 'profile'" class="card pf-panel" role="tabpanel" aria-labelledby="tab-profile">
          <header class="pf-panel__head">
            <div>
              <h2>基本资料</h2>
              <p>修改展示昵称或点击上方头像更换形象</p>
            </div>
            <span v-if="dirty" class="pf-dirty">未保存</span>
          </header>

          <div class="pf-form">
            <div class="field">
              <label for="pf-username">昵称</label>
              <input
                id="pf-username"
                v-model="username"
                class="input"
                maxlength="10"
                placeholder="2-10 个字符"
                @input="dirty = true"
              />
              <p class="pf-counter tabular-nums">{{ username.length }} / 10</p>
            </div>

            <div v-if="hasRealEmail" class="field">
              <label for="pf-email">登录邮箱</label>
              <input id="pf-email" class="input" :value="user.userInfo?.email ?? ''" disabled />
              <p class="pf-tip">邮箱为账号唯一登录标识，暂不支持在线更改</p>
            </div>

            <div v-else class="pf-bind-box">
              <div class="pf-bind-box__head">
                <strong>绑定真实邮箱</strong>
                <span>{{ accountEmailLabel }}</span>
              </div>
              <p class="pf-tip">
                绑定常用邮箱后，可接收安全通知、开启密码登录与邮箱验证码校验。
              </p>
              <div class="pf-bind-grid">
                <input
                  id="bind-email"
                  v-model="bindForm.email"
                  class="input"
                  type="email"
                  autocomplete="email"
                  placeholder="输入你的真实邮箱"
                  aria-label="要绑定的真实邮箱"
                  :disabled="bindingEmail"
                />
                <div class="pf-bind-code">
                  <input
                    id="bind-code"
                    v-model="bindForm.code"
                    class="input"
                    type="text"
                    inputmode="numeric"
                    maxlength="6"
                    placeholder="6 位验证码"
                    aria-label="绑定邮箱验证码"
                    :disabled="bindingEmail"
                    @keyup.enter="handleBindEmail"
                  />
                  <button
                    class="btn btn-ghost btn--sm"
                    type="button"
                    :disabled="bindCountdown > 0 || bindSending || bindingEmail"
                    @click="handleSendBindCode"
                  >
                    {{ bindSending ? '发送中…' : bindSendText }}
                  </button>
                </div>
              </div>
              <p v-if="bindError" class="pf-error" role="alert">{{ bindError }}</p>
              <div class="pf-bind-actions">
                <button
                  class="btn btn-primary btn--sm"
                  type="button"
                  :disabled="!canSubmitBind"
                  @click="handleBindEmail"
                >
                  {{ bindingEmail ? '绑定中…' : '确认绑定邮箱' }}
                </button>
              </div>
            </div>

            <div class="pf-actions">
              <button v-if="dirty" class="btn btn-ghost btn--sm" type="button" @click="resetProfile">
                撤销改动
              </button>
              <button
                class="btn btn-primary"
                type="button"
                :disabled="savingProfile || !dirty"
                @click="saveProfile"
              >
                {{ savingProfile ? '保存中…' : dirty ? '保存资料' : '已是最新' }}
              </button>
            </div>
          </div>
        </section>

        <!-- Tab 2: AI 长期记忆（直接嵌入完整 MemoryPanel） -->
        <section v-show="activeTab === 'memories'" class="pf-memory-wrap" role="tabpanel" aria-labelledby="tab-memories">
          <MemoryPanel />
        </section>

        <!-- Tab 3: 账号与安全 -->
        <section v-show="activeTab === 'security'" class="pf-sec-grid" role="tabpanel" aria-labelledby="tab-security">
          <div class="card pf-panel">
            <header class="pf-panel__head">
              <div>
                <h2>修改密码</h2>
                <p>定期更新密码，保护你的行程与偏好记忆</p>
              </div>
            </header>

            <div v-if="hasRealEmail" class="pf-form">
              <div class="field">
                <label for="pwd-current">当前密码</label>
                <input
                  id="pwd-current"
                  v-model="pwdForm.current"
                  class="input"
                  :type="showPwd ? 'text' : 'password'"
                  autocomplete="current-password"
                />
              </div>

              <div class="field">
                <label for="pwd-next">新密码</label>
                <div class="pf-pwd">
                  <input
                    id="pwd-next"
                    v-model="pwdForm.next"
                    class="input"
                    :type="showPwd ? 'text' : 'password'"
                    minlength="8"
                    autocomplete="new-password"
                    placeholder="至少 8 位，含大小写字母与数字"
                  />
                  <button
                    class="pf-pwd__eye"
                    type="button"
                    :aria-label="showPwd ? '隐藏密码' : '显示密码'"
                    @click="showPwd = !showPwd"
                  >
                    <TravelIcon :name="showPwd ? 'eye-off' : 'eye'" :size="15" />
                  </button>
                </div>

                <ul class="pf-pwd-rules" aria-label="新密码要求">
                  <li v-for="r in pwdRules" :key="r.key" :class="{ 'is-ok': r.ok }">
                    <span aria-hidden="true">{{ r.ok ? '✓' : '·' }}</span>
                    {{ r.label }}
                  </li>
                </ul>

                <div v-if="pwdForm.next" class="pf-strength">
                  <span class="pf-strength__bars">
                    <i
                      v-for="n in 4"
                      :key="n"
                      :class="[`lv-${pwdStrength.score}`, { on: n <= pwdStrength.score }]"
                    ></i>
                  </span>
                  <span class="pf-strength__text">{{ pwdStrength.label }} · {{ pwdStrength.hint }}</span>
                </div>
              </div>

              <div class="field">
                <label for="pwd-confirm">确认新密码</label>
                <input
                  id="pwd-confirm"
                  v-model="pwdForm.confirm"
                  class="input"
                  :class="{ 'input--bad': pwdMismatch }"
                  :type="showPwd ? 'text' : 'password'"
                  minlength="8"
                  autocomplete="new-password"
                />
                <p v-if="pwdMismatch" class="pf-error">两次输入的新密码不一致</p>
              </div>

              <p class="pf-notice">
                <TravelIcon name="shield" :size="15" />
                修改密码后所有设备都会退出登录，需要使用新密码重新登录。
              </p>

              <div class="pf-actions">
                <button class="btn btn-primary" type="button" :disabled="!canSubmitPwd" @click="savePassword">
                  {{ savingPwd ? '提交中…' : '更新密码' }}
                </button>
              </div>
            </div>

            <div v-else class="pf-oauth-pwd-tip">
              <p>
                你当前通过第三方账号登录，尚未绑定真实邮箱，因此无需本地密码。
                若希望同时使用邮箱密码登录，请先在「基本资料」中绑定真实邮箱，之后即可通过「忘记密码」设置本地密码。
              </p>
              <button class="btn btn-ghost btn--sm" type="button" @click="activeTab = 'profile'">
                前往绑定真实邮箱
              </button>
            </div>
          </div>

          <div class="card pf-panel">
            <header class="pf-panel__head">
              <div>
                <h2>会话与账号</h2>
                <p>管理当前设备登录状态或永久注销账号</p>
              </div>
            </header>

            <div class="session-list">
              <div class="session-item">
                <div>
                  <h3>退出当前登录</h3>
                  <p>清除本地登录凭证，下次访问需重新输入账号密码。</p>
                </div>
                <button class="btn btn-ghost btn--sm" type="button" @click="handleLogout">
                  <TravelIcon name="key" :size="15" />
                  退出登录
                </button>
              </div>

              <div class="session-item session-item--danger">
                <div>
                  <h3>注销账号</h3>
                  <p>永久删除所有会话记录、行程方案与 AI 偏好记忆，操作不可恢复。</p>
                </div>
                <button class="btn btn-danger btn--sm" type="button" @click="handleDeleteAccount">
                  <TravelIcon name="alert" :size="15" />
                  注销账号
                </button>
              </div>
            </div>
          </div>
        </section>
      </div>
    </main>

    <AppFooter />
    <BackToTop />

    <!-- ==================== 注销账号弹窗 ==================== -->
    <Teleport to="body">
      <template v-if="delOpen">
        <div class="modal-backdrop" aria-hidden="true" @click="closeDeleteModal"></div>
        <div class="modal-box" role="dialog" aria-modal="true" aria-labelledby="del-title">
          <header class="modal-head">
            <h3 id="del-title">注销账号</h3>
            <button
              class="modal-close"
              type="button"
              aria-label="关闭注销弹窗"
              :disabled="deleting"
              @click="closeDeleteModal"
            >
              ×
            </button>
          </header>

          <p class="del-warn">
            注销将<strong>永久删除</strong>全部会话、行程与偏好记忆，无法恢复。
          </p>
          <template v-if="hasRealEmail">
            <p class="del-hint">
              请输入发送到 <strong>{{ user.userInfo?.email ?? '你的邮箱' }}</strong> 的 6 位验证码以确认操作。
            </p>

            <div class="del-field">
              <input
                v-model="delCode"
                class="input del-input"
                type="text"
                inputmode="numeric"
                autocomplete="one-time-code"
                maxlength="6"
                placeholder="6 位验证码"
                aria-label="注销账号确认验证码"
                :disabled="deleting"
                @keyup.enter="confirmDeleteAccount"
              />
              <button
                class="btn btn-ghost btn--sm"
                type="button"
                :disabled="delCountdown > 0 || delSending || deleting"
                @click="handleSendDeleteCode"
              >
                {{ delSending ? '发送中…' : delSendText }}
              </button>
            </div>
          </template>

          <template v-else>
            <p class="del-hint">
              当前账号为第三方登录且未绑定真实邮箱，请输入 <strong>确认注销</strong> 以确认永久删除。
            </p>
            <div class="del-field">
              <input
                v-model="delConfirmText"
                class="input del-input"
                type="text"
                placeholder="请输入：确认注销"
                aria-label="输入确认注销以确认删除账号"
                :disabled="deleting"
                @keyup.enter="confirmDeleteAccount"
              />
            </div>
          </template>

          <p v-if="delError" class="del-error" role="alert">{{ delError }}</p>

          <footer class="modal-foot">
            <button
              class="btn btn-danger btn--block"
              type="button"
              :disabled="!canConfirmDelete"
              @click="confirmDeleteAccount"
            >
              {{ deleting ? '注销中…' : '确认注销' }}
            </button>
          </footer>
        </div>
      </template>
    </Teleport>

    <!-- ==================== 头像选择弹窗 ==================== -->
    <Teleport to="body">
      <template v-if="pickerOpen">
        <div class="modal-backdrop" aria-hidden="true" @click="pickerOpen = false"></div>
        <div class="modal-box modal-box--wide" role="dialog" aria-modal="true" aria-label="选择头像">
          <header class="modal-head">
            <h3>选择头像</h3>
            <button class="modal-close" type="button" aria-label="关闭头像选择弹窗" @click="pickerOpen = false">
              ×
            </button>
          </header>
          <p class="picker-hint">选好后点基本资料页的「保存资料」即可生效</p>

          <div class="picker-grid">
            <button
              v-for="a in avatars"
              :key="a"
              class="picker-opt"
              :class="{ 'is-active': a === avatar }"
              :aria-label="`选择头像 ${a}`"
              type="button"
              @click="chooseAvatar(a)"
            >
              <img v-if="!brokenPickerAvatars.has(a)" :src="AVATAR_BASE_URL + a" alt="" loading="lazy" @error="onPickerAvatarError(a)" />
              <span v-else class="picker-opt__initial" aria-hidden="true">{{ initial }}</span>
              <span v-if="a === avatar" class="picker-check" aria-hidden="true">
                <TravelIcon name="check" :size="12" />
              </span>
            </button>
          </div>
        </div>
      </template>
    </Teleport>
  </div>
</template>

<style scoped>
/* ==================== 1. 大理洱海实景个人横幅 ==================== */
.pf-page {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}
.pf-page > main {
  flex: 1;
}
.pf-banner {
  position: relative;
  color: #fff;
  padding: calc(var(--nav-h) + 28px) 0 42px;
  overflow: hidden;
}
.pf-banner__bg {
  position: absolute;
  inset: 0;
  z-index: 0;
}
.pf-banner__img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: center 52%;
  display: block;
}
.pf-banner__scrim {
  position: absolute;
  inset: 0;
  background: linear-gradient(
    180deg,
    rgba(11, 28, 48, 0.32) 0%,
    rgba(11, 28, 48, 0.62) 100%
  );
}
.pf-banner__inner {
  position: relative;
  z-index: 2;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  flex-wrap: wrap;
}

.pf-identity {
  display: flex;
  align-items: center;
  gap: 20px;
  min-width: 0;
}

.pf-avatar {
  position: relative;
  width: 92px;
  height: 92px;
  border-radius: 50%;
  padding: 3px;
  background: rgba(255, 255, 255, 0.85);
  border: none;
  flex-shrink: 0;
  box-shadow: 0 12px 28px rgba(0, 0, 0, 0.28);
  transition: transform 0.22s;
}
.pf-avatar:hover { transform: scale(1.03); }
.pf-avatar img,
.pf-avatar__initial {
  width: 100%;
  height: 100%;
  border-radius: 50%;
  object-fit: cover;
  display: grid;
  place-items: center;
  background: var(--panel);
  color: var(--prim);
  font-size: 2.1rem;
  font-weight: 800;
}
.pf-avatar__cam {
  position: absolute;
  right: 0;
  bottom: 0;
  width: 30px;
  height: 30px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  background: var(--prim);
  color: #fff;
  border: 2px solid #fff;
}

.pf-id-body { min-width: 0; }
.pf-name {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 1.55rem;
  font-weight: 800;
  letter-spacing: -0.02em;
  text-shadow: 0 2px 10px rgba(0, 0, 0, 0.24);
}
.pf-role {
  font-size: 0.7rem;
  font-weight: 700;
  padding: 3px 9px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.2);
  border: 1px solid rgba(255, 255, 255, 0.35);
}
.pf-email {
  margin-top: 4px;
  font-size: 0.86rem;
  color: rgba(255, 255, 255, 0.82);
}
.pf-id-actions {
  margin-top: 10px;
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.pf-banner-link {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 14px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.16);
  border: 1px solid rgba(255, 255, 255, 0.28);
  color: #fff;
  font-size: 0.8rem;
  font-weight: 600;
  backdrop-filter: blur(8px);
  transition: background-color 0.18s;
}
.pf-banner-link:hover { background: rgba(255, 255, 255, 0.26); }
.pf-unsaved-pill {
  padding: 4px 10px;
  border-radius: 999px;
  background: rgba(245, 158, 11, 0.9);
  color: #fff;
  font-size: 0.74rem;
  font-weight: 600;
}

.pf-stats {
  display: flex;
  gap: 12px;
}
/* 统计加载骨架：用呼吸条代替「—」，避免被误读成没有数据 */
.pf-stat__skel {
  display: inline-block;
  width: 34px;
  height: 20px;
  border-radius: 6px;
  background: rgba(255, 255, 255, 0.35);
  animation: pfSkel 1.2s ease-in-out infinite;
}
@keyframes pfSkel {
  50% { opacity: 0.45; }
}
@media (prefers-reduced-motion: reduce) {
  .pf-stat__skel { animation: none; }
}
.pf-stat {
  min-width: 96px;
  padding: 12px 18px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.14);
  border: 1px solid rgba(255, 255, 255, 0.24);
  backdrop-filter: blur(10px);
  color: #fff;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  text-align: center;
  transition: background-color 0.18s, transform 0.18s;
}
.pf-stat:hover {
  background: rgba(255, 255, 255, 0.22);
  transform: translateY(-2px);
}
.pf-stat b { font-size: 1.4rem; font-weight: 800; line-height: 1.2; }
.pf-stat span { font-size: 0.75rem; opacity: 0.85; }

/* ==================== 2. 锚定底线 Tab 与内容区 ==================== */
.pf-tabbar {
  background: var(--panel);
  border-bottom: 1px solid var(--hairline);
}

.pf-tabs {
  display: flex;
  align-items: center;
  gap: 8px;
  overflow-x: auto;
  scrollbar-width: none;
}
.pf-tabs::-webkit-scrollbar { display: none; }

.pf-tab {
  position: relative;
  flex: none;
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 15px 14px;
  border: none;
  background: transparent;
  color: var(--text2);
  font-size: 0.9rem;
  font-weight: 600;
  white-space: nowrap;
  transition: color 0.18s;
}
.pf-tab:hover { color: var(--text); }
.pf-tab[aria-selected='true'] {
  color: var(--prim);
}
.pf-tab[aria-selected='true']::after {
  content: '';
  position: absolute;
  inset: auto 8px 0;
  border-block-end: 2.5px solid var(--prim);
  border-radius: 2px 2px 0 0;
}
.pf-tab__count {
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--panel2);
  color: var(--text3);
  font-size: 0.72rem;
}
.pf-tab[aria-selected='true'] .pf-tab__count {
  background: var(--primary-soft);
  color: var(--prim);
}
.pf-tab__dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #f59e0b;
}

.pf-body {
  padding-top: 28px;
  padding-bottom: 64px;
}

.pf-panel {
  padding: 26px 28px;
}
.pf-form :deep(.input),
.pf-form .input {
  border: 1px solid var(--border);
  background: var(--panel2);
  border-radius: 12px;
  padding: 11px 16px;
}
.pf-form .input:focus {
  background: var(--panel);
  border-color: var(--prim);
}
.pf-form .input:disabled {
  opacity: 0.72;
  cursor: not-allowed;
}
.pf-panel__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 20px;
}
.pf-panel__head h2 { font-size: 1.08rem; font-weight: 750; }
.pf-panel__head p { font-size: 0.82rem; color: var(--text3); margin-top: 3px; }
.pf-dirty {
  padding: 3px 10px;
  border-radius: 999px;
  background: var(--gold-soft);
  color: var(--gold-600);
  font-size: 0.75rem;
  font-weight: 700;
}

.pf-form {
  max-width: 520px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.pf-counter, .pf-tip {
  margin-top: 5px;
  font-size: 0.76rem;
  color: var(--text3);
}
.pf-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 4px;
}

/* 密码强度 */
.pf-pwd { position: relative; }
.pf-pwd .input { padding-right: 40px; }
.pf-pwd__eye {
  position: absolute;
  right: 8px;
  top: 50%;
  transform: translateY(-50%);
  width: 30px;
  height: 30px;
  border-radius: 8px;
  border: none;
  background: transparent;
  color: var(--text3);
  display: grid;
  place-items: center;
}
.pf-pwd__eye:hover { color: var(--text); }
.pf-strength {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 8px;
}
.pf-strength__bars {
  display: flex;
  gap: 4px;
  width: 88px;
}
.pf-strength__bars i {
  flex: 1;
  height: 4px;
  border-radius: 99px;
  background: var(--border);
}
.pf-strength__bars i.on.lv-1 { background: var(--danger); }
.pf-strength__bars i.on.lv-2 { background: #f59e0b; }
.pf-strength__bars i.on.lv-3 { background: var(--prim); }
.pf-strength__bars i.on.lv-4 { background: var(--success); }
.pf-strength__text { font-size: 0.76rem; color: var(--text3); }
.pf-error { margin-top: 5px; font-size: 0.78rem; color: var(--danger); }
.input--bad { border-color: var(--danger); }

.pf-notice {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 10px 14px;
  border-radius: 12px;
  background: var(--primary-soft);
  color: var(--prim);
  font-size: 0.8rem;
  line-height: 1.55;
}
.pf-notice :deep(svg) { flex-shrink: 0; margin-top: 2px; }

/* 账号与安全两栏 */
.pf-sec-grid {
  display: grid;
  grid-template-columns: 1.15fr 1fr;
  gap: 20px;
  align-items: start;
}
.session-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.session-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 16px 18px;
  border-radius: 14px;
  background: var(--panel2);
  border: 1px solid var(--border);
}
.session-item h3 { font-size: 0.94rem; font-weight: 700; }
.session-item p { font-size: 0.8rem; color: var(--text3); margin-top: 4px; line-height: 1.55; }
.session-item--danger {
  border-color: rgba(229, 72, 77, 0.26);
  background: rgba(229, 72, 77, 0.04);
}
.session-item button { flex-shrink: 0; }

/* ==================== 弹窗通用 ==================== */
.modal-backdrop {
  position: fixed;
  inset: 0;
  z-index: 90;
  background: rgba(14, 26, 41, 0.56);
  backdrop-filter: blur(4px);
}
.modal-box {
  position: fixed;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  z-index: 95;
  width: min(440px, calc(100vw - 28px));
  padding: 22px 24px;
  border-radius: var(--r-l);
  background: var(--panel);
  border: 1px solid var(--hairline);
  box-shadow: var(--shadow-lift);
}
.modal-box--wide { width: min(520px, calc(100vw - 28px)); }
.modal-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}
.modal-head h3 { font-size: 1.08rem; font-weight: 750; }
.modal-close {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  border: 1px solid var(--border);
  background: var(--panel2);
  color: var(--text2);
  font-size: 1.1rem;
  display: grid;
  place-items: center;
}
.modal-close:hover { color: var(--text); border-color: var(--prim); }
.modal-foot { margin-top: 18px; }

.del-warn { font-size: 0.88rem; color: var(--danger); line-height: 1.6; }
.del-hint { margin-top: 8px; font-size: 0.84rem; color: var(--text2); line-height: 1.6; }
.del-field { display: flex; gap: 10px; margin-top: 16px; }
.del-input { flex: 1; }
.del-error { margin-top: 8px; font-size: 0.8rem; color: var(--danger); }

.picker-hint { font-size: 0.82rem; color: var(--text3); margin-bottom: 14px; }
.picker-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(72px, 1fr));
  gap: 12px;
  max-height: 320px;
  overflow-y: auto;
  padding: 2px;
}
.picker-opt {
  position: relative;
  aspect-ratio: 1;
  border-radius: 50%;
  padding: 3px;
  border: 2px solid transparent;
  background: var(--panel2);
  overflow: hidden;
  transition: transform 0.16s, border-color 0.16s;
}
.picker-opt:hover { transform: scale(1.05); border-color: var(--blue-300); }
.picker-opt.is-active { border-color: var(--prim); }
.picker-opt__initial {
  display: grid;
  place-items: center;
  width: 100%;
  height: 100%;
  font-weight: 750;
  color: var(--prim);
  background: var(--primary-soft);
}
.picker-opt img { width: 100%; height: 100%; border-radius: 50%; object-fit: cover; display: block; }
.picker-check {
  position: absolute;
  right: 2px;
  bottom: 2px;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: var(--prim);
  color: #fff;
  display: grid;
  place-items: center;
  border: 2px solid var(--panel);
}

/* 补绑真实邮箱 & 三方账号密码提示 */
.pf-pwd-rules {
  list-style: none;
  margin: 8px 0 0;
  padding: 0;
  display: flex;
  flex-wrap: wrap;
  gap: 6px 12px;
  font-size: 0.76rem;
  color: var(--text3);
}
.pf-pwd-rules li {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  transition: color 0.16s ease;
}
.pf-pwd-rules li.is-ok {
  color: var(--success);
  font-weight: 550;
}
.pf-bind-box {
  padding: 16px 18px;
  border-radius: 14px;
  background: var(--panel2);
  border: 1px solid var(--hairline);
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.pf-bind-box__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}
.pf-bind-box__head strong {
  font-size: 0.92rem;
  color: var(--text);
}
.pf-bind-box__head span {
  font-size: 0.78rem;
  color: var(--text3);
}
.pf-bind-grid {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.pf-bind-code {
  display: flex;
  gap: 10px;
  align-items: center;
}
.pf-bind-code .input {
  flex: 1;
  min-width: 0;
}
.pf-bind-actions {
  display: flex;
  justify-content: flex-end;
}
.pf-oauth-pwd-tip {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 14px;
  padding: 16px 18px;
  border-radius: 12px;
  background: var(--panel2);
  border: 1px solid var(--hairline);
  font-size: 0.86rem;
  line-height: 1.7;
  color: var(--text2);
}

@media (max-width: 860px) {
  .pf-sec-grid { grid-template-columns: 1fr; }
  .pf-stats { width: 100%; }
  .pf-stat { flex: 1; min-width: 0; }
}
@media (max-width: 600px) {
  .pf-identity { flex-direction: column; align-items: flex-start; }
  .session-item { flex-direction: column; align-items: flex-start; }
}
</style>
