<script setup lang="ts">
/**
 * SpanText · 行内富文本片段渲染
 *
 * 只渲染 messageParse.toSpans 切好的片段：粗体、行内代码、http(s) 链接。
 * 全部走 Vue 模板插值，不用 v-html，模型输出里的 HTML 只会当纯文本显示，
 * 天然防 XSS。链接 href 在 toSpans 里已限定为 http/https，这里再加
 * rel="noopener noreferrer" 防新窗口劫持。
 */
import type { Span } from '@/utils/messageParse'

defineProps<{ spans: Span[] }>()
</script>

<template>
  <template v-for="(s, i) in spans" :key="i">
    <a
      v-if="s.href"
      class="span-link"
      :href="s.href"
      target="_blank"
      rel="noopener noreferrer"
    >{{ s.text }}</a>
    <code v-else-if="s.code" class="span-code">{{ s.text }}</code>
    <b v-else-if="s.bold" class="span-bold">{{ s.text }}</b>
    <template v-else>{{ s.text }}</template>
  </template>
</template>

<style scoped>
.span-bold {
  font-weight: 700;
  /* --primary-deep 在深色主题下是浅蓝，--blue-700 不随主题变、深底上看不清 */
  color: var(--primary-deep);
}
.span-link {
  color: var(--prim);
  text-decoration: underline;
  text-underline-offset: 2px;
  overflow-wrap: anywhere;
}
.span-link:hover {
  color: var(--blue-700);
}
.span-code {
  font-family: var(--mono);
  font-size: 0.86em;
  padding: 1px 5px;
  border-radius: 5px;
  background: var(--panel2);
  border: 1px solid var(--hairline);
}
</style>
