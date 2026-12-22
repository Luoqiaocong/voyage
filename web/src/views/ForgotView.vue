<script setup lang="ts">
/**
 * ForgotView · 找回密码（与 LoginView 统一极简纯白画布 + 胶囊表单风格）
 *
 * 流程严格两步，不混排：
 *   步骤 1 · 验证邮箱   → 邮箱 + 6 位验证码 + 获取验证码（60s 倒计时）
 *   步骤 2 · 设置新密码 → 新密码 + 确认新密码
 */
import { computed, onUnmounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { resetPassword, resetToken, sendCode } from '@/api/user'
import { useUiStore } from '@/stores/ui'
import AppNavbar from '@/components/AppNavbar.vue'
import AppFooter from '@/components/AppFooter.vue'
import TravelIcon from '@/components/TravelIcon.vue'
import { AUTH_COPY } from '@/constants/copy'
import { getPasswordRules, passwordWeakReason } from '@/utils/passwordRule'

const router = useRouter()
const ui = useUiStore()

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

const step = ref<1 | 2>(1)
const loading = ref(false)
const showPwd = ref(false)

const form = reactive({
  email: '',
  code: '',
  token: '',
  password: '',
  confirm: ''
})

const errors = reactive<Record<string, string>>({})

function clearError(key: string) {
  delete errors[key]
}

/* ---------------- 验证码倒计时 ---------------- */
const countdown = ref(0)
let timer: number | null = null

function stopTimer() {
  if (timer !== null) {
    clearInterval(timer)
    timer = null
  }
}

function startCountdown() {
  countdown.value = 60
  stopTimer()
  timer = window.setInterval(() => {
    countdown.value -= 1
    if (countdown.value <= 0) stopTimer()
  }, 1000)
}

onUnmounted(stopTimer)

const codeButtonText = computed(() =>
  countdown.value > 0 ? `${countdown.value}s` : '获取验证码'
)

/* ---------------- 步骤 1：发送与校验验证码 ---------------- */
async function handleSendCode() {
  const email = form.email.trim()
  if (!EMAIL_RE.test(email)) {
    errors.email = AUTH_COPY.emailInvalid
    return
  }
  clearError('email')
  try {
    await sendCode(email)
    ui.toast(AUTH_COPY.codeSent, 'success')
    startCountdown()
  } catch (e: any) {
    errors.email = e?.message ?? '验证码发送失败，稍后重试'
  }
}

async function handleVerify() {
  Object.keys(errors).forEach((k) => delete errors[k])

  const email = form.email.trim()
  if (!email) {
    errors.email = AUTH_COPY.emailRequired
    return
  }
  if (!EMAIL_RE.test(email)) {
    errors.email = AUTH_COPY.emailInvalid
    return
  }
  if (!form.code.trim()) {
    errors.code = AUTH_COPY.codeRequired
    return
  }

  loading.value = true
  try {
    const res = await resetToken(email, form.code.trim())
    form.token = res.token
    step.value = 2
  } catch (e: any) {
    errors.code = e?.message ?? '验证码校验失败，请检查后重试'
  } finally {
    loading.value = false
  }
}

/* ---------------- 步骤 2：设置新密码 ---------------- */
async function handleReset() {
  Object.keys(errors).forEach((k) => delete errors[k])

  const pwdReason = passwordWeakReason(form.password)
  if (pwdReason) {
    errors.password = pwdReason
    return
  }
  if (form.password !== form.confirm) {
    errors.confirm = AUTH_COPY.passwordMismatch
    return
  }

  loading.value = true
  try {
    await resetPassword(form.password, form.token)
    ui.toast(AUTH_COPY.resetSuccess, 'success')
    router.replace('/login')
  } catch (e: any) {
    errors.form = e?.message ?? '重置失败，稍后重试'
  } finally {
    loading.value = false
  }
}

function backToStep1() {
  form.token = ''
  form.code = ''
  Object.keys(errors).forEach((k) => delete errors[k])
  step.value = 1
}

const pwdRules = computed(() => getPasswordRules(form.password))
const pwdStrength = computed(() => {
  const v = form.password
  if (!v) return { score: 0, label: '' }
  let score = 0
  if (v.length >= 8) score++
  if (v.length >= 12) score++
  const kinds = [/[a-z]/, /[A-Z]/, /\d/, /[^A-Za-z0-9]/].filter((r) => r.test(v)).length
  if (kinds >= 2) score++
  if (kinds >= 3) score++
  if (/^(.)\1+$/.test(v) || /^(?:0123|1234|abcd|qwer|password|admin)/i.test(v)) {
    score = Math.min(score, 1)
  }
  return { score: Math.min(score, 4), label: ['太弱', '偏弱', '一般', '较强', '很强'][Math.min(score, 4)] }
})

const pwdMismatch = computed(
  () => form.confirm.length > 0 && form.password !== form.confirm
)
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

        <h1 class="auth__title">{{ step === 1 ? '找回密码' : '设置新密码' }}</h1>
        <p class="auth__sub">
          {{ step === 1 ? '验证注册邮箱后，即可重新设置密码。' : '请设置至少 8 位的新密码，需包含大小写字母与数字。' }}
        </p>

        <!-- 极简两步指示 -->
        <ol class="steps" aria-label="重置密码步骤">
          <li
            class="steps__item"
            :class="{ 'steps__item--on': step === 1, 'steps__item--done': step === 2 }"
          >
            <span class="steps__no">
              <TravelIcon v-if="step === 2" name="check" :size="11" />
              <template v-else>1</template>
            </span>
            <span>验证邮箱</span>
          </li>
          <li class="steps__line" :class="{ 'steps__line--done': step === 2 }" aria-hidden="true"></li>
          <li class="steps__item" :class="{ 'steps__item--on': step === 2 }">
            <span class="steps__no">2</span>
            <span>设置新密码</span>
          </li>
        </ol>

        <!-- ==================== 步骤 1 ==================== -->
        <form v-if="step === 1" class="auth__form" novalidate @submit.prevent="handleVerify">
          <div class="auth__field">
            <input
              id="fg-email"
              v-model="form.email"
              class="auth__pill"
              :class="{ 'auth__pill--bad': errors.email }"
              type="email"
              autocomplete="email"
              placeholder="请输入注册邮箱"
              aria-label="注册邮箱"
              @input="clearError('email')"
            />
            <p v-if="errors.email" class="auth__err">{{ errors.email }}</p>
          </div>

          <div class="auth__field">
            <div class="auth__code-row">
              <input
                id="fg-code"
                v-model="form.code"
                class="auth__pill"
                :class="{ 'auth__pill--bad': errors.code }"
                maxlength="6"
                inputmode="numeric"
                autocomplete="one-time-code"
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
                {{ codeButtonText }}
              </button>
            </div>
            <p v-if="errors.code" class="auth__err">{{ errors.code }}</p>
          </div>

          <p v-if="errors.form" class="auth__err auth__err--box" role="alert">{{ errors.form }}</p>

          <button class="auth__submit" type="submit" :disabled="loading">
            {{ loading ? '验证中…' : '下一步' }}
          </button>

          <div class="auth__foot">
            <RouterLink to="/login" class="auth__link">返回登录</RouterLink>
          </div>
        </form>

        <!-- ==================== 步骤 2 ==================== -->
        <form v-else class="auth__form" novalidate @submit.prevent="handleReset">
          <div class="auth__field">
            <div class="auth__pill-wrap">
              <input
                id="fg-pwd"
                v-model="form.password"
                class="auth__pill auth__pill--pwd"
                :class="{ 'auth__pill--bad': errors.password }"
                :type="showPwd ? 'text' : 'password'"
                autocomplete="new-password"
                placeholder="设置新密码（至少 8 位，含大小写字母与数字）"
                aria-label="新密码"
                @input="clearError('password')"
              />
              <button
                class="auth__eye"
                type="button"
                :aria-label="showPwd ? '隐藏密码' : '显示密码'"
                @click="showPwd = !showPwd"
              >
                <TravelIcon :name="showPwd ? 'eye-off' : 'eye'" :size="16" />
              </button>
            </div>
            <ul class="auth__rules" aria-label="新密码要求">
              <li v-for="r in pwdRules" :key="r.key" :class="{ 'is-ok': r.ok }">
                <span aria-hidden="true">{{ r.ok ? '✓' : '·' }}</span>
                {{ r.label }}
              </li>
            </ul>
            <div v-if="form.password" class="auth__meter" aria-live="polite">
              <span class="auth__meter-track">
                <span
                  class="auth__meter-fill"
                  :class="`lv-${pwdStrength.score}`"
                  :style="{ width: `${pwdStrength.score * 25}%` }"
                ></span>
              </span>
              <span class="auth__meter-txt">强度：{{ pwdStrength.label }}</span>
            </div>
            <p v-if="errors.password" class="auth__err">{{ errors.password }}</p>
          </div>

          <div class="auth__field">
            <input
              id="fg-confirm"
              v-model="form.confirm"
              class="auth__pill"
              :class="{ 'auth__pill--bad': errors.confirm || pwdMismatch }"
              :type="showPwd ? 'text' : 'password'"
              autocomplete="new-password"
              placeholder="再次输入新密码"
              aria-label="确认新密码"
              @input="clearError('confirm')"
            />
            <p v-if="errors.confirm || pwdMismatch" class="auth__err">
              {{ errors.confirm || AUTH_COPY.passwordMismatch }}
            </p>
          </div>

          <p v-if="errors.form" class="auth__err auth__err--box" role="alert">{{ errors.form }}</p>

          <button class="auth__submit" type="submit" :disabled="loading">
            {{ loading ? '提交中…' : '完成并登录' }}
          </button>

          <div class="auth__links">
            <button class="auth__link" type="button" @click="backToStep1">换个邮箱</button>
            <RouterLink to="/login" class="auth__link">返回登录</RouterLink>
          </div>
        </form>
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

/* ---------- 步骤指示 ---------- */
.steps {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  list-style: none;
  margin: 24px 0 0;
  padding: 0 4px;
}
.steps__item {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 0.8rem;
  color: var(--text3);
  white-space: nowrap;
}
.steps__no {
  width: 22px;
  height: 22px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  font-family: var(--mono);
  font-size: 0.7rem;
  font-weight: 700;
  background: var(--panel2);
  border: 1px solid var(--hairline);
  color: var(--text3);
  flex-shrink: 0;
  transition: background-color 0.2s, border-color 0.2s, color 0.2s;
}
.steps__line {
  flex: 1;
  height: 1px;
  background: var(--hairline);
  transition: background-color 0.2s;
}
.steps__line--done { background: var(--primary); }
.steps__item--on { color: var(--text); font-weight: 600; }
.steps__item--on .steps__no {
  background: var(--primary);
  border-color: var(--primary);
  color: #fff;
}
.steps__item--done { color: var(--prim); }
.steps__item--done .steps__no {
  background: var(--primary-soft);
  border-color: transparent;
  color: var(--prim);
}

/* ---------- 胶囊表单（与 LoginView 统一） ---------- */
.auth__form {
  width: 100%;
  margin-top: 26px;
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
.auth__pill::placeholder { color: var(--text3); }
.auth__pill:focus {
  background: var(--panel);
  border-color: var(--prim);
  box-shadow: 0 0 0 3px var(--primary-soft);
}
.auth__pill--pwd { padding-right: 46px; }
.auth__pill--bad { border-color: var(--danger); }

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
.auth__eye:hover { color: var(--text); background: var(--hairline); }

.auth__code-row { display: flex; gap: 10px; }
.auth__code-row .auth__pill { flex: 1; min-width: 0; }
.auth__code-btn {
  flex-shrink: 0;
  height: 48px;
  min-width: 104px;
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
.auth__meter-txt { font-size: 0.74rem; color: var(--text3); white-space: nowrap; }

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
  opacity: 0.62;
  cursor: not-allowed;
  box-shadow: none;
}

.auth__foot {
  display: flex;
  justify-content: center;
  margin-top: 4px;
}
.auth__links {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 4px 4px 0;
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

@media (max-width: 480px) {
  .auth { padding: calc(var(--nav-h) + 28px) 18px calc(56px + env(safe-area-inset-bottom)); }
  .auth__code-row { flex-direction: column; }
  .auth__code-btn { width: 100%; }
}
</style>
