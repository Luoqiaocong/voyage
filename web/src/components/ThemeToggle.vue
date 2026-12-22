<script setup lang="ts">
import { useTheme } from '@/composables/useTheme'

const { isDark, toggleTheme } = useTheme()
</script>

<template>
  <button
    class="theme-pill"
    :class="{ 'is-dark': isDark }"
    type="button"
    role="switch"
    :aria-checked="isDark"
    :title="isDark ? '切换到浅色主题' : '切换到深色主题'"
    :aria-label="isDark ? '切换到浅色主题' : '切换到深色主题'"
    @click="toggleTheme"
  >
    <span class="theme-pill__thumb" aria-hidden="true"></span>
    <span class="theme-pill__slot theme-pill__slot--sun" aria-hidden="true">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <circle cx="12" cy="12" r="4" />
        <path d="M12 2.5v2M12 19.5v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2.5 12h2M19.5 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
      </svg>
    </span>
    <span class="theme-pill__slot theme-pill__slot--dark" aria-hidden="true">
      <span class="theme-pill__ring"></span>
    </span>
  </button>
</template>

<style scoped>
.theme-pill {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: space-between;
  width: 68px;
  height: 34px;
  padding: 2px;
  border-radius: 999px;
  border: 1px solid rgba(15, 23, 42, 0.12);
  background: rgba(255, 255, 255, 0.28);
  box-shadow: inset 0 1px 2px rgba(15, 23, 42, 0.08);
  cursor: pointer;
  flex-shrink: 0;
  transition: background-color 0.28s ease, border-color 0.28s ease, box-shadow 0.28s ease;
}
.theme-pill:hover {
  border-color: rgba(37, 99, 235, 0.32);
  box-shadow:
    inset 0 1px 2px rgba(15, 23, 42, 0.06),
    0 2px 10px rgba(15, 23, 42, 0.08);
}
.theme-pill:focus-visible {
  outline: 2px solid var(--prim);
  outline-offset: 2px;
}

/* 真实左右滑动的拨动滑块：浅色停左、深色“咔哒”拨到右 */
.theme-pill__thumb {
  position: absolute;
  top: 2px;
  left: 2px;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: #ffffff;
  box-shadow:
    0 2px 6px rgba(15, 23, 42, 0.18),
    inset 0 1px 0 rgba(255, 255, 255, 0.9);
  transform: translateX(0);
  transition:
    transform 0.36s cubic-bezier(0.34, 1.42, 0.64, 1),
    background-color 0.26s ease,
    box-shadow 0.26s ease;
  pointer-events: none;
}
.theme-pill:active .theme-pill__thumb {
  transform: translateX(0) scale(0.94);
}
.theme-pill.is-dark .theme-pill__thumb {
  transform: translateX(34px);
  background: #0f172a;
  box-shadow:
    0 2px 8px rgba(0, 0, 0, 0.44),
    inset 0 1px 0 rgba(255, 255, 255, 0.18);
}
.theme-pill.is-dark:active .theme-pill__thumb {
  transform: translateX(34px) scale(0.94);
}

.theme-pill__slot {
  position: relative;
  z-index: 1;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: color 0.26s ease, opacity 0.26s ease, transform 0.32s cubic-bezier(0.34, 1.4, 0.64, 1);
}
.theme-pill__slot--sun {
  color: #1e293b;
  transform: rotate(0deg) scale(1);
}
.theme-pill__slot--sun svg {
  width: 15px;
  height: 15px;
}
.theme-pill.is-dark .theme-pill__slot--sun {
  color: rgba(226, 232, 240, 0.68);
  transform: rotate(-28deg) scale(0.88);
}

.theme-pill__ring {
  width: 11px;
  height: 11px;
  border-radius: 50%;
  border: 2.2px solid rgba(30, 41, 59, 0.52);
  transition: border-color 0.26s ease, transform 0.32s cubic-bezier(0.34, 1.4, 0.64, 1);
  transform: scale(0.92);
}
.theme-pill.is-dark .theme-pill__ring {
  border-color: #ffffff;
  transform: scale(1);
}

/* 首页/实景图上方浅透玻璃：让轨道与未激活图标在深色天空上依然清晰 */
:global(.nav--scenic) .theme-pill {
  background: rgba(255, 255, 255, 0.16);
  border-color: rgba(255, 255, 255, 0.32);
  box-shadow: inset 0 1px 2px rgba(0, 0, 0, 0.14);
}
:global(.nav--scenic) .theme-pill:not(.is-dark) .theme-pill__ring {
  border-color: rgba(255, 255, 255, 0.78);
}

/* 深色主题：浅磨砂轨道衬托深邃黑曜滑块 + 纯白圆环 */
:root[data-theme='dark'] .theme-pill {
  background: rgba(255, 255, 255, 0.16);
  border-color: rgba(255, 255, 255, 0.2);
  box-shadow: inset 0 1px 2px rgba(0, 0, 0, 0.28);
}

@media (prefers-reduced-motion: reduce) {
  .theme-pill,
  .theme-pill__thumb,
  .theme-pill__slot,
  .theme-pill__ring {
    transition: none;
  }
}
</style>
