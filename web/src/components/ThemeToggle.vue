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
    <span class="theme-pill__slot theme-pill__slot--sun" aria-hidden="true">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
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
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 36px;
  padding: 3px;
  border-radius: 999px;
  border: 1px solid rgba(255, 255, 255, 0.65);
  background: rgba(255, 255, 255, 0.56);
  box-shadow: inset 0 1px 2px rgba(15, 23, 42, 0.04);
  cursor: pointer;
  flex-shrink: 0;
  transition: background-color 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
}
.theme-pill:hover {
  border-color: rgba(37, 99, 235, 0.25);
  box-shadow: 0 2px 8px rgba(15, 23, 42, 0.06);
}
.theme-pill:focus-visible {
  outline: 2px solid var(--prim);
  outline-offset: 2px;
}

.theme-pill__slot {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: background-color 0.2s ease, color 0.2s ease, transform 0.2s ease;
}
.theme-pill__slot--sun {
  color: #334155;
  background: transparent;
}
.theme-pill__slot--sun svg {
  width: 16px;
  height: 16px;
}
.theme-pill__slot--dark {
  background: #1e293b;
}
.theme-pill__ring {
  width: 11px;
  height: 11px;
  border-radius: 50%;
  border: 2.2px solid #ffffff;
  transition: background-color 0.2s ease, border-color 0.2s ease;
}

/* 深色模式：太阳变柔灰，右侧圆点亮白高亮 */
:root[data-theme='dark'] .theme-pill {
  background: rgba(30, 41, 59, 0.9);
  border-color: rgba(255, 255, 255, 0.12);
}
:root[data-theme='dark'] .theme-pill__slot--sun {
  color: #94a3b8;
}
:root[data-theme='dark'] .theme-pill__slot--dark {
  background: #f8fafc;
}
:root[data-theme='dark'] .theme-pill__ring {
  border-color: #0f172a;
}
</style>
