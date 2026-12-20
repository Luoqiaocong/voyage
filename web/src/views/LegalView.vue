<script setup lang="ts">
/**
 * LegalView · 服务条款 / 隐私政策
 *
 * 同一组件承载两份文本，由路由 meta.kind 区分（/terms、/privacy）。
 * 内容按本站实际形态写：个人项目、账号数据存服务端数据库、
 * 对话内容会发送给 AI 模型服务商处理、AI 生成仅供参考。
 * 不写做不到的承诺（例如「绝不共享」——调用模型本身就是共享）。
 */
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import AppNavbar from '@/components/AppNavbar.vue'
import AppFooter from '@/components/AppFooter.vue'

const route = useRoute()
const kind = computed(() => (route.meta.kind === 'privacy' ? 'privacy' : 'terms'))
const title = computed(() => (kind.value === 'privacy' ? '隐私政策' : '服务条款'))
</script>

<template>
  <div class="legal-page">
    <AppNavbar />
    <main class="container legal">
      <p class="eyebrow">VOYAGE AI</p>
      <h1 class="legal__title">{{ title }}</h1>
      <p class="legal__meta">最后更新：2026 年 12 月 · 本站为个人项目，非商业服务</p>

      <template v-if="kind === 'terms'">
        <section>
          <h2>这是什么</h2>
          <p>
            Voyage AI 是一个个人开发的智能旅行规划工具：你描述出行需求，
            AI 帮你生成行程、查询车次与天气等信息。继续使用即表示你接受本条款。
          </p>
        </section>
        <section>
          <h2>AI 生成内容仅供参考</h2>
          <p>
            行程、价格、车次、天气、开放时间等信息由 AI 模型与第三方工具生成或查询，
            可能存在错误、遗漏或过期。预订车票、酒店、门票前，请以官方渠道的实时信息为准；
            因参考本站内容造成的损失，本站不承担责任。
          </p>
        </section>
        <section>
          <h2>账号与使用规范</h2>
          <ul>
            <li>注册时请使用你本人的邮箱，并妥善保管密码；账号下的操作视为你本人行为。</li>
            <li>不要利用本站生成违法内容，或对服务进行攻击、滥用、批量抓取。</li>
            <li>你创建的行程与对话归你所有；通过分享链接公开的内容，任何拿到链接的人都能查看。</li>
          </ul>
        </section>
        <section>
          <h2>服务可用性</h2>
          <p>
            本站为个人项目，按「现状」提供，不保证持续可用、数据永不丢失或功能不变更。
            重要行程建议自行导出备份。服务可能随时维护、调整或停止。
          </p>
        </section>
        <section>
          <h2>条款变更</h2>
          <p>条款更新后会在本页发布并更新日期；继续使用即视为接受新版。</p>
        </section>
      </template>

      <template v-else>
        <section>
          <h2>我们收集什么</h2>
          <ul>
            <li>账号信息：邮箱、昵称、头像选择，密码以不可逆哈希存储。</li>
            <li>使用内容：你与 AI 的对话、生成的行程、你保存的旅行偏好记忆。</li>
            <li>技术日志：登录与操作审计记录（如 IP、浏览器标识），用于安全与排障。</li>
          </ul>
        </section>
        <section>
          <h2>数据存在哪里、给谁处理</h2>
          <p>
            上述数据保存在本站服务端数据库中。为生成回复，你的对话内容会发送给
            AI 模型服务商处理；查询车次、天气等信息时会调用相应的第三方工具服务，
            只发送完成查询所必需的内容（如出发地、日期）。本站不出售你的数据，
            也不用于广告投放。
          </p>
        </section>
        <section>
          <h2>浏览器本地存储</h2>
          <p>
            本站使用 localStorage 保存登录令牌、主题偏好等必要信息，不使用第三方广告追踪 Cookie。
            清除浏览器数据会使你退出登录。
          </p>
        </section>
        <section>
          <h2>你的权利</h2>
          <ul>
            <li>在个人资料页查看、修改昵称与头像，查看和管理 AI 记住的偏好。</li>
            <li>删除自己的对话与行程；分享链接可设置密码或撤销。</li>
            <li>在个人资料页注销账号，注销后账号数据将被删除且不可恢复。</li>
          </ul>
        </section>
        <section>
          <h2>政策变更</h2>
          <p>政策更新后会在本页发布并更新日期；重大变更会尽量在站内提示。</p>
        </section>
      </template>

      <nav class="legal__switch" aria-label="法律文本">
        <RouterLink to="/terms" :class="{ 'is-on': kind === 'terms' }">服务条款</RouterLink>
        <RouterLink to="/privacy" :class="{ 'is-on': kind === 'privacy' }">隐私政策</RouterLink>
        <RouterLink to="/login">返回登录</RouterLink>
      </nav>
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
  max-width: 760px;
  padding-top: 48px;
  padding-bottom: 24px;
}
.legal__title {
  margin-top: 8px;
  font-size: clamp(1.7rem, 3.4vw, 2.3rem);
  font-weight: 800;
  letter-spacing: -0.02em;
}
.legal__meta {
  margin-top: 10px;
  font-size: 0.85rem;
  color: var(--text3);
}
.legal section {
  margin-top: 30px;
}
.legal h2 {
  font-size: 1.05rem;
  font-weight: 750;
  margin-bottom: 8px;
}
.legal p,
.legal li {
  font-size: 0.94rem;
  line-height: 1.85;
  color: var(--text2);
}
.legal ul {
  margin: 0;
  padding-left: 1.2em;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.legal__switch {
  margin-top: 44px;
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
</style>
