<script setup lang="ts">
/**
 * LoginView · 极简纯白画布登录/注册页（无卡片、无分栏）
 *
 * 顶栏复用全站统一的 AppNavbar，底部衔接 AppFooter，
 * 中央留白画布上只保留品牌标识、标题、浅灰胶囊输入框与主行动按钮。
 */
import { computed, nextTick, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  exchangeOAuthCode,
  getOAuthProviders,
  login,
  register,
  sendCode,
  type OAuthProvider
} from '@/api/user'
import { API_BASE_URL } from '@/api/http'
import { useUserStore } from '@/stores/user'
import { useUiStore } from '@/stores/ui'
import AppNavbar from '@/components/AppNavbar.vue'
import AppFooter from '@/components/AppFooter.vue'
import TravelIcon from '@/components/TravelIcon.vue'
import { AUTH_COPY } from '@/constants/copy'
import { getPasswordRules, passwordWeakReason } from '@/utils/passwordRule'

type Mode = 'login' | 'register'

const router = useRouter()
const route = useRoute()
const user = useUserStore()
const ui = useUiStore()

const initial = route.query.tab
const mode = ref<Mode>(initial === 'register' ? 'register' : 'login')
const loading = ref(false)
const oauthProviders = ref<OAuthProvider[]>([])
const oauthPending = ref<OAuthProvider | null>(null)
const oauthExchanging = ref(false)

const OAUTH_META: Record<OAuthProvider, { label: string }> = {
  linuxdo: { label: 'LINUX DO' },
  github: { label: 'GitHub' },
  google: { label: 'Google' }
}

const loginForm = reactive({ email: '', password: '' })
const remember = ref(true)

const regForm = reactive({ email: '', username: '', password: '', code: '' })
const countdown = ref(0)
let timer: ReturnType<typeof setInterval> | null = null

const codeInputEl = ref<HTMLInputElement | null>(null)
const loginPwdEl = ref<HTMLInputElement | null>(null)
const showCodeHelp = ref(false)

const regPwdRules = computed(() => getPasswordRules(regForm.password))
const pwdStrength = computed(() => {
  const v = regForm.password
  if (!v) return 0
  let score = v.length >= 8 ? 1 : 0
  if (v.length >= 12) score += 1
  if (/[a-zA-Z]/.test(v) && /\d/.test(v)) score += 1
  if (/[^a-zA-Z0-9]/.test(v)) score += 1
  return Math.min(score, 4)
})
const pwdStrengthLabel = computed(
  () => ['', '偏弱', '还行', '不错', '很稳'][pwdStrength.value]
)

const showLoginPwd = ref(false)
const showRegPwd = ref(false)
const errors = reactive<Record<string, string>>({})

function clearError(k: string) {
  if (errors[k]) delete errors[k]
}
watch(mode, () => {
  Object.keys(errors).forEach((k) => delete errors[k])
  showCodeHelp.value = false
})

const REMEMBER_KEY = 'voyage-remember-email'
onMounted(() => {
  try {
    const saved = localStorage.getItem(REMEMBER_KEY)
    if (saved) {
      loginForm.email = saved
      remember.value = true
    }
  } catch {
    /* 忽略 */
  }
  void loadOAuthProviders()

  const oauthError = route.query.oauth_error
  if (typeof oauthError === 'string' && oauthError) {
    errors.form = oauthError
    ui.toast(oauthError, 'error')
    void cleanOAuthQuery()
  }

  const oauthCode = route.query.oauth_code
  if (typeof oauthCode === 'string' && oauthCode) {
    void handleOAuthExchange(oauthCode)
  }
})

async function loadOAuthProviders() {
  try {
    const res = await getOAuthProviders()
    oauthProviders.value = Array.isArray(res?.providers) ? res.providers : []
  } catch {
    oauthProviders.value = []
  }
}

async function cleanOAuthQuery() {
  const nextQuery = { ...route.query }
  delete nextQuery.oauth_code
  delete nextQuery.oauth_error
  await router.replace({ path: route.path, query: nextQuery })
}

function startOAuth(provider: OAuthProvider) {
  if (loading.value || oauthExchanging.value) return
  oauthPending.value = provider
  window.location.href = `${API_BASE_URL}/auth/${provider}/login`
}

async function handleOAuthExchange(code: string) {
  oauthExchanging.value = true
  try {
    const res = await exchangeOAuthCode(code)
    user.setAuth(res)
    await user.fetchUserInfo(true)
    ui.toast(AUTH_COPY.loginSuccess, 'success')
    await router.replace(withExample(safeRedirect()))
  } catch (e: any) {
    user.clearAuth()
    const msg = e?.message ?? '第三方登录失败，请重试'
    errors.form = msg
    ui.toast(msg, 'error')
    await cleanOAuthQuery()
  } finally {
    oauthExchanging.value = false
  }
}
onUnmounted(() => {
  stopTimer()
})

function stopTimer() {
  if (timer) {
    clearInterval(timer)
    timer = null
  }
}

function startCountdown() {
  countdown.value = 60
  timer = setInterval(() => {
    countdown.value -= 1
    if (countdown.value <= 0) stopTimer()
  }, 1000)
}

function switchMode(m: Mode) {
  mode.value = m
}

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

async function handleSendCode() {
  const email = regForm.email.trim()
  if (!EMAIL_RE.test(email)) {
    errors.email = AUTH_COPY.emailInvalid
    return
  }
  clearError('email')
  try {
    await sendCode(email)
    ui.toast(AUTH_COPY.codeSent, 'success')
    startCountdown()
    await nextTick()
    codeInputEl.value?.focus()
  } catch (e: any) {
    ui.toast(e?.message ?? '验证码发送失败', 'error')
  }
}

const pendingExample = computed(() => {
  const raw = route.query.example
  const value = Array.isArray(raw) ? raw[0] : raw
  return typeof value === 'string' ? value : ''
})

function withExample(path: string): string {
  if (!pendingExample.value) return path
  const sep = path.includes('?') ? '&' : '?'
  return `${path}${sep}example=${encodeURIComponent(pendingExample.value)}`
}

function safeRedirect(): string {
  const raw = route.query.redirect
  const value = Array.isArray(raw) ? raw[0] : raw
  if (typeof value === 'string' && value.startsWith('/') && !value.startsWith('//')) {
    return value
  }
  return '/chat'
}

function validateLogin(): boolean {
  Object.keys(errors).forEach((k) => delete errors[k])
  if (!loginForm.email.trim()) {
    errors.email = AUTH_COPY.emailRequired
    return false
  }
  if (!EMAIL_RE.test(loginForm.email.trim())) {
    errors.email = AUTH_COPY.emailInvalid
    return false
  }
  if (!loginForm.password) {
    errors.password = AUTH_COPY.passwordRequired
    return false
  }
  return true
}

function validateRegister(): boolean {
  Object.keys(errors).forEach((k) => delete errors[k])
  let ok = true
  if (!regForm.email.trim() || !EMAIL_RE.test(regForm.email.trim())) {
    errors.email = regForm.email.trim() ? AUTH_COPY.emailInvalid : AUTH_COPY.emailRequired
    ok = false
  }
  if (!regForm.code.trim()) {
    errors.code = AUTH_COPY.codeRequired
    ok = false
  }
  const name = regForm.username.trim()
  if (!name) {
    errors.username = AUTH_COPY.usernameRequired
    ok = false
  } else if (name.length < 2 || name.length > 10) {
    errors.username = AUTH_COPY.usernameLength
    ok = false
  }
  const pwdReason = passwordWeakReason(regForm.password)
  if (pwdReason) {
    errors.password = pwdReason
    ok = false
  }
  return ok
}

async function handleLogin() {
  if (!validateLogin()) return
  loading.value = true
  try {
    const res = await login(loginForm.email.trim(), loginForm.password)
    user.setAuth(res)
    await user.fetchUserInfo(true)

    try {
      if (remember.value) localStorage.setItem(REMEMBER_KEY, loginForm.email.trim())
      else localStorage.removeItem(REMEMBER_KEY)
    } catch {
      /* 忽略 */
    }
    ui.toast(AUTH_COPY.loginSuccess, 'success')
    router.replace(withExample(safeRedirect()))
  } catch (e: any) {
    user.clearAuth()
    errors.form = e?.message ?? '登录失败，稍后重试'
  } finally {
    loading.value = false
  }
}

async function handleRegister() {
  if (!validateRegister()) return
  loading.value = true
  try {
    const email = regForm.email.trim()
    await register({
      email,
      password: regForm.password,
      username: regForm.username.trim(),
      code: regForm.code.trim()
    })

    ui.toast(AUTH_COPY.registerSuccess, 'success')

    loginForm.email = email
    loginForm.password = ''
    regForm.password = ''
    regForm.code = ''

    mode.value = 'login'
    await nextTick()
    loginPwdEl.value?.focus()
  } catch (e: any) {
    errors.form = e?.message ?? '注册失败，稍后重试'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="auth-page">
    <AppNavbar />

    <main id="main" tabindex="-1" class="auth">
      <section class="auth__center">
        <RouterLink to="/" class="auth__brand">
          <span class="auth__brand-mark" aria-hidden="true">
            <img src="/voyage-icon-1.png?v=2" alt="" />
          </span>
          <span class="auth__brand-text">Voyage <em>AI</em></span>
        </RouterLink>

        <h1 class="auth__title">
          {{ mode === 'login' ? '欢迎回来' : '创建账号' }}
        </h1>
        <p class="auth__sub">
          {{
            mode === 'login'
              ? '登录 Voyage AI，继续你的旅程。'
              : '注册 Voyage AI，开启你的第一份可执行行程。'
          }}
        </p>

        <!-- ==================== 登录表单 ==================== -->
        <form v-if="mode === 'login'" class="auth__form" @submit.prevent="handleLogin">
          <div class="auth__field">
            <input
              id="login-email"
              v-model="loginForm.email"
              class="auth__pill"
              type="email"
              autocomplete="email"
              placeholder="请输入账号或邮箱"
              aria-label="邮箱"
              @input="clearError('email')"
            />
            <p v-if="errors.email" class="auth__err">{{ errors.email }}</p>
          </div>

          <div class="auth__field">
            <div class="auth__pill-wrap">
              <input
                id="login-pwd"
                ref="loginPwdEl"
                v-model="loginForm.password"
                class="auth__pill auth__pill--pwd"
                :type="showLoginPwd ? 'text' : 'password'"
                autocomplete="current-password"
                placeholder="请输入密码"
                aria-label="密码"
                @input="clearError('password')"
              />
              <button
                type="button"
                class="auth__eye"
                :aria-label="showLoginPwd ? '隐藏密码' : '显示密码'"
                @click="showLoginPwd = !showLoginPwd"
              >
                <TravelIcon :name="showLoginPwd ? 'eye-off' : 'eye'" :size="16" />
              </button>
            </div>
            <p v-if="errors.password" class="auth__err">{{ errors.password }}</p>
          </div>

          <p class="auth__legal">
            登录即代表已阅读并同意
            <RouterLink to="/terms">服务条款</RouterLink>
            和
            <RouterLink to="/privacy">隐私政策</RouterLink>
          </p>

          <label class="auth__check">
            <input v-model="remember" type="checkbox" />
            <span class="auth__check-box"><TravelIcon name="check" :size="11" /></span>
            <span>记住登录邮箱</span>
          </label>

          <div class="auth__links">
            <RouterLink to="/forgot" class="auth__link">忘记密码？</RouterLink>
            <button type="button" class="auth__link" @click="switchMode('register')">
              立即注册
            </button>
          </div>

          <p v-if="errors.form" class="auth__err auth__err--box" role="alert">
            {{ errors.form }}
          </p>

          <button class="auth__submit" type="submit" :disabled="loading || oauthExchanging">
            <template v-if="loading || oauthExchanging">
              <span class="auth__spinner" aria-hidden="true"></span>{{ oauthExchanging ? '正在完成第三方登录…' : '正在登录…' }}
            </template>
            <template v-else>登录</template>
          </button>
        </form>

        <!-- ==================== 注册表单 ==================== -->
        <form v-else class="auth__form" @submit.prevent="handleRegister">
          <div class="auth__field">
            <input
              id="reg-email"
              v-model="regForm.email"
              class="auth__pill"
              type="email"
              autocomplete="email"
              placeholder="请输入邮箱（用于接收验证码）"
              aria-label="注册邮箱"
              @input="clearError('email')"
            />
            <p v-if="errors.email" class="auth__err">{{ errors.email }}</p>
          </div>

          <div class="auth__field">
            <div class="auth__code-row">
              <input
                id="reg-code"
                ref="codeInputEl"
                v-model="regForm.code"
                class="auth__pill"
                maxlength="6"
                inputmode="numeric"
                placeholder="请输入 6 位验证码"
                aria-label="邮箱验证码"
                @input="clearError('code')"
              />
              <button
                type="button"
                class="auth__code-btn"
                :disabled="countdown > 0"
                @click="handleSendCode"
              >
                {{ countdown > 0 ? `${countdown}s` : '获取验证码' }}
              </button>
            </div>
            <div class="auth__code-meta">
              <p v-if="errors.code" class="auth__err">{{ errors.code }}</p>
              <button type="button" class="auth__help-btn" @click="showCodeHelp = !showCodeHelp">
                {{ showCodeHelp ? '收起提示' : '收不到验证码？' }}
              </button>
            </div>
            <ul v-if="showCodeHelp" class="auth__help-list">
              <li>请先检查<strong>垃圾邮件 / 广告邮件</strong>文件夹。</li>
              <li>确认邮箱拼写无误，发信通常需等待 10–60 秒。</li>
            </ul>
          </div>

          <div class="auth__field">
            <input
              id="reg-name"
              v-model="regForm.username"
              class="auth__pill"
              maxlength="10"
              placeholder="设置旅行昵称（2–10 个字符）"
              aria-label="旅行昵称"
              @input="clearError('username')"
            />
            <p v-if="errors.username" class="auth__err">{{ errors.username }}</p>
          </div>

          <div class="auth__field">
            <div class="auth__pill-wrap">
              <input
                id="reg-pwd"
                v-model="regForm.password"
                class="auth__pill auth__pill--pwd"
                :type="showRegPwd ? 'text' : 'password'"
                autocomplete="new-password"
                placeholder="设置密码（至少 8 位，含大小写字母与数字）"
                aria-label="设置密码"
                @input="clearError('password')"
              />
              <button
                type="button"
                class="auth__eye"
                :aria-label="showRegPwd ? '隐藏密码' : '显示密码'"
                @click="showRegPwd = !showRegPwd"
              >
                <TravelIcon :name="showRegPwd ? 'eye-off' : 'eye'" :size="16" />
              </button>
            </div>
            <ul class="auth__rules" aria-label="密码要求">
              <li v-for="r in regPwdRules" :key="r.key" :class="{ 'is-ok': r.ok }">
                <span aria-hidden="true">{{ r.ok ? '✓' : '·' }}</span>
                {{ r.label }}
              </li>
            </ul>
            <div v-if="regForm.password" class="auth__meter" aria-live="polite">
              <span class="auth__meter-track">
                <span
                  class="auth__meter-fill"
                  :class="`lv-${pwdStrength}`"
                  :style="{ width: `${pwdStrength * 25}%` }"
                ></span>
              </span>
              <span class="auth__meter-txt">强度：{{ pwdStrengthLabel }}</span>
            </div>
            <p v-if="errors.password" class="auth__err">{{ errors.password }}</p>
          </div>

          <div class="auth__links">
            <span class="auth__legal auth__legal--inline">
              注册即同意 <RouterLink to="/terms">服务条款</RouterLink> 和 <RouterLink to="/privacy">隐私政策</RouterLink>
            </span>
            <button type="button" class="auth__link" @click="switchMode('login')">
              返回登录
            </button>
          </div>

          <p v-if="errors.form" class="auth__err auth__err--box" role="alert">
            {{ errors.form }}
          </p>

          <button class="auth__submit" type="submit" :disabled="loading || oauthExchanging">
            <template v-if="loading">
              <span class="auth__spinner" aria-hidden="true"></span>正在注册…
            </template>
            <template v-else>注册</template>
          </button>
        </form>

        <!-- ==================== 第三方登录 ==================== -->
        <div v-if="oauthProviders.length" class="auth__oauth">
          <div class="auth__divider" aria-hidden="true">
            <span>其他方式登录</span>
          </div>
          <div class="auth__oauth-grid" :class="`auth__oauth-grid--${oauthProviders.length}`">
            <button
              v-for="p in oauthProviders"
              :key="p"
              type="button"
              class="auth__oauth-btn"
              :disabled="loading || oauthExchanging || oauthPending !== null"
              @click="startOAuth(p)"
            >
              <!-- LINUX DO（内联矢量：黑 / 白 / 金三段圆徽，零外链依赖） -->
              <svg v-if="p === 'linuxdo'" class="auth__oauth-ico" viewBox="0 0 24 24" aria-hidden="true">
                <defs>
                  <clipPath id="linuxdo-badge-clip">
                    <circle cx="12" cy="12" r="10.5" />
                  </clipPath>
                </defs>
                <g clip-path="url(#linuxdo-badge-clip)">
                  <rect x="0" y="0" width="24" height="7.6" fill="#1C1C1E" />
                  <rect x="0" y="7.6" width="24" height="8.8" fill="#F2F2F2" />
                  <rect x="0" y="16.4" width="24" height="7.6" fill="#FFB003" />
                </g>
                <circle cx="12" cy="12" r="10.5" fill="none" stroke="rgba(15,23,42,0.14)" stroke-width="0.9" />
              </svg>
              <!-- GitHub -->
              <svg v-else-if="p === 'github'" class="auth__oauth-ico" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                <path d="M12 2C6.48 2 2 6.58 2 12.26c0 4.54 2.87 8.39 6.84 9.75.5.09.68-.22.68-.49 0-.24-.01-1.04-.01-1.89-2.78.62-3.37-1.21-3.37-1.21-.45-1.18-1.11-1.5-1.11-1.5-.91-.64.07-.63.07-.63 1 .07 1.53 1.06 1.53 1.06.89 1.57 2.34 1.12 2.91.85.09-.66.35-1.12.63-1.37-2.22-.26-4.56-1.14-4.56-5.08 0-1.12.39-2.03 1.03-2.75-.1-.26-.45-1.3.1-2.71 0 0 .84-.28 2.75 1.05a9.35 9.35 0 0 1 5 0c1.91-1.33 2.75-1.05 2.75-1.05.55 1.41.2 2.45.1 2.71.64.72 1.03 1.63 1.03 2.75 0 3.95-2.34 4.82-4.57 5.07.36.32.68.94.68 1.9 0 1.37-.01 2.48-.01 2.82 0 .27.18.59.69.49A10.26 10.26 0 0 0 22 12.26C22 6.58 17.52 2 12 2Z" />
              </svg>
              <!-- Google -->
              <svg v-else class="auth__oauth-ico" viewBox="0 0 24 24" aria-hidden="true">
                <path fill="#4285F4" d="M21.8 12.23c0-.72-.06-1.41-.18-2.07H12v3.92h5.49a4.69 4.69 0 0 1-2.04 3.08v2.56h3.3c1.93-1.78 3.05-4.4 3.05-7.49Z" />
                <path fill="#34A853" d="M12 22c2.76 0 5.07-.91 6.75-2.48l-3.3-2.56c-.91.61-2.08.98-3.45.98-2.66 0-4.91-1.8-5.71-4.21H2.88v2.64A10 10 0 0 0 12 22Z" />
                <path fill="#FBBC05" d="M6.29 13.73A5.99 5.99 0 0 1 5.97 12c0-.6.11-1.18.32-1.73V7.63H2.88A10 10 0 0 0 2 12c0 1.61.39 3.14 1.08 4.49l3.21-2.76Z" />
                <path fill="#EA4335" d="M12 6.06c1.5 0 2.85.52 3.91 1.53l2.93-2.93C17.06 2.99 14.76 2 12 2a10 10 0 0 0-9.12 5.63l3.41 2.64C7.09 7.86 9.34 6.06 12 6.06Z" />
              </svg>
              <span>{{ oauthPending === p ? '跳转中…' : OAUTH_META[p].label }}</span>
            </button>
          </div>
        </div>
      </section>
    </main>

    <AppFooter />
  </div>
</template>

<style scoped>
.auth-page {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background: var(--panel);
}

.auth {
  flex: 1;
  display: grid;
  place-items: center;
  padding: calc(var(--nav-h) + 32px) 20px 80px;
}

.auth__center {
  width: min(392px, 100%);
  display: flex;
  flex-direction: column;
  align-items: center;
}

.auth__brand {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  color: var(--text);
  margin-bottom: 24px;
}
.auth__brand-mark {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  overflow: hidden;
  box-shadow: var(--shadow-sm);
}
.auth__brand-mark img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.auth__brand-text {
  font-family: var(--font-display);
  font-size: 1.08rem;
  font-weight: 750;
  letter-spacing: 0.01em;
}
.auth__brand-text em {
  font-style: normal;
  color: var(--prim);
}

.auth__title {
  font-family: var(--font-display);
  font-size: clamp(1.75rem, 2.8vw, 2.05rem);
  font-weight: 800;
  letter-spacing: -0.02em;
  text-align: center;
  color: var(--text);
}
.auth__sub {
  margin-top: 8px;
  font-size: 0.9rem;
  color: var(--text3);
  text-align: center;
}

/* ==================== 极简浅灰胶囊表单 ==================== */
.auth__form {
  width: 100%;
  margin-top: 30px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.auth__field {
  display: flex;
  flex-direction: column;
}

.auth__pill-wrap {
  position: relative;
  display: flex;
  align-items: center;
}

.auth__pill {
  width: 100%;
  height: 48px;
  padding: 0 20px;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: var(--panel2);
  color: var(--text);
  font-size: 0.92rem;
  outline: none;
  transition: background-color 0.18s, border-color 0.18s, box-shadow 0.18s;
}
.auth__pill::placeholder {
  color: var(--text3);
}
.auth__pill:focus {
  background: var(--panel);
  border-color: var(--prim);
  box-shadow: 0 0 0 3px var(--primary-soft);
}
.auth__pill--pwd {
  padding-right: 46px;
}

.auth__eye {
  position: absolute;
  right: 12px;
  width: 30px;
  height: 30px;
  border-radius: 50%;
  border: none;
  background: transparent;
  color: var(--text3);
  display: grid;
  place-items: center;
  transition: color 0.16s, background-color 0.16s;
}
.auth__eye:hover {
  color: var(--text);
  background: var(--border);
}

/* 验证码行 */
.auth__code-row {
  display: flex;
  gap: 10px;
}
.auth__code-row .auth__pill {
  flex: 1;
  min-width: 0;
}
.auth__code-btn {
  flex-shrink: 0;
  height: 48px;
  padding: 0 18px;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: var(--panel);
  color: var(--prim);
  font-size: 0.84rem;
  font-weight: 600;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
  transition: background-color 0.16s, border-color 0.16s;
}
.auth__code-btn:hover:not(:disabled) {
  background: var(--primary-soft);
  border-color: var(--prim);
}
.auth__code-btn:disabled {
  color: var(--text3);
  background: var(--panel2);
  cursor: not-allowed;
}

.auth__code-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 6px;
}
.auth__help-btn {
  margin-left: auto;
  padding: 0;
  border: none;
  background: transparent;
  color: var(--text3);
  font-size: 0.76rem;
  text-decoration: underline;
  text-underline-offset: 2px;
}
.auth__help-btn:hover { color: var(--prim); }
.auth__help-list {
  margin: 8px 0 0;
  padding: 10px 14px 10px 26px;
  border-radius: 12px;
  background: var(--panel2);
  border: 1px solid var(--border);
  font-size: 0.78rem;
  line-height: 1.65;
  color: var(--text2);
}

/* 密码规则与强度 */
.auth__rules {
  list-style: none;
  margin: 8px 0 0;
  padding: 0 6px;
  display: flex;
  flex-wrap: wrap;
  gap: 6px 12px;
  font-size: 0.74rem;
  color: var(--text3);
}
.auth__rules li {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  transition: color 0.16s ease;
}
.auth__rules li.is-ok {
  color: var(--success);
  font-weight: 550;
}
.auth__meter {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 7px;
  padding: 0 6px;
}
.auth__meter-track {
  flex: 1;
  height: 4px;
  border-radius: 999px;
  background: var(--panel2);
  overflow: hidden;
}
.auth__meter-fill {
  display: block;
  height: 100%;
  border-radius: 999px;
  transition: width 0.25s ease, background-color 0.25s ease;
}
.auth__meter-fill.lv-1 { background: var(--danger); }
.auth__meter-fill.lv-2 { background: #f59e0b; }
.auth__meter-fill.lv-3 { background: var(--prim); }
.auth__meter-fill.lv-4 { background: var(--success); }
.auth__meter-txt {
  font-size: 0.74rem;
  color: var(--text3);
  white-space: nowrap;
}

/* 协议、记住我、左右文字链接 */
.auth__legal {
  margin: 2px 0 0;
  padding: 0 2px;
  font-size: 0.78rem;
  color: var(--text3);
}
.auth__legal--inline {
  margin: 0;
  padding: 0;
}
.auth__legal a {
  color: var(--text2);
  text-decoration: underline;
  text-underline-offset: 2px;
}
.auth__legal a:hover { color: var(--prim); }

.auth__check {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 0 2px;
  font-size: 0.82rem;
  color: var(--text2);
  cursor: pointer;
  user-select: none;
  align-self: flex-start;
}
.auth__check input {
  position: absolute;
  opacity: 0;
  width: 0;
  height: 0;
}
.auth__check-box {
  width: 16px;
  height: 16px;
  border-radius: 4px;
  border: 1.5px solid var(--border);
  background: var(--panel);
  display: grid;
  place-items: center;
  color: #fff;
  transition: background-color 0.15s, border-color 0.15s;
}
.auth__check-box :deep(svg) {
  opacity: 0;
  transition: opacity 0.15s;
}
.auth__check input:checked + .auth__check-box {
  background: var(--prim);
  border-color: var(--prim);
}
.auth__check input:checked + .auth__check-box :deep(svg) {
  opacity: 1;
}
.auth__check input:focus-visible + .auth__check-box {
  outline: 2px solid var(--prim);
  outline-offset: 2px;
}

.auth__links {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 4px 2px 0;
}
.auth__link {
  padding: 0;
  border: none;
  background: transparent;
  color: var(--prim);
  font-size: 0.85rem;
  font-weight: 550;
  transition: opacity 0.16s;
}
.auth__link:hover {
  opacity: 0.8;
  text-decoration: underline;
  text-underline-offset: 3px;
}

/* 错误提示 */
.auth__err {
  margin: 6px 0 0;
  padding: 0 10px;
  font-size: 0.78rem;
  color: var(--danger);
}
.auth__err--box {
  margin: 0;
  padding: 10px 14px;
  border-radius: 12px;
  background: rgba(220, 38, 38, 0.08);
  border: 1px solid rgba(220, 38, 38, 0.22);
  text-align: center;
}

/* 主按钮：饱满实心蓝胶囊 */
.auth__submit {
  margin-top: 4px;
  width: 100%;
  height: 48px;
  border-radius: 999px;
  border: none;
  background: var(--primary);
  color: #fff;
  font-size: 0.96rem;
  font-weight: 650;
  letter-spacing: 0.04em;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  box-shadow: 0 10px 24px var(--glow);
  transition: background-color 0.18s, transform 0.18s, box-shadow 0.18s;
}
.auth__submit:hover:not(:disabled) {
  background: var(--blue-700);
  transform: translateY(-1px);
  box-shadow: 0 14px 28px var(--glow);
}
.auth__submit:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.auth__spinner {
  width: 16px;
  height: 16px;
  border-radius: 50%;
  border: 2px solid rgba(255, 255, 255, 0.42);
  border-top-color: #fff;
  animation: auth-spin 0.7s linear infinite;
}
@keyframes auth-spin {
  to { transform: rotate(360deg); }
}

/* ==================== 第三方登录（克制纯白胶囊） ==================== */
.auth__oauth {
  width: 100%;
  margin-top: 24px;
}
.auth__divider {
  display: flex;
  align-items: center;
  gap: 12px;
  color: var(--text3);
  font-size: 0.78rem;
  margin-bottom: 14px;
}
.auth__divider::before,
.auth__divider::after {
  content: '';
  flex: 1;
  height: 1px;
  background: var(--hairline);
}
.auth__oauth-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}
.auth__oauth-grid--1 {
  grid-template-columns: 1fr;
}
.auth__oauth-grid--2 {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}
.auth__oauth-btn {
  height: 44px;
  padding: 0 10px;
  border-radius: 999px;
  border: 1px solid var(--hairline);
  background: var(--panel);
  color: var(--text);
  font-size: 0.82rem;
  font-weight: 600;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  white-space: nowrap;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
  transition: background-color 0.16s, border-color 0.16s, transform 0.16s, box-shadow 0.16s;
}
.auth__oauth-btn:hover:not(:disabled) {
  background: var(--panel2);
  border-color: var(--border-strong);
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(15, 23, 42, 0.06);
}
.auth__oauth-btn:disabled {
  opacity: 0.58;
  cursor: not-allowed;
}
.auth__oauth-ico {
  width: 17px;
  height: 17px;
  flex-shrink: 0;
}

@media (max-width: 560px) {
  .auth { padding: calc(var(--nav-h) + 28px) 18px calc(56px + env(safe-area-inset-bottom)); }
  .auth__oauth-grid { gap: 8px; }
  .auth__oauth-btn { font-size: 0.78rem; padding: 0 8px; }
}
@media (prefers-reduced-motion: reduce) {
  .auth__submit, .auth__oauth-btn { transition: none; }
}
</style>
