<script setup lang="ts">
/**
 * 密钥与 AI 配置中心（Shadcn Admin / Linear 风格）：
 * 1. AI 服务总开关 + 「作者没 Token 啦」自定义调侃公告
 * 2. AI 模型供应商池（内置 DeepSeek / OpenCode，支持任意 OpenAI 兼容协议 + 可选额外 Header/Body 字段 + 连通测试）
 * 3. 第三方集成密钥全量托管（高德 Web 服务 / LINUX DO / GitHub / Google / Relay / Resend SMTP）
 */
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'
import TravelIcon from '@/components/TravelIcon.vue'
import {
  activateLlmProvider,
  createLlmProvider,
  deleteLlmProvider,
  getKeysOverview,
  testLlmProvider,
  updateAiStatus,
  updateIntegrations,
  updateLlmProvider,
  type AdminAiStatus,
  type IntegrationFieldItem,
  type LlmProtocol,
  type LlmProviderItem,
  type ProviderTestResult
} from '@/api/admin'
import { useUiStore } from '@/stores/ui'

const ui = useUiStore()

const loading = ref(true)
const canWrite = ref(false)
const activeTab = ref<'llm' | 'integrations'>('llm')
const aiStatus = ref<AdminAiStatus | null>(null)
const providers = ref<LlmProviderItem[]>([])
const integrations = ref<IntegrationFieldItem[]>([])

/* ==================== 没 Token 公告表单 ==================== */
const noticeDraft = ref('')
const savingStatus = ref(false)

const HUMOR_PRESETS = [
  {
    label: '🫠 钱包见底没 Token',
    text: '🫠 作者钱包见底、暂时没 Token 啦～等作者搬砖充完值再来陪你规划！你之前保存的行程、高德路书地图、分享与导出全都照常可用哦 🗺️✨'
  },
  {
    label: '🚧 搬砖续费中',
    text: '🚧 作者正在火速搬砖给 AI 续费加油中，对话功能短暂打烊～历史会话和已保存的行程都能照常查看和导出！'
  },
  {
    label: '☕ AI 摸鱼歇脚中',
    text: '☕ AI 顾问暂时喝咖啡歇脚去啦（顺便等作者补点 Token），你依然可以随时浏览自己的行程、路书地图与分享链接～'
  }
]

/* ==================== 供应商抽屉表单 ==================== */
const drawerOpen = ref(false)
const editingId = ref<number | null>(null)
const savingProvider = ref(false)
const showExtraFields = ref(false)

const form = reactive({
  name: '',
  protocol: 'openai_compatible' as LlmProtocol,
  base_url: '',
  api_key: '',
  clear_api_key: false,
  default_model: '',
  extra_models: '',
  extra_headers_json: '',
  extra_body_json: '',
  disable_reasoning: false,
  is_enabled: true,
  activate: false,
  note: ''
})

const PROVIDER_PRESETS: {
  label: string
  name: string
  protocol: LlmProtocol
  base_url: string
  default_model: string
  extra_models: string
  extra_headers_json?: string
  note: string
}[] = [
  {
    label: 'DeepSeek 官方',
    name: 'DeepSeek 官方',
    protocol: 'deepseek',
    base_url: 'https://api.deepseek.com',
    default_model: 'deepseek-chat',
    extra_models: 'deepseek-chat,deepseek-reasoner',
    note: 'DeepSeek 官方 OpenAI 兼容端点'
  },
  {
    label: 'OpenCode Go',
    name: 'OpenCode Go',
    protocol: 'opencode',
    base_url: 'https://opencode.ai/zen/go/v1',
    default_model: 'deepseek-v4.1-flash',
    extra_models: 'deepseek-v4.1-flash,deepseek-v4-flash,deepseek-flash',
    note: 'OpenCode 网关（自动附带 x-opencode-session 会话头）'
  },
  {
    label: '硅基流动',
    name: 'SiliconFlow 硅基流动',
    protocol: 'openai_compatible',
    base_url: 'https://api.siliconflow.cn/v1',
    default_model: 'deepseek-ai/DeepSeek-V3',
    extra_models: 'deepseek-ai/DeepSeek-V3,Qwen/Qwen2.5-72B-Instruct',
    note: '国内高速 OpenAI 兼容聚合'
  },
  {
    label: 'OpenRouter',
    name: 'OpenRouter',
    protocol: 'openai_compatible',
    base_url: 'https://openrouter.ai/api/v1',
    default_model: 'deepseek/deepseek-chat-v3-0324',
    extra_models: 'deepseek/deepseek-chat-v3-0324,openai/gpt-4o-mini',
    extra_headers_json: '{"HTTP-Referer": "https://v.hiseven.cn", "X-Title": "Voyage AI"}',
    note: '海外多模型路由（附带 Referer / Title 请求头）'
  },
  {
    label: '自定义兼容',
    name: '',
    protocol: 'openai_compatible',
    base_url: '',
    default_model: '',
    extra_models: '',
    note: ''
  }
]

const testingMap = ref<Record<number, boolean>>({})
const testResults = ref<Record<number, ProviderTestResult>>({})
const busyProviderId = ref<number | null>(null)

/* ==================== 第三方集成密钥表单 ==================== */
const integrationDrafts = reactive<Record<string, string>>({})
const savingGroup = ref<string | null>(null)

const INTEGRATION_GROUPS: { id: string; title: string; emoji: string; desc: string }[] = [
  { id: 'amap', title: '高德地图 Web 服务', emoji: '🗺️', desc: '用于后端 POI 坐标与景点实景图补齐，保存后即时生效' },
  { id: 'oauth_linuxdo', title: 'LINUX DO Connect', emoji: '🔐', desc: '社区 OAuth 2.0 一键登录凭据' },
  { id: 'oauth_github', title: 'GitHub OAuth', emoji: '🐙', desc: 'GitHub OAuth App 登录凭据' },
  { id: 'oauth_google', title: 'Google OAuth', emoji: '🔵', desc: 'Google OAuth 2.0 登录凭据' },
  { id: 'oauth_relay', title: 'OAuth 验票中转 Relay', emoji: '🌐', desc: '国内服务器访问海外 OAuth 接口的可选白名单中转' },
  { id: 'mail', title: '邮件发送（Resend / SMTP）', emoji: '📧', desc: '邮箱注册与找回密码验证码发送配置' }
]

const groupedIntegrations = computed(() =>
  INTEGRATION_GROUPS.map((g) => ({
    ...g,
    fields: integrations.value.filter((f) => f.group === g.id)
  })).filter((g) => g.fields.length > 0)
)

const quickModels = computed(() =>
  form.extra_models
    .split(/[\n,，]+/)
    .map((s) => s.trim())
    .filter(Boolean)
)

const PROTOCOL_LABEL: Record<string, string> = {
  opencode: 'OpenCode',
  deepseek: 'DeepSeek',
  openai_compatible: 'OpenAI 兼容'
}

const SOURCE_LABEL: Record<string, string> = {
  db: '后台加密托管',
  env: '环境变量兜底',
  cleared: '已清空',
  empty: '未配置'
}

function notifyLayoutRefresh() {
  window.dispatchEvent(new Event('voyage:ai-status-updated'))
}

function syncIntegrationDrafts(items: IntegrationFieldItem[]) {
  for (const item of items) {
    // 敏感项输入框始终初始化为空串，留空提交即保留原密文
    integrationDrafts[item.key] = item.is_secret ? '' : item.plain_value
  }
}

async function loadAll() {
  loading.value = true
  try {
    const data = await getKeysOverview()
    canWrite.value = data.can_write
    aiStatus.value = data.ai_status
    noticeDraft.value = data.ai_status.message || data.ai_status.default_message
    providers.value = data.providers
    integrations.value = data.integrations
    syncIntegrationDrafts(data.integrations)
  } catch (e: any) {
    ui.toast(e?.message ?? '加载密钥配置失败', 'error')
  } finally {
    loading.value = false
  }
}

/* ==================== AI 暂停开关 & 公告 ==================== */
async function toggleAiPaused() {
  if (!canWrite.value || !aiStatus.value || savingStatus.value) return
  savingStatus.value = true
  try {
    const nextPaused = !aiStatus.value.paused
    const st = await updateAiStatus({ paused: nextPaused, message: noticeDraft.value })
    aiStatus.value = st
    noticeDraft.value = st.message || st.default_message
    notifyLayoutRefresh()
    ui.toast(nextPaused ? '已开启「没 Token 暂停公告」模式' : '已恢复 AI 对话服务', 'success')
  } catch (e: any) {
    ui.toast(e?.message ?? '更新 AI 服务状态失败', 'error')
  } finally {
    savingStatus.value = false
  }
}

async function saveNoticeOnly() {
  if (!canWrite.value || savingStatus.value) return
  savingStatus.value = true
  try {
    const st = await updateAiStatus({ message: noticeDraft.value })
    aiStatus.value = st
    noticeDraft.value = st.message || st.default_message
    notifyLayoutRefresh()
    ui.toast('调侃公告文案已保存', 'success')
  } catch (e: any) {
    ui.toast(e?.message ?? '保存公告失败', 'error')
  } finally {
    savingStatus.value = false
  }
}

/* ==================== 供应商抽屉与操作 ==================== */
function openCreateDrawer() {
  editingId.value = null
  form.name = ''
  form.protocol = 'openai_compatible'
  form.base_url = ''
  form.api_key = ''
  form.clear_api_key = false
  form.default_model = ''
  form.extra_models = ''
  form.extra_headers_json = ''
  form.extra_body_json = ''
  form.disable_reasoning = false
  form.is_enabled = true
  form.activate = false
  form.note = ''
  showExtraFields.value = false
  drawerOpen.value = true
}

function openEditDrawer(p: LlmProviderItem) {
  editingId.value = p.id
  form.name = p.name
  form.protocol = p.protocol
  form.base_url = p.base_url
  form.api_key = ''
  form.clear_api_key = false
  form.default_model = p.default_model
  form.extra_models = p.extra_models
  form.extra_headers_json = p.extra_headers_json
  form.extra_body_json = p.extra_body_json
  form.disable_reasoning = p.disable_reasoning
  form.is_enabled = p.is_enabled
  form.activate = false
  form.note = p.note
  showExtraFields.value = p.has_extra_fields
  drawerOpen.value = true
}

function applyPreset(preset: (typeof PROVIDER_PRESETS)[number]) {
  form.name = preset.name
  form.protocol = preset.protocol
  form.base_url = preset.base_url
  form.default_model = preset.default_model
  form.extra_models = preset.extra_models
  form.note = preset.note
  form.extra_headers_json = preset.extra_headers_json ?? ''
  form.extra_body_json = ''
  showExtraFields.value = Boolean(preset.extra_headers_json)
}

async function submitProvider() {
  if (!canWrite.value || savingProvider.value) return
  if (!form.name.trim() || !form.base_url.trim() || !form.default_model.trim()) {
    ui.toast('请填完整名称、Base URL 与默认模型', 'error')
    return
  }
  savingProvider.value = true
  try {
    const extraHeaders = showExtraFields.value ? form.extra_headers_json.trim() : ''
    const extraBody = showExtraFields.value ? form.extra_body_json.trim() : ''

    if (editingId.value === null) {
      await createLlmProvider({
        name: form.name.trim(),
        protocol: form.protocol,
        base_url: form.base_url.trim(),
        api_key: form.api_key.trim(),
        default_model: form.default_model.trim(),
        extra_models: form.extra_models.trim(),
        extra_headers_json: extraHeaders,
        extra_body_json: extraBody,
        disable_reasoning: form.disable_reasoning,
        is_enabled: form.is_enabled,
        activate: form.activate,
        note: form.note.trim()
      })
      ui.toast('供应商已新增', 'success')
    } else {
      await updateLlmProvider(editingId.value, {
        name: form.name.trim(),
        protocol: form.protocol,
        base_url: form.base_url.trim(),
        api_key: form.api_key.trim() ? form.api_key.trim() : null,
        clear_api_key: form.clear_api_key,
        default_model: form.default_model.trim(),
        extra_models: form.extra_models.trim(),
        extra_headers_json: extraHeaders,
        extra_body_json: extraBody,
        disable_reasoning: form.disable_reasoning,
        is_enabled: form.is_enabled,
        note: form.note.trim()
      })
      ui.toast('供应商配置已更新并热加载生效', 'success')
    }
    drawerOpen.value = false
    await loadAll()
    notifyLayoutRefresh()
  } catch (e: any) {
    ui.toast(e?.message ?? '保存供应商失败', 'error')
  } finally {
    savingProvider.value = false
  }
}

async function handleActivate(p: LlmProviderItem) {
  if (!canWrite.value || busyProviderId.value) return
  busyProviderId.value = p.id
  try {
    await activateLlmProvider(p.id)
    ui.toast(`已切换至「${p.name}」并立即生效`, 'success')
    await loadAll()
    notifyLayoutRefresh()
  } catch (e: any) {
    ui.toast(e?.message ?? '切换供应商失败', 'error')
  } finally {
    busyProviderId.value = null
  }
}

async function handleToggleEnabled(p: LlmProviderItem) {
  if (!canWrite.value || busyProviderId.value) return
  busyProviderId.value = p.id
  try {
    await updateLlmProvider(p.id, { is_enabled: !p.is_enabled })
    ui.toast(p.is_enabled ? `已停用「${p.name}」` : `已启用「${p.name}」`, 'success')
    await loadAll()
    notifyLayoutRefresh()
  } catch (e: any) {
    ui.toast(e?.message ?? '更新启停状态失败', 'error')
  } finally {
    busyProviderId.value = null
  }
}

async function handleDelete(p: LlmProviderItem) {
  if (!canWrite.value || p.is_builtin || busyProviderId.value) return
  if (!window.confirm(`确定删除自定义供应商「${p.name}」吗？该操作不可撤销。`)) return
  busyProviderId.value = p.id
  try {
    await deleteLlmProvider(p.id)
    ui.toast(`已删除「${p.name}」`, 'success')
    await loadAll()
    notifyLayoutRefresh()
  } catch (e: any) {
    ui.toast(e?.message ?? '删除失败', 'error')
  } finally {
    busyProviderId.value = null
  }
}

async function handleTest(p: LlmProviderItem) {
  if (!canWrite.value || testingMap.value[p.id]) return
  testingMap.value = { ...testingMap.value, [p.id]: true }
  try {
    const res = await testLlmProvider(p.id)
    testResults.value = { ...testResults.value, [p.id]: res }
    if (res.ok) {
      ui.toast(`「${p.name}」连通成功（${res.latency_ms}ms）`, 'success')
    } else {
      ui.toast(`「${p.name}」测试失败：${res.error || '请检查配置'}`, 'error')
    }
  } catch (e: any) {
    ui.toast(e?.message ?? '测试请求异常', 'error')
  } finally {
    testingMap.value = { ...testingMap.value, [p.id]: false }
  }
}

/* ==================== 第三方集成密钥保存与清除 ==================== */
async function saveIntegrationGroup(groupId: string, fields: IntegrationFieldItem[]) {
  if (!canWrite.value || savingGroup.value) return
  savingGroup.value = groupId
  try {
    const values: Record<string, string> = {}
    for (const f of fields) {
      const val = (integrationDrafts[f.key] ?? '').trim()
      if (f.is_secret && !val) continue
      values[f.key] = val
    }
    const res = await updateIntegrations({ values })
    integrations.value = res.integrations
    syncIntegrationDrafts(res.integrations)
    ui.toast('本组集成密钥已加密保存并即时生效', 'success')
  } catch (e: any) {
    ui.toast(e?.message ?? '保存集成密钥失败', 'error')
  } finally {
    savingGroup.value = null
  }
}

async function clearIntegrationKey(field: IntegrationFieldItem) {
  if (!canWrite.value || savingGroup.value) return
  if (!window.confirm(`确定清除「${field.label}」的后台覆盖并回退到环境变量默认吗？`)) return
  savingGroup.value = field.group
  try {
    const res = await updateIntegrations({ clear_keys: [field.key] })
    integrations.value = res.integrations
    syncIntegrationDrafts(res.integrations)
    ui.toast(`已恢复「${field.label}」为环境变量默认`, 'success')
  } catch (e: any) {
    ui.toast(e?.message ?? '清除失败', 'error')
  } finally {
    savingGroup.value = null
  }
}

function onEsc(e: KeyboardEvent) {
  if (e.key === 'Escape' && drawerOpen.value) drawerOpen.value = false
}

onMounted(() => {
  window.addEventListener('keydown', onEsc)
  void loadAll()
})
onUnmounted(() => {
  window.removeEventListener('keydown', onEsc)
})
</script>

<template>
  <div class="keys-page">
    <p v-if="loading" class="keys-loading">正在加载密钥与 AI 通道配置…</p>

    <template v-else>
      <!-- 权限提示（普通管理员只读） -->
      <div v-if="!canWrite" class="keys-readonly" role="status">
        <TravelIcon name="shield" :size="15" />
        <span>当前为只读管理员，仅可查看脱敏后的配置状态；新增、编辑、切换密钥需要超级管理员权限。</span>
      </div>

      <!-- ==================== 1. AI 服务总开关 & 没 Token 公告卡片 ==================== -->
      <section v-if="aiStatus" class="kcard status-card" :class="{ 'is-paused': !aiStatus.available }">
        <div class="status-card__top">
          <div class="status-card__info">
            <div class="status-card__badges">
              <span class="sbadge" :class="aiStatus.available ? 'sbadge--ok' : 'sbadge--warn'">
                <span class="sbadge__dot" aria-hidden="true"></span>
                <template v-if="aiStatus.available">AI 对话在线运行中</template>
                <template v-else-if="aiStatus.paused">已手动开启「没 Token 暂停公告」</template>
                <template v-else>暂无可用 AI 密钥（自动展示没 Token 提示）</template>
              </span>
              <span v-if="aiStatus.active_provider_name" class="sbadge sbadge--muted">
                主通道：{{ aiStatus.active_provider_name }}
                <code v-if="aiStatus.active_model">{{ aiStatus.active_model }}</code>
              </span>
            </div>
            <p class="status-card__hint">
              手头暂时没 Token 或预算紧张时，可一键开启暂停模式：对话页会幽默提示「作者暂时没 Token 啦」，用户的历史对话、已保存行程、高德路书地图、分享与导出均照常可用。
            </p>
          </div>

          <button
            v-if="canWrite"
            type="button"
            class="kbtn"
            :class="aiStatus.paused ? 'kbtn--primary' : 'kbtn--warn'"
            :disabled="savingStatus"
            @click="toggleAiPaused"
          >
            {{ aiStatus.paused ? '恢复 AI 对话服务' : '开启「没 Token」暂停模式' }}
          </button>
        </div>

        <div class="notice-box">
          <div class="notice-box__head">
            <label for="ai-paused-msg" class="notice-box__label">对话页调侃公告文案（暂停或无可用 Key 时自动展示）</label>
            <div v-if="canWrite" class="notice-box__presets">
              <button
                v-for="p in HUMOR_PRESETS"
                :key="p.label"
                type="button"
                class="kchip"
                @click="noticeDraft = p.text"
              >{{ p.label }}</button>
            </div>
          </div>
          <div class="notice-box__row">
            <textarea
              id="ai-paused-msg"
              v-model="noticeDraft"
              class="kinput kinput--area"
              rows="2"
              maxlength="500"
              :disabled="!canWrite"
              placeholder="输入想在对话页调侃给用户看的提示语…"
            ></textarea>
            <button
              v-if="canWrite"
              type="button"
              class="kbtn kbtn--outline"
              :disabled="savingStatus"
              @click="saveNoticeOnly"
            >
              {{ savingStatus ? '保存中…' : '保存文案' }}
            </button>
          </div>
        </div>
      </section>

      <!-- ==================== 2. 分段标签页 ==================== -->
      <div class="ktabs" role="tablist" aria-label="密钥分类">
        <button
          type="button"
          class="ktabs__btn"
          :class="{ 'is-active': activeTab === 'llm' }"
          @click="activeTab = 'llm'"
        >
          <span>AI 模型供应商</span>
          <span class="ktabs__count">{{ providers.length }}</span>
        </button>
        <button
          type="button"
          class="ktabs__btn"
          :class="{ 'is-active': activeTab === 'integrations' }"
          @click="activeTab = 'integrations'"
        >
          <span>第三方集成密钥</span>
          <span class="ktabs__count">{{ groupedIntegrations.length }}</span>
        </button>
      </div>

      <!-- ==================== TAB 1: AI 模型供应商池 ==================== -->
      <section v-if="activeTab === 'llm'" class="tab-panel">
        <div class="sec-head">
          <div>
            <h2 class="sec-head__title">AI 对话供应商密钥池</h2>
            <p class="sec-head__sub">
              默认内置 DeepSeek 与 OpenCode，可自由新增任意兼容 OpenAI Chat Completions 协议的供应商；修改或切换后热加载生效，无需重启容器。
            </p>
          </div>
          <button
            v-if="canWrite"
            type="button"
            class="kbtn kbtn--primary"
            @click="openCreateDrawer"
          >
            <TravelIcon name="plus" :size="14" />
            <span>新增 AI 供应商</span>
          </button>
        </div>

        <div class="prov-grid">
          <article
            v-for="p in providers"
            :key="p.id"
            class="kcard prov-card"
            :class="{ 'is-active': p.is_active, 'is-disabled': !p.is_enabled }"
          >
            <div class="prov-card__head">
              <div class="prov-card__title-row">
                <h3 class="prov-card__name">{{ p.name }}</h3>
                <span class="ptag">{{ PROTOCOL_LABEL[p.protocol] || p.protocol }}</span>
                <span v-if="p.is_builtin" class="ptag ptag--muted">内置</span>
                <span v-if="p.has_extra_fields" class="ptag ptag--info">含额外字段</span>
              </div>
              <span v-if="p.is_active" class="sbadge sbadge--ok">
                <span class="sbadge__dot" aria-hidden="true"></span>当前生效
              </span>
              <span v-else-if="!p.is_enabled" class="sbadge sbadge--muted">已停用</span>
            </div>

            <dl class="prov-meta">
              <div class="prov-meta__row">
                <dt>接口地址</dt>
                <dd class="mono" :title="p.base_url">{{ p.base_url || '—' }}</dd>
              </div>
              <div class="prov-meta__row">
                <dt>默认模型</dt>
                <dd class="mono">{{ p.default_model || '—' }}</dd>
              </div>
              <div class="prov-meta__row">
                <dt>API Key</dt>
                <dd>
                  <code v-if="p.has_api_key" class="key-mask">{{ p.api_key_masked }}</code>
                  <span v-else class="key-empty">尚未填写</span>
                </dd>
              </div>
            </dl>

            <p v-if="p.note" class="prov-note">{{ p.note }}</p>

            <!-- 连通测试结果反馈 -->
            <div
              v-if="testResults[p.id]"
              class="probe-res"
              :class="testResults[p.id].ok ? 'is-ok' : 'is-err'"
            >
              <template v-if="testResults[p.id].ok">
                ✓ 连通正常 · {{ testResults[p.id].latency_ms }}ms · 模型 {{ testResults[p.id].model }}
              </template>
              <template v-else>
                ✕ {{ testResults[p.id].error }}
              </template>
            </div>

            <div v-if="canWrite" class="prov-actions">
              <button
                v-if="!p.is_active"
                type="button"
                class="kbtn kbtn--primary kbtn--sm"
                :disabled="!p.is_enabled || !p.has_api_key || busyProviderId === p.id"
                :title="!p.has_api_key ? '请先编辑并填写 API Key' : !p.is_enabled ? '请先启用该供应商' : '切换为全站当前主用通道'"
                @click="handleActivate(p)"
              >
                设为当前使用
              </button>
              <button
                type="button"
                class="kbtn kbtn--outline kbtn--sm"
                :disabled="!p.has_api_key || testingMap[p.id]"
                @click="handleTest(p)"
              >
                {{ testingMap[p.id] ? '测试中…' : '测试连通' }}
              </button>
              <button
                type="button"
                class="kbtn kbtn--outline kbtn--sm"
                @click="openEditDrawer(p)"
              >
                编辑
              </button>
              <button
                type="button"
                class="kbtn kbtn--ghost kbtn--sm"
                :disabled="busyProviderId === p.id"
                @click="handleToggleEnabled(p)"
              >
                {{ p.is_enabled ? '停用' : '启用' }}
              </button>
              <button
                v-if="!p.is_builtin"
                type="button"
                class="kbtn kbtn--danger kbtn--sm"
                :disabled="busyProviderId === p.id"
                @click="handleDelete(p)"
              >
                删除
              </button>
            </div>
          </article>
        </div>
      </section>

      <!-- ==================== TAB 2: 第三方集成密钥 ==================== -->
      <section v-else class="tab-panel">
        <div class="sec-head">
          <div>
            <h2 class="sec-head__title">第三方服务密钥全量托管</h2>
            <p class="sec-head__sub">
              敏感密钥均经 Fernet 对称加密存入数据库并即时热生效；未在后台设置的项自动回退服务器 `.env` 环境变量。编辑普通字段时，敏感输入框留空即可保留原密钥。
            </p>
          </div>
        </div>

        <div class="int-grid">
          <section v-for="grp in groupedIntegrations" :key="grp.id" class="kcard int-card">
            <header class="int-card__head">
              <div>
                <h3 class="int-card__title">
                  <span aria-hidden="true">{{ grp.emoji }}</span>
                  {{ grp.title }}
                </h3>
                <p class="int-card__desc">{{ grp.desc }}</p>
              </div>
              <button
                v-if="canWrite"
                type="button"
                class="kbtn kbtn--primary kbtn--sm"
                :disabled="savingGroup === grp.id"
                @click="saveIntegrationGroup(grp.id, grp.fields)"
              >
                {{ savingGroup === grp.id ? '保存中…' : '保存本组' }}
              </button>
            </header>

            <div class="int-fields">
              <div v-for="f in grp.fields" :key="f.key" class="int-field">
                <div class="int-field__label-row">
                  <label :for="`int-${f.key}`" class="int-field__label">{{ f.label }}</label>
                  <div class="int-field__meta">
                    <span class="src-pill" :class="`src-pill--${f.source}`">
                      {{ SOURCE_LABEL[f.source] || f.source }}
                    </span>
                    <button
                      v-if="canWrite && f.source === 'db'"
                      type="button"
                      class="int-field__reset"
                      @click="clearIntegrationKey(f)"
                    >恢复默认</button>
                  </div>
                </div>
                <input
                  :id="`int-${f.key}`"
                  v-model="integrationDrafts[f.key]"
                  class="kinput mono"
                  :type="f.is_secret ? 'password' : 'text'"
                  autocomplete="off"
                  :disabled="!canWrite"
                  :placeholder="
                    f.is_secret && f.has_value
                      ? `当前：${f.masked_value}（留空保留原密钥）`
                      : f.placeholder
                  "
                />
                <p v-if="f.hint" class="int-field__hint">{{ f.hint }}</p>
              </div>
            </div>
          </section>
        </div>
      </section>
    </template>

    <!-- ==================== 侧滑抽屉：新增 / 编辑 AI 供应商 ==================== -->
    <div v-if="drawerOpen" class="drawer-mask" @click.self="drawerOpen = false">
      <div class="drawer" role="dialog" aria-modal="true" :aria-label="editingId === null ? '新增 AI 供应商' : '编辑 AI 供应商'">
        <header class="drawer__head">
          <div>
            <h2 class="drawer__title">{{ editingId === null ? '新增 AI 供应商' : '编辑 AI 供应商' }}</h2>
            <p class="drawer__sub">兼容 OpenAI `/chat/completions` 协议即可直接接入</p>
          </div>
          <button
            type="button"
            class="drawer__close"
            aria-label="关闭抽屉"
            @click="drawerOpen = false"
          >✕</button>
        </header>

        <form class="drawer__body" @submit.prevent="submitProvider">
          <!-- 快速模板（仅新增时展示） -->
          <div v-if="editingId === null" class="dfield">
            <span class="dfield__label">一键套用预设模板</span>
            <div class="preset-row">
              <button
                v-for="pre in PROVIDER_PRESETS"
                :key="pre.label"
                type="button"
                class="kchip"
                @click="applyPreset(pre)"
              >{{ pre.label }}</button>
            </div>
          </div>

          <div class="drow-2">
            <div class="dfield">
              <label for="prov-name" class="dfield__label">供应商名称 *</label>
              <input id="prov-name" v-model="form.name" class="kinput" type="text" required placeholder="例如 DeepSeek / 硅基流动" />
            </div>
            <div class="dfield">
              <label for="prov-protocol" class="dfield__label">协议类型</label>
              <select id="prov-protocol" v-model="form.protocol" class="kinput">
                <option value="openai_compatible">OpenAI 兼容（通用）</option>
                <option value="deepseek">DeepSeek 官方</option>
                <option value="opencode">OpenCode Go（自动带会话头）</option>
              </select>
            </div>
          </div>

          <div class="dfield">
            <label for="prov-url" class="dfield__label">接口 Base URL *</label>
            <input
              id="prov-url"
              v-model="form.base_url"
              class="kinput mono"
              type="url"
              required
              placeholder="https://api.deepseek.com 或 https://xxx/v1"
            />
          </div>

          <div class="dfield">
            <label for="prov-key" class="dfield__label">
              API Key {{ editingId === null ? '' : '（留空则保留现有加密密钥）' }}
            </label>
            <input
              id="prov-key"
              v-model="form.api_key"
              class="kinput mono"
              type="password"
              autocomplete="off"
              :disabled="form.clear_api_key"
              placeholder="sk-..."
            />
            <label v-if="editingId !== null" class="dcheck">
              <input v-model="form.clear_api_key" type="checkbox" />
              <span>清空当前已存 API Key（清空后该通道将自动取消激活）</span>
            </label>
          </div>

          <div class="dfield">
            <label for="prov-model" class="dfield__label">默认模型 ID *</label>
            <input
              id="prov-model"
              v-model="form.default_model"
              class="kinput mono"
              type="text"
              required
              placeholder="例如 deepseek-chat / deepseek-v4.1-flash"
            />
            <div v-if="quickModels.length" class="preset-row">
              <button
                v-for="m in quickModels"
                :key="m"
                type="button"
                class="kchip mono"
                @click="form.default_model = m"
              >{{ m }}</button>
            </div>
          </div>

          <div class="dfield">
            <label for="prov-extra-models" class="dfield__label">备选模型列表（逗号分隔，方便日后快切）</label>
            <input
              id="prov-extra-models"
              v-model="form.extra_models"
              class="kinput mono"
              type="text"
              placeholder="deepseek-chat,deepseek-reasoner"
            />
          </div>

          <!-- 特定供应商可选额外字段开关 -->
          <div class="extra-toggle-box">
            <label class="dcheck dcheck--strong">
              <input v-model="showExtraFields" type="checkbox" />
              <span>该供应商需要额外字段（自定义 Header 请求头 / 额外请求体参数）</span>
            </label>
            <p class="dfield__hint">
              仅 OpenCode 协议会自动附带 <code>x-opencode-session</code>；其他特殊网关（如 OpenRouter 的 <code>HTTP-Referer</code> 或部分厂商的 <code>enable_thinking</code>）勾选此处按 JSON 填写即可。
            </p>

            <div v-if="showExtraFields" class="extra-fields-body">
              <div class="dfield">
                <label for="prov-extra-headers" class="dfield__label">额外请求头 JSON（可选）</label>
                <textarea
                  id="prov-extra-headers"
                  v-model="form.extra_headers_json"
                  class="kinput kinput--area mono"
                  rows="2"
                  placeholder='{"HTTP-Referer": "https://v.hiseven.cn", "X-Title": "Voyage AI"}'
                ></textarea>
              </div>
              <div class="dfield">
                <label for="prov-extra-body" class="dfield__label">额外请求体字段 JSON（可选）</label>
                <textarea
                  id="prov-extra-body"
                  v-model="form.extra_body_json"
                  class="kinput kinput--area mono"
                  rows="2"
                  placeholder='{"enable_thinking": false}'
                ></textarea>
              </div>
            </div>
          </div>

          <div class="dfield">
            <label for="prov-note" class="dfield__label">备注（可选）</label>
            <input id="prov-note" v-model="form.note" class="kinput" type="text" placeholder="记录额度到期日或用途" />
          </div>

          <div class="dchecks-group">
            <label class="dcheck">
              <input v-model="form.disable_reasoning" type="checkbox" />
              <span>强制关闭思考模式（适合非思考模型或追求极速响应）</span>
            </label>
            <label class="dcheck">
              <input v-model="form.is_enabled" type="checkbox" />
              <span>启用该供应商</span>
            </label>
            <label v-if="editingId === null" class="dcheck">
              <input v-model="form.activate" type="checkbox" />
              <span>创建后立即设为当前生效主通道</span>
            </label>
          </div>

          <footer class="drawer__foot">
            <button type="button" class="kbtn kbtn--outline" @click="drawerOpen = false">取消</button>
            <button type="submit" class="kbtn kbtn--primary" :disabled="savingProvider">
              {{ savingProvider ? '保存中…' : editingId === null ? '确认新增' : '保存并生效' }}
            </button>
          </footer>
        </form>
      </div>
    </div>
  </div>
</template>

<style scoped>
.keys-page {
  display: flex;
  flex-direction: column;
  gap: 20px;
}
.keys-loading {
  padding: 40px 0;
  text-align: center;
  font-size: 0.86rem;
  color: var(--adm-text3, var(--text3));
}
.keys-readonly {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 11px 14px;
  border-radius: 9px;
  border: 1px solid var(--adm-border, var(--border));
  background: var(--adm-subtle, var(--panel2));
  font-size: 0.82rem;
  color: var(--adm-text2, var(--text2));
}

.kcard {
  background: var(--adm-card, var(--panel));
  border: 1px solid var(--adm-border, var(--border));
  border-radius: 10px;
  box-shadow: var(--adm-shadow, var(--shadow-sm));
}

/* ==================== 顶部 AI 状态 & 公告卡 ==================== */
.status-card {
  padding: 18px 20px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.status-card.is-paused {
  border-color: rgba(217, 119, 6, 0.42);
}
.status-card__top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}
.status-card__info { flex: 1; min-width: 260px; }
.status-card__badges {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}
.status-card__hint {
  margin-top: 8px;
  font-size: 0.8rem;
  line-height: 1.55;
  color: var(--adm-text3, var(--text3));
}

.sbadge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 0.74rem;
  font-weight: 600;
}
.sbadge__dot { width: 6px; height: 6px; border-radius: 50%; }
.sbadge--ok {
  background: rgba(16, 185, 129, 0.12);
  color: #047857;
}
:root[data-theme='dark'] .sbadge--ok { color: #34d399; }
.sbadge--ok .sbadge__dot { background: #10b981; }
.sbadge--warn {
  background: rgba(245, 158, 11, 0.14);
  color: #b45309;
}
:root[data-theme='dark'] .sbadge--warn { color: #fbbf24; }
.sbadge--warn .sbadge__dot { background: #f59e0b; }
.sbadge--muted {
  background: var(--adm-subtle, var(--panel2));
  color: var(--adm-text2, var(--text2));
  border: 1px solid var(--adm-border, var(--border));
}
.sbadge--muted code {
  font-family: var(--mono);
  font-size: 0.72rem;
  color: var(--adm-text, var(--text));
}

.notice-box {
  padding-top: 14px;
  border-top: 1px solid var(--adm-border, var(--border));
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.notice-box__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}
.notice-box__label {
  font-size: 0.78rem;
  font-weight: 600;
  color: var(--adm-text2, var(--text2));
}
.notice-box__presets {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.notice-box__row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}

/* ==================== Shadcn 分段标签 ==================== */
.ktabs {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px;
  border-radius: 9px;
  background: var(--adm-subtle, var(--panel2));
  border: 1px solid var(--adm-border, var(--border));
  align-self: flex-start;
}
.ktabs__btn {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  height: 32px;
  padding: 0 14px;
  border-radius: 6px;
  border: none;
  background: transparent;
  font-size: 0.82rem;
  font-weight: 500;
  color: var(--adm-text2, var(--text2));
  cursor: pointer;
  transition: background-color 0.14s, color 0.14s, box-shadow 0.14s;
}
.ktabs__btn.is-active {
  background: var(--adm-card, var(--panel));
  color: var(--adm-text, var(--text));
  font-weight: 600;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.08);
}
.ktabs__count {
  font-size: 0.7rem;
  padding: 1px 6px;
  border-radius: 999px;
  background: var(--adm-subtle, var(--panel2));
  color: var(--adm-text3, var(--text3));
  font-family: var(--mono);
}

.tab-panel {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.sec-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}
.sec-head__title {
  font-size: 1rem;
  font-weight: 700;
  color: var(--adm-text, var(--text));
}
.sec-head__sub {
  margin-top: 3px;
  font-size: 0.8rem;
  color: var(--adm-text3, var(--text3));
}

/* ==================== 供应商卡片网格 ==================== */
.prov-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(360px, 1fr));
  gap: 14px;
}
.prov-card {
  padding: 16px 18px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  transition: border-color 0.15s;
}
.prov-card.is-active {
  border-color: rgba(16, 185, 129, 0.45);
  box-shadow: 0 0 0 1px rgba(16, 185, 129, 0.18), var(--adm-shadow, var(--shadow-sm));
}
.prov-card.is-disabled { opacity: 0.72; }
.prov-card__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}
.prov-card__title-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}
.prov-card__name {
  font-size: 0.96rem;
  font-weight: 700;
  color: var(--adm-text, var(--text));
}
.ptag {
  font-size: 0.68rem;
  font-weight: 600;
  padding: 2px 7px;
  border-radius: 5px;
  background: var(--adm-brand-soft, var(--primary-soft));
  color: var(--adm-brand, var(--prim));
}
.ptag--muted {
  background: var(--adm-subtle, var(--panel2));
  color: var(--adm-text3, var(--text3));
}
.ptag--info {
  background: rgba(124, 58, 237, 0.1);
  color: #6d28d9;
}
:root[data-theme='dark'] .ptag--info { color: #c4b5fd; }

.prov-meta {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 0;
  padding: 10px 12px;
  border-radius: 8px;
  background: var(--adm-subtle, var(--panel2));
  font-size: 0.78rem;
}
.prov-meta__row {
  display: grid;
  grid-template-columns: 64px 1fr;
  gap: 8px;
  align-items: center;
}
.prov-meta dt { color: var(--adm-text3, var(--text3)); font-weight: 500; }
.prov-meta dd {
  margin: 0;
  color: var(--adm-text, var(--text));
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.key-mask {
  font-family: var(--mono);
  font-size: 0.76rem;
  padding: 1px 6px;
  border-radius: 4px;
  background: var(--adm-card, var(--panel));
  border: 1px solid var(--adm-border, var(--border));
}
.key-empty { color: #d97706; font-weight: 500; }
.prov-note { font-size: 0.77rem; color: var(--adm-text3, var(--text3)); line-height: 1.5; }

.probe-res {
  padding: 7px 10px;
  border-radius: 7px;
  font-size: 0.76rem;
  font-family: var(--mono);
  word-break: break-all;
}
.probe-res.is-ok {
  background: rgba(16, 185, 129, 0.1);
  color: #047857;
}
:root[data-theme='dark'] .probe-res.is-ok { color: #34d399; }
.probe-res.is-err {
  background: rgba(239, 68, 68, 0.1);
  color: #b91c1c;
}
:root[data-theme='dark'] .probe-res.is-err { color: #fca5a5; }

.prov-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  margin-top: auto;
  padding-top: 6px;
  border-top: 1px solid var(--adm-border, var(--border));
}

/* ==================== 第三方集成网格 ==================== */
.int-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(420px, 1fr));
  gap: 14px;
}
.int-card {
  padding: 16px 18px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.int-card__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}
.int-card__title {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 0.94rem;
  font-weight: 700;
  color: var(--adm-text, var(--text));
}
.int-card__desc {
  margin-top: 3px;
  font-size: 0.76rem;
  color: var(--adm-text3, var(--text3));
}
.int-fields {
  display: flex;
  flex-direction: column;
  gap: 11px;
}
.int-field {
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.int-field__label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.int-field__label {
  font-size: 0.78rem;
  font-weight: 600;
  color: var(--adm-text2, var(--text2));
}
.int-field__meta {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}
.src-pill {
  font-size: 0.68rem;
  font-weight: 600;
  padding: 1px 7px;
  border-radius: 999px;
}
.src-pill--db { background: rgba(16, 185, 129, 0.12); color: #047857; }
:root[data-theme='dark'] .src-pill--db { color: #34d399; }
.src-pill--env { background: var(--adm-brand-soft, var(--primary-soft)); color: var(--adm-brand, var(--prim)); }
.src-pill--empty,
.src-pill--cleared { background: var(--adm-subtle, var(--panel2)); color: var(--adm-text3, var(--text3)); }
.int-field__reset {
  border: none;
  background: none;
  padding: 0;
  font-size: 0.72rem;
  color: var(--adm-text3, var(--text3));
  text-decoration: underline;
  cursor: pointer;
}
.int-field__reset:hover { color: #dc2626; }
.int-field__hint {
  font-size: 0.72rem;
  color: var(--adm-text3, var(--text3));
}

/* ==================== 通用按钮与表单控件 ==================== */
.kbtn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 36px;
  padding: 0 14px;
  border-radius: 7px;
  font-size: 0.81rem;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
  border: 1px solid transparent;
  transition: opacity 0.14s, background-color 0.14s, border-color 0.14s;
}
.kbtn:disabled { opacity: 0.48; cursor: not-allowed; }
.kbtn--sm { height: 30px; padding: 0 11px; font-size: 0.76rem; }
.kbtn--primary {
  background: var(--adm-accent, #18181b);
  color: var(--adm-accent-fg, #ffffff);
}
.kbtn--primary:hover:not(:disabled) { opacity: 0.88; }
.kbtn--warn {
  background: #d97706;
  color: #fff;
}
.kbtn--warn:hover:not(:disabled) { background: #b45309; }
.kbtn--outline {
  background: var(--adm-card, var(--panel));
  border-color: var(--adm-border, var(--border));
  color: var(--adm-text, var(--text));
}
.kbtn--outline:hover:not(:disabled) { background: var(--adm-subtle, var(--panel2)); }
.kbtn--ghost {
  background: transparent;
  color: var(--adm-text2, var(--text2));
}
.kbtn--ghost:hover:not(:disabled) { background: var(--adm-subtle, var(--panel2)); color: var(--adm-text, var(--text)); }
.kbtn--danger {
  background: transparent;
  color: #dc2626;
}
.kbtn--danger:hover:not(:disabled) { background: rgba(220, 38, 38, 0.08); }

.kchip {
  padding: 3px 9px;
  border-radius: 999px;
  border: 1px solid var(--adm-border, var(--border));
  background: var(--adm-card, var(--panel));
  color: var(--adm-text2, var(--text2));
  font-size: 0.74rem;
  cursor: pointer;
  transition: background-color 0.14s, border-color 0.14s;
}
.kchip:hover {
  background: var(--adm-subtle, var(--panel2));
  border-color: var(--adm-border-strong, var(--border-strong));
  color: var(--adm-text, var(--text));
}

.kinput {
  width: 100%;
  height: 36px;
  padding: 0 11px;
  border-radius: 7px;
  border: 1px solid var(--adm-border, var(--border));
  background: var(--adm-card, var(--panel));
  color: var(--adm-text, var(--text));
  font-size: 0.82rem;
  outline: none;
  transition: border-color 0.14s, box-shadow 0.14s;
}
.kinput:focus {
  border-color: var(--adm-brand, var(--prim));
  box-shadow: 0 0 0 3px var(--adm-brand-soft, var(--primary-soft));
}
.kinput--area {
  height: auto;
  padding: 8px 11px;
  resize: vertical;
  line-height: 1.5;
}
.mono { font-family: var(--mono); }

/* ==================== 右侧侧滑抽屉 ==================== */
.drawer-mask {
  position: fixed;
  inset: 0;
  z-index: 80;
  background: rgba(9, 9, 11, 0.48);
  backdrop-filter: blur(2px);
  display: flex;
  justify-content: flex-end;
}
.drawer {
  width: min(540px, 100vw);
  height: 100vh;
  height: 100dvh;
  background: var(--adm-card, var(--panel));
  border-left: 1px solid var(--adm-border, var(--border));
  display: flex;
  flex-direction: column;
  box-shadow: -12px 0 36px rgba(0, 0, 0, 0.2);
}
.drawer__head {
  padding: 18px 22px;
  border-bottom: 1px solid var(--adm-border, var(--border));
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}
.drawer__title { font-size: 1.04rem; font-weight: 700; color: var(--adm-text, var(--text)); }
.drawer__sub { margin-top: 2px; font-size: 0.78rem; color: var(--adm-text3, var(--text3)); }
.drawer__close {
  width: 30px;
  height: 30px;
  border-radius: 7px;
  border: 1px solid var(--adm-border, var(--border));
  background: transparent;
  color: var(--adm-text2, var(--text2));
  cursor: pointer;
}
.drawer__close:hover { background: var(--adm-subtle, var(--panel2)); color: var(--adm-text, var(--text)); }

.drawer__body {
  flex: 1;
  overflow-y: auto;
  padding: 18px 22px 24px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.drow-2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}
.dfield {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.dfield__label {
  font-size: 0.78rem;
  font-weight: 600;
  color: var(--adm-text2, var(--text2));
}
.dfield__hint {
  font-size: 0.73rem;
  line-height: 1.5;
  color: var(--adm-text3, var(--text3));
}
.dfield__hint code {
  font-family: var(--mono);
  font-size: 0.71rem;
  padding: 1px 4px;
  border-radius: 4px;
  background: var(--adm-subtle, var(--panel2));
}
.preset-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.extra-toggle-box {
  padding: 12px 14px;
  border-radius: 9px;
  border: 1px dashed var(--adm-border-strong, var(--border));
  background: var(--adm-subtle, var(--panel2));
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.extra-fields-body {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding-top: 6px;
}
.dchecks-group {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding-top: 4px;
}
.dcheck {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 0.8rem;
  color: var(--adm-text2, var(--text2));
  cursor: pointer;
}
.dcheck--strong { font-weight: 600; color: var(--adm-text, var(--text)); }
.drawer__foot {
  margin-top: auto;
  padding-top: 16px;
  padding-bottom: env(safe-area-inset-bottom);
  border-top: 1px solid var(--adm-border, var(--border));
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

@media (max-width: 720px) {
  .prov-grid,
  .int-grid,
  .drow-2 {
    grid-template-columns: 1fr;
  }
  .notice-box__row { flex-direction: column; align-items: stretch; }
}
</style>
