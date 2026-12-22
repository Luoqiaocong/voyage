<script setup lang="ts">
/**
 * LegalView · 服务条款 / 隐私政策
 *
 * 同一组件承载两份文本，由路由 meta.kind 区分（/terms、/privacy）。
 * 内容按本站实际形态写：个人项目、账号数据存服务端数据库、
 * 对话内容会发送给 AI 模型服务商处理、AI 生成仅供参考。
 * 不写做不到的承诺（例如「绝不共享」——调用模型本身就是共享）。
 * 结构：左吸顶目录 + 右侧章节编号卡片，滚动高亮当前章节。
 */
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import AppNavbar from '@/components/AppNavbar.vue'
import AppFooter from '@/components/AppFooter.vue'

interface LegalSection {
  id: string
  title: string
  paragraphs?: string[]
  items?: string[]
  callout?: string
}

const route = useRoute()
const kind = computed(() => (route.meta.kind === 'privacy' ? 'privacy' : 'terms'))
const title = computed(() => (kind.value === 'privacy' ? '隐私政策' : '服务条款'))

const TERMS: LegalSection[] = [
  {
    id: 'what',
    title: '这是什么',
    paragraphs: [
      'Voyage AI 是一个个人开发的智能旅行规划工具：你描述出行需求，AI 帮你生成行程、查询车次与天气等信息。继续使用即表示你接受本条款。'
    ]
  },
  {
    id: 'ai-reference',
    title: 'AI 生成内容仅供参考',
    paragraphs: [
      '行程、价格、车次、天气、开放时间等信息由 AI 模型与第三方工具生成或查询，可能存在错误、遗漏或过期。预订车票、酒店、门票前，请以官方渠道的实时信息为准；因参考本站内容造成的损失，本站不承担责任。'
    ],
    callout: '免责声明：本站内容不能替代官方渠道的实时信息，预订前请务必二次核实。'
  },
  {
    id: 'account',
    title: '账号与使用规范',
    items: [
      '注册时请使用你本人的邮箱，并妥善保管密码；账号下的操作视为你本人行为。',
      '不要利用本站生成违法内容，或对服务进行攻击、滥用、批量抓取。',
      '你创建的行程与对话归你所有；通过分享链接公开的内容，任何拿到链接的人都能查看。'
    ]
  },
  {
    id: 'availability',
    title: '服务可用性',
    paragraphs: [
      '本站为个人项目，按「现状」提供，不保证持续可用、数据永不丢失或功能不变更。重要行程建议自行导出备份。服务可能随时维护、调整或停止。'
    ]
  },
  {
    id: 'changes',
    title: '条款变更',
    paragraphs: ['条款更新后会在本页发布并更新日期；继续使用即视为接受新版。']
  }
]

const PRIVACY: LegalSection[] = [
  {
    id: 'collect',
    title: '我们收集什么',
    items: [
      '账号信息：邮箱、昵称、头像选择，密码以不可逆哈希存储。',
      '使用内容：你与 AI 的对话、生成的行程、你保存的旅行偏好记忆。',
      '技术日志：登录与操作审计记录（如 IP、浏览器标识），用于安全与排障。'
    ]
  },
  {
    id: 'processing',
    title: '数据存在哪里、给谁处理',
    paragraphs: [
      '上述数据保存在本站服务端数据库中。为生成回复，你的对话内容会发送给 AI 模型服务商处理；查询车次、天气等信息时会调用相应的第三方工具服务，只发送完成查询所必需的内容（如出发地、日期）。本站不出售你的数据，也不用于广告投放。'
    ],
    callout: '数据使用边界：对话内容会发送给 AI 模型服务商处理，第三方工具只接收完成查询所必需的内容。'
  },
  {
    id: 'local-storage',
    title: '浏览器本地存储',
    paragraphs: [
      '本站使用 localStorage 保存登录令牌、主题偏好等必要信息，不使用第三方广告追踪 Cookie。清除浏览器数据会使你退出登录。'
    ]
  },
  {
    id: 'rights',
    title: '你的权利',
    items: [
      '在个人资料页查看、修改昵称与头像，查看和管理 AI 记住的偏好。',
      '删除自己的对话与行程；分享链接可设置密码或撤销。',
      '在个人资料页注销账号，注销后账号数据将被删除且不可恢复。'
    ]
  },
  {
    id: 'changes',
    title: '政策变更',
    paragraphs: ['政策更新后会在本页发布并更新日期；重大变更会尽量在站内提示。']
  }
]

const sections = computed(() => (kind.value === 'privacy' ? PRIVACY : TERMS))
const activeId = ref(sections.value[0]?.id ?? '')
let observer: IntersectionObserver | null = null

function setupObserver() {
  observer?.disconnect()
  observer = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting) activeId.value = entry.target.id.replace('legal-', '')
      }
    },
    { rootMargin: '-30% 0px -60% 0px' }
  )
  for (const sec of sections.value) {
    const el = document.getElementById(`legal-${sec.id}`)
    if (el) observer.observe(el)
  }
}

watch(
  kind,
  async () => {
    activeId.value = sections.value[0]?.id ?? ''
    await nextTick()
    setupObserver()
  },
  { immediate: true }
)

onBeforeUnmount(() => observer?.disconnect())

function scrollToSection(id: string) {
  activeId.value = id
  document.getElementById(`legal-${id}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}
</script>

<template>
  <div class="legal-page">
    <AppNavbar />
    <main class="container legal">
      <header class="legal__head">
        <p class="eyebrow">法律条款</p>
        <h1 class="legal__title">{{ title }}</h1>
        <div class="legal__meta">
          <span class="legal__pill">最后更新：2026 年 12 月</span>
          <span class="legal__pill">本站为个人项目，非商业服务</span>
        </div>
      </header>

      <div class="legal__layout">
        <aside class="legal__toc" aria-label="章节目录">
          <p class="legal__toc-title">目录</p>
          <nav class="legal__toc-list">
            <button
              v-for="(sec, i) in sections"
              :key="sec.id"
              type="button"
              class="legal__toc-item"
              :class="{ 'is-active': activeId === sec.id }"
              :aria-current="activeId === sec.id ? 'true' : undefined"
              @click="scrollToSection(sec.id)"
            >
              <span class="legal__toc-no tabular-nums">{{ String(i + 1).padStart(2, '0') }}</span>
              <span>{{ sec.title }}</span>
            </button>
          </nav>
        </aside>

        <div class="legal__body">
          <section
            v-for="(sec, i) in sections"
            :id="`legal-${sec.id}`"
            :key="sec.id"
            class="legal__card"
          >
            <span class="legal__card-no tabular-nums" aria-hidden="true">
              {{ String(i + 1).padStart(2, '0') }}
            </span>
            <h2>{{ sec.title }}</h2>
            <p v-for="(para, pi) in sec.paragraphs ?? []" :key="pi">{{ para }}</p>
            <ul v-if="sec.items?.length">
              <li v-for="item in sec.items" :key="item">{{ item }}</li>
            </ul>
            <p v-if="sec.callout" class="legal__callout" role="note">{{ sec.callout }}</p>
          </section>

          <nav class="legal__switch" aria-label="法律文本">
            <RouterLink to="/terms" :class="{ 'is-on': kind === 'terms' }">服务条款</RouterLink>
            <RouterLink to="/privacy" :class="{ 'is-on': kind === 'privacy' }">隐私政策</RouterLink>
            <RouterLink to="/login">返回登录</RouterLink>
          </nav>
        </div>
      </div>
    </main>
    <AppFooter />
  </div>
</template>

<style scoped>
.legal-page {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}
.legal {
  flex: 1;
  max-width: 1080px;
  padding-top: calc(var(--nav-h) + 32px);
  padding-bottom: 24px;
}
.legal__title {
  margin-top: 8px;
  font-size: clamp(1.7rem, 3.4vw, 2.3rem);
  font-weight: 800;
  letter-spacing: -0.02em;
  color: var(--text);
}
.legal__meta {
  margin-top: 14px;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.legal__pill {
  padding: 4px 12px;
  border-radius: 999px;
  background: var(--panel2);
  border: 1px solid var(--border);
  font-size: 0.8rem;
  color: var(--text2);
}
.legal__layout {
  margin-top: 32px;
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 20px;
  align-items: start;
}
.legal__toc {
  min-width: 0;
}
.legal__toc-title {
  font-size: 0.78rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: var(--text3);
  margin-bottom: 10px;
}
.legal__toc-list {
  display: flex;
  gap: 8px;
  overflow-x: auto;
  padding-bottom: 4px;
  scrollbar-width: none;
}
.legal__toc-list::-webkit-scrollbar { display: none; }
.legal__toc-item {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
  padding: 7px 14px;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: var(--panel);
  color: var(--text2);
  font-size: 0.85rem;
  font-weight: 550;
  text-align: left;
  transition: background-color 0.18s, color 0.18s, border-color 0.18s;
}
.legal__toc-item:hover { background: var(--panel2); color: var(--text); }
.legal__toc-item.is-active {
  background: var(--primary-soft);
  border-color: var(--prim);
  color: var(--prim);
  font-weight: 700;
}
.legal__toc-no {
  font-size: 0.72rem;
  font-weight: 700;
  color: var(--text3);
}
.legal__toc-item.is-active .legal__toc-no { color: var(--prim); }
.legal__body {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.legal__card {
  position: relative;
  padding: 24px 26px;
  border-radius: 20px;
  background: var(--panel);
  border: 1px solid var(--border);
  scroll-margin-top: calc(var(--nav-h) + 20px);
}
.legal__card-no {
  position: absolute;
  top: 18px;
  right: 22px;
  font-size: 1.6rem;
  font-weight: 800;
  line-height: 1;
  color: var(--primary-soft);
}
.legal__card h2 {
  font-size: 1.05rem;
  font-weight: 750;
  color: var(--text);
  margin-bottom: 8px;
  padding-right: 52px;
}
.legal__card p,
.legal__card li {
  font-size: 0.94rem;
  line-height: 1.85;
  color: var(--text2);
}
.legal__card ul {
  margin: 0;
  padding-left: 1.2em;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.legal__callout {
  margin-top: 14px;
  padding: 12px 16px;
  border-radius: 12px;
  background: var(--primary-soft);
  border-left: 3px solid var(--prim);
  color: var(--text) !important;
  font-size: 0.88rem !important;
  font-weight: 550;
}
.legal__switch {
  margin-top: 12px;
  padding-top: 20px;
  border-top: 1px solid var(--hairline);
  display: flex;
  flex-wrap: wrap;
  gap: 10px 22px;
  font-size: 0.88rem;
}
.legal__switch a {
  color: var(--text3);
  font-weight: 600;
}
.legal__switch a:hover {
  color: var(--prim);
}
.legal__switch a.is-on {
  color: var(--prim);
}
@media (min-width: 900px) {
  .legal__layout {
    grid-template-columns: 240px minmax(0, 1fr);
    gap: 28px;
  }
  .legal__toc {
    position: sticky;
    top: calc(var(--nav-h) + 20px);
    padding: 18px;
    border-radius: 20px;
    background: var(--panel);
    border: 1px solid var(--border);
  }
  .legal__toc-list {
    flex-direction: column;
    overflow-x: visible;
    padding-bottom: 0;
  }
  .legal__toc-item {
    width: 100%;
    border-radius: 12px;
    border-color: transparent;
    background: transparent;
  }
  .legal__toc-item.is-active {
    background: var(--primary-soft);
    border-color: transparent;
  }
}
</style>
