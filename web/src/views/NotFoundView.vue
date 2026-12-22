<script setup lang="ts">
/**
 * NotFoundView · 404
 *
 * 原先未知路由静默重定向回首页，用户输错地址时只会困惑「怎么回首页了」。
 * 给一个明确的 404 页：说明走错了，并给回首页 / 去规划两个出口。
 */
import AppNavbar from '@/components/AppNavbar.vue'
import AppFooter from '@/components/AppFooter.vue'
import TravelIcon from '@/components/TravelIcon.vue'
</script>

<template>
  <div class="nf-page">
    <AppNavbar />
    <main class="container nf">
      <p class="nf__code tabular-nums" aria-hidden="true">404</p>
      <h1 class="nf__title">这一站不存在</h1>
      <p class="nf__desc">
        你打开的地址可能写错了，或者页面已经搬家。检查一下网址，
        或者从下面重新出发。
      </p>
      <div class="nf__actions">
        <RouterLink to="/" class="btn btn-primary">
          <TravelIcon name="compass" :size="16" />
          回到首页
        </RouterLink>
        <RouterLink to="/chat" class="btn btn-ghost">
          <TravelIcon name="route" :size="16" />
          开始规划
        </RouterLink>
      </div>
    </main>
    <AppFooter />
  </div>
</template>

<style scoped>
.nf-page {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}
.nf {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding-top: calc(var(--nav-h) + 40px);
  padding-bottom: 64px;
}
.nf__code {
  font-family: var(--font-display);
  font-size: clamp(4rem, 12vw, 7rem);
  font-weight: 850;
  line-height: 1;
  letter-spacing: -0.04em;
  color: var(--blue-300);
}
.nf__title {
  margin-top: 14px;
  font-size: 1.5rem;
  font-weight: 800;
}
.nf__desc {
  margin-top: 10px;
  max-width: 30em;
  font-size: 0.94rem;
  line-height: 1.75;
  color: var(--text2);
}
.nf__actions {
  margin-top: 26px;
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 12px;
}
</style>
