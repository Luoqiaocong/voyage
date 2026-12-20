<script setup lang="ts">
import MessageBody from '@/components/MessageBody.vue'
import ToolTimeline from '@/components/ToolTimeline.vue'
import TravelIcon from '@/components/TravelIcon.vue'
import type { RdMsg } from '@/types/message'
import { PAGE_COPY } from '@/constants/copy'

defineProps<{
  messages: RdMsg[]
  streaming: boolean
  streamError: string
  thinking: boolean
  streamPhase: string
  isDraft: boolean
  historyTruncated: boolean
  historyRounds: number
}>()

const emit = defineEmits<{
  (e: 'copy', msg: RdMsg): void
  (e: 'regenerate', index: number): void
  (e: 'extract'): void
}>()

/*
 * 原始报错识别：后端/模型服务的异常有时会以助手消息的形态落进对话
 * （流式 error 事件被固化为一条 assistant 消息），内容是一大段英文
 * 堆栈式文本（Model call failed / BadRequestError / Error code: 400 …）。
 * 直接渲染等于把后端日志贴给用户看 —— 既看不懂，也显得产品没做完。
 *
 * 判据只认强特征模式（异常类名、错误码格式、供应商错误串），
 * 正常回答里几乎不可能出现这些串，因此不会误吞正常消息；
 * 命中的消息改渲染为友好错误卡，原文收进可展开详情供排查。
 */
const RAW_ERROR_PATTERNS: RegExp[] = [
  /Model call failed/i,
  /\b(BadRequestError|APIError|RateLimitError|AuthenticationError|InternalServerError|APITimeoutError|APIConnectionError)\b/,
  /Error code:\s*\d{3}/i,
  /invalid_request_error/i,
  /Upstream request failed/i,
  /tool_calls.*must be followed by tool messages/i,
  /Traceback \(most recent call last\)/,
  /^\s*(AI 响应中断|对话请求失败|生成失败)/
]

function isRawError(msg: RdMsg): boolean {
  if (msg.role !== 'assistant' || !msg.content) return false
  return RAW_ERROR_PATTERNS.some((re) => re.test(msg.content))
}
</script>

<template>
  <div class="chat-stream">
    <!--
      草稿态的问候。
      点「新会话」后消息区是空的，只有一个输入框会显得冷清、
      也让人不确定「这里是不是坏了、能不能说话」。
      一句问候把这件事说清楚，语气与欢迎屏一致（不说教、不堆字）。

      位置刻意放在**消息区**而不是输入框里：
      与欢迎屏同处一栏，视觉上前后连贯；输入区保持轻，
      不被一行文字压得拥挤。
    -->
    <div v-if="isDraft" class="draft-hello">
      <h2 class="draft-hello__title">{{ PAGE_COPY.chatDraftGreeting }}</h2>
      <p class="draft-hello__hint">{{ PAGE_COPY.chatDraftHint }}</p>
    </div>

    <!-- 历史被截断时的提示：后端按轮次分页，更早的内容不在此次响应里 -->
    <p v-if="historyTruncated" class="chat-truncated">
      仅显示最近 {{ historyRounds }} 轮对话
    </p>
    <div
      v-for="(msg, i) in messages"
      :key="i"
      class="msg"
      :class="`msg--${msg.role}`"
    >
      <!-- 助手头像：voyage-icon-2.png（128x128，带透明底）。
           30px 显示、3 倍屏需 90px，128 足够；
           用透明版是因为头像落在消息区背景上，
           透明底在浅色与深色主题下都能自然贴合。 -->
      <span v-if="msg.role === 'assistant'" class="msg__avatar" aria-hidden="true">
        <img src="/voyage-icon-2.png?v=2" alt="" />
      </span>

      <div class="msg__col">
        <!-- 思考过程：默认折叠，不抢视线 -->
        <details v-if="msg.reasoning" class="reason">
          <summary>
            <span class="reason__dot"></span>
            思考过程
            <span class="reason__len">{{ msg.reasoning.length }} 字</span>
          </summary>
          <p>{{ msg.reasoning }}</p>
        </details>

        <!-- 工具调用：鲜明的时间线 -->
        <ToolTimeline v-if="msg.tools && msg.tools.length" :steps="msg.tools" />

        <!--
          正文：助手走结构化渲染，用户走纯文本。
          助手不再用气泡装 markdown —— 那会让用户看到满屏 ** 与 -，
          像在读源码。MessageBody 把它解析成小节标题、条目列表、
          行程片段与提示块，读起来像顾问给的方案。
        -->
        <!-- 原始报错：不直接渲染英文异常，改友好提示卡，原文收进详情 -->
        <div v-if="isRawError(msg)" class="msg__error" role="alert">
          <span class="msg__error-icon" aria-hidden="true">!</span>
          <div class="msg__error-body">
            <p class="msg__error-title">这次生成失败了</p>
            <p class="msg__error-desc">可能是模型服务临时异常，稍后再试一次通常就好。</p>
            <div class="msg__error-acts">
              <button
                type="button"
                class="msg__error-retry"
                :disabled="streaming"
                @click="emit('regenerate', i)"
              >
                <TravelIcon name="compass" :size="13" />
                重新生成
              </button>
              <details class="msg__error-detail">
                <summary>查看错误详情</summary>
                <pre>{{ msg.content }}</pre>
              </details>
            </div>
          </div>
        </div>
        <MessageBody
          v-else-if="msg.content && msg.role === 'assistant'"
          class="msg__card"
          :class="{ 'msg__card--err': !!streamError && i === messages.length - 1 && streaming }"
          :text="msg.content"
          :streaming="streaming && i === messages.length - 1"
          @extract="emit('extract')"
        />
        <div v-else-if="msg.content" class="msg__bubble">{{ msg.content }}</div>

        <!--
          流式光标已由 MessageBody 内部处理（末块不结构化），
          这里不再单独渲染，避免出现两个光标。
        -->

        <!-- 消息操作条：悬停浮现，避免常驻占用视线 -->
        <div v-if="msg.content && !streaming && !isRawError(msg)" class="msg__ops">
          <button class="op-btn" title="复制内容" @click="emit('copy', msg)">
            <TravelIcon name="check" :size="13" />
            复制
          </button>
          <button
            v-if="msg.role === 'assistant'"
            class="op-btn"
            title="用同一个问题再问一次"
            @click="emit('regenerate', i)"
          >
            <TravelIcon name="compass" :size="13" />
            重新生成
          </button>
          <button
            v-if="msg.role === 'assistant'"
            class="op-btn op-btn--accent"
            title="把这段方案提取为正式行程"
            @click="emit('extract')"
          >
            <TravelIcon name="luggage" :size="13" />
            一键提取行程
          </button>
        </div>
      </div>
    </div>

    <!-- 首字等待：呼吸光点 + 当前阶段 + 柔和骨架预览 -->
    <div v-if="thinking" class="msg msg--assistant">
      <span class="msg__avatar" aria-hidden="true">
        <img src="/voyage-icon-2.png?v=2" alt="" />
      </span>
      <div class="msg__col">
        <div class="waiting" role="status" aria-live="polite">
          <div class="waiting__head">
            <span class="waiting__glow" aria-hidden="true"></span>
            <span class="waiting__text">{{ streamPhase }}</span>
          </div>
          <div class="waiting__bars" aria-hidden="true">
            <span class="waiting__bar waiting__bar--lg"></span>
            <span class="waiting__bar waiting__bar--sm"></span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
/*
 * min-height: 100% 是草稿态问候能垂直居中所需：
 * .draft-hello 用上下 auto 外边距居中，前提是父容器有富余高度。
 * 没有这一条时它只按内容高度撑开，问候会贴在顶部。
 */
.chat-stream { max-width: 800px; margin-inline: auto; min-height: 100%; display: flex; flex-direction: column; gap: 28px; padding-bottom: 10px; }

/* ============================================================
   草稿态的问候
   ------------------------------------------------------------
   点「新会话」后消息区是空的，只给一个输入框会显得冷清，
   用户也不确定「这里能不能说话」。一句问候把这件事讲清楚。

   与欢迎屏（.chat-empty）的分工：欢迎屏是介绍页（logo + 引导卡），
   这里是「我已经在了，你说」—— 所以只用两行字，不加图形与卡片。
   ============================================================ */
.draft-hello {
  /*
   * 垂直居中：草稿态下它是消息区里唯一的元素，贴顶会像一条被遗忘的提示。
   * 靠上下 auto 外边距居中，一旦有消息进来（v-if 变假）它就消失，
   * 不影响正常排版。
   */
  margin: auto 0;
  text-align: center;
  padding: 40px 16px;
}
.draft-hello__title {
  margin: 0 0 8px;
  font-family: var(--font-display);
  font-size: 1.32rem;
  font-weight: 700;
  color: var(--text);
}
.draft-hello__hint {
  margin: 0;
  font-size: 0.86rem;
  line-height: 1.7;
  color: var(--text3);
}

/* 历史截断提示：居中细字，不抢消息的视觉重心 */
.chat-truncated {
  text-align: center;
  font-size: 0.76rem;
  color: var(--text3);
  padding: 2px 0 6px;
  position: relative;
}
.chat-truncated::before,
.chat-truncated::after {
  content: '';
  position: absolute;
  top: 50%;
  width: 42px;
  height: 1px;
  background: var(--hairline);
}
.chat-truncated::before { left: calc(50% - 110px); }
.chat-truncated::after { right: calc(50% - 110px); }

.msg {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  /* 消息进入时轻微上移淡入。新消息硬出现会让人猝不及防，
     尤其实时对话里用户的注意力正在输入框上 */
  animation: msgIn 0.32s cubic-bezier(0.2, 0.7, 0.2, 1) both;
}

/*
 * 历史消息的虚拟化：让浏览器跳过**屏幕外**消息的渲染。
 *
 * 为什么不用固定高度的虚拟滚动：聊天消息高度完全不定（一段话可能两三行，
 * 也可能是一张表格 + 十几条行程条目），固定高度会算错位置导致滚动跳动；
 * 动态测量又要引入依赖与一套高度缓存。content-visibility 把「哪些元素需要
 * 渲染」交给浏览器，它自己知道视口在哪，比在 JS 里重算更准也更省。
 *
 * 为什么排除 :last-child：末条是**正在流式输出**的消息，它的高度每来一个字
 * 都在变。若也按估算值占位，估算与实测会交替生效，滚动位置就会抖。
 * 一条消息不参与虚拟化对性能没有影响。
 *
 * contain-intrinsic-size 用 `auto 200px` 而非单纯 `200px`：
 *   · 不写这一项，未渲染元素高度会被当成 0，滚动条长度随滚动不断跳变
 *     ——这是启用 content-visibility 最常见的副作用
 *   · `auto` 让浏览器**记住元素上次渲染的真实高度**，此后按真实值占位；
 *     只写 200px 则每次都重新估算，长消息多的会话往回滚会位置跳动
 *   · 200px 仅作为「尚未渲染过」时的初始估算
 *
 * 浏览器不支持时（如较老的 Safari）该规则被忽略，退化为全部渲染，
 * 也就是当前行为 —— 没有兼容性风险。
 */
.msg:not(:last-child) {
  content-visibility: auto;
  contain-intrinsic-size: auto 200px;
}
@keyframes msgIn {
  from {
    opacity: 0;
    transform: translateY(8px);
  }
  to {
    opacity: 1;
    transform: none;
  }
}
@media (prefers-reduced-motion: reduce) {
  .msg { animation: none; }
}
.msg--user { flex-direction: row-reverse; }
.msg--assistant { flex-direction: row; }

.msg__avatar {
  width: 34px;
  height: 34px;
  border-radius: 11px;
  background: #ffffff;
  border: 1px solid rgba(15, 23, 42, 0.06);
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04), 0 3px 8px rgba(0, 0, 0, 0.03);
  display: grid;
  place-items: center;
  flex-shrink: 0;
  margin-top: 2px;
  overflow: hidden;
}
:root[data-theme='dark'] .msg__avatar {
  background: #162436;
  border-color: rgba(255, 255, 255, 0.08);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.25);
}
.msg__avatar img { width: 100%; height: 100%; object-fit: cover; display: block; }

.msg__col { display: flex; flex-direction: column; gap: 8px; min-width: 0; flex: 1; }
.msg--user .msg__col { align-items: flex-end; flex: none; max-width: min(560px, 76%); }
.msg--user .msg__ops { margin-left: 0; margin-right: -8px; }

/* ---- 气泡（仅用户消息）----
   助手消息不再用气泡包裹：结构化内容自己就是排版，
   再套一层圆角底色只会让小节标题、列表、提示块挤在一个框里，
   既不像文档也不像对话。改成无底色直接铺开，
   靠 MessageBody 内部的标题竖线与列表缩进建立层次。 */
.msg__bubble {
  padding: 10px 16px;
  border-radius: 18px;
  font-size: 0.93rem;
  line-height: 1.65;
  overflow-wrap: break-word;
  position: relative;
}

.msg--user .msg__bubble {
  background: #ebf2ff;
  color: #0f172a;
  border: 1px solid rgba(37, 99, 235, 0.14);
  padding: 11px 18px;
  border-radius: 16px 16px 6px 16px;
  font-size: 0.93rem;
  line-height: 1.68;
  box-shadow: 0 1px 3px rgba(37, 99, 235, 0.06);
}
:root[data-theme='dark'] .msg--user .msg__bubble {
  background: rgba(37, 99, 235, 0.22);
  color: #f1f5f9;
  border-color: rgba(96, 165, 250, 0.26);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.22);
}

/* ---- 助手消息卡片 ---- */
.msg__card {
  padding: 2px 0;
}

/* 流式期临时错误：暖珊瑚左竖条 + 柔杏底，避免刺眼粉红 */
.msg__card--err {
  position: relative;
  background: #fff9f6;
  border: 1px solid rgba(217, 119, 87, 0.24);
  border-left: 3px solid #d97757;
  border-radius: 12px;
  padding: 14px 18px;
  color: #9a3412;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04), 0 4px 12px rgba(217, 119, 87, 0.06);
  animation: errEnter 0.28s cubic-bezier(0.2, 0.7, 0.2, 1) both;
}
:root[data-theme='dark'] .msg__card--err {
  background: rgba(217, 119, 87, 0.1);
  border-color: rgba(232, 146, 117, 0.24);
  border-left-color: #e89275;
  color: #fdba9f;
}

/* ---- 消息操作条 ----
   默认隐藏、悬停浮现，并轻微下移淡入——常驻会持续占用视线，
   而这类操作的使用频率远低于阅读正文。 */
.msg__ops {
  display: flex;
  flex-wrap: wrap;
  gap: 2px;
  margin-top: 0;
  margin-left: -8px;
  opacity: 0;
  transform: translateY(-4px);
  transition: opacity 0.22s, transform 0.22s;
}
.msg:hover .msg__ops,
.msg:focus-within .msg__ops {
  opacity: 1;
  transform: none;
}
@media (hover: none) {
  /* 触屏没有悬停，操作条直接常驻，否则永远点不到 */
  .msg__ops { opacity: 1; transform: none; }
}

.op-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 8px;
  border-radius: 999px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--text3);
  font-size: 0.72rem;
  transition: background-color 0.18s, color 0.18s, border-color 0.18s;
}
.op-btn:hover {
  background: var(--panel2);
  border-color: var(--border);
  color: var(--text);
}
.op-btn--accent {
  color: var(--prim);
  font-weight: 600;
}
.op-btn--accent:hover {
  background: var(--primary-soft);
  border-color: var(--blue-300);
  color: var(--prim);
}

/* ---- 思考过程 ---- */
.reason {
  border: 1px solid rgba(15, 23, 42, 0.06);
  border-left: 3px solid #d69e2e;
  background: #ffffff;
  border-radius: 12px;
  padding: 11px 16px;
  font-size: 0.82rem;
  color: var(--text2);
  max-width: min(640px, 100%);
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.03);
}
:root[data-theme='dark'] .reason {
  background: #162436;
  border-color: rgba(255, 255, 255, 0.07);
  border-left-color: #fbbf24;
}
.reason summary {
  cursor: pointer;
  font-weight: 650;
  display: flex;
  align-items: center;
  gap: 7px;
  list-style: none;
}
.reason summary::-webkit-details-marker { display: none; }
.reason__dot { width: 6px; height: 6px; border-radius: 50%; background: var(--warn); flex-shrink: 0; }
.reason__len { margin-left: auto; font-size: 0.7rem; color: var(--text3); font-weight: 400; }
.reason p { margin-top: 8px; white-space: pre-wrap; line-height: 1.7; }

/*
 * Markdown 相关样式已随 v-html 渲染一并移除。
 * 助手消息改由 MessageBody 组件渲染，其样式封装在该组件内（scoped），
 * 这里再留一份 .md-body 规则只会成为永远不会命中的死代码。
 */

/* ---- 等待状态：呼吸光效 + 柔和骨架预览 ---- */
.waiting {
  display: flex;
  flex-direction: column;
  gap: 11px;
  width: min(340px, 100%);
  padding: 15px 18px;
  background: #ffffff;
  border: 1px solid rgba(15, 23, 42, 0.06);
  border-radius: 14px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04), 0 4px 12px rgba(0, 0, 0, 0.03);
}
:root[data-theme='dark'] .waiting {
  background: #162436;
  border-color: rgba(255, 255, 255, 0.08);
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.28);
}
.waiting__head {
  display: inline-flex;
  align-items: center;
  gap: 10px;
}
.waiting__glow {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: #2563eb;
  flex-shrink: 0;
  box-shadow: 0 0 0 0 rgba(37, 99, 235, 0.4);
  animation: waitPulse 1.6s ease-out infinite;
}
:root[data-theme='dark'] .waiting__glow {
  background: #60a5fa;
  box-shadow: 0 0 0 0 rgba(96, 165, 250, 0.45);
}
.waiting__text {
  font-size: 0.84rem;
  color: var(--text2);
  font-weight: 550;
  animation: waitFade 1.8s ease-in-out infinite;
}
.waiting__bars {
  display: flex;
  flex-direction: column;
  gap: 7px;
}
.waiting__bar {
  display: block;
  height: 7px;
  border-radius: 99px;
  background: linear-gradient(90deg, rgba(15, 23, 42, 0.05) 25%, rgba(37, 99, 235, 0.11) 50%, rgba(15, 23, 42, 0.05) 75%);
  background-size: 240% 100%;
  animation: waitShimmer 1.6s ease-in-out infinite;
}
:root[data-theme='dark'] .waiting__bar {
  background: linear-gradient(90deg, rgba(255, 255, 255, 0.05) 25%, rgba(96, 165, 250, 0.18) 50%, rgba(255, 255, 255, 0.05) 75%);
  background-size: 240% 100%;
}
.waiting__bar--lg { width: 88%; }
.waiting__bar--sm { width: 58%; animation-delay: 0.16s; }

@keyframes waitPulse {
  0% { box-shadow: 0 0 0 0 rgba(37, 99, 235, 0.36); }
  70% { box-shadow: 0 0 0 8px rgba(37, 99, 235, 0); }
  100% { box-shadow: 0 0 0 0 rgba(37, 99, 235, 0); }
}
@keyframes waitFade {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.62; }
}
@keyframes waitShimmer {
  0% { background-position: 100% 50%; }
  100% { background-position: -100% 50%; }
}
@keyframes errEnter {
  0% { opacity: 0; transform: translateY(6px); }
  65% { opacity: 1; transform: translateX(-2px); }
  85% { transform: translateX(1.5px); }
  100% { opacity: 1; transform: none; }
}
@media (prefers-reduced-motion: reduce) {
  .waiting__glow,
  .waiting__text,
  .waiting__bar,
  .msg__error,
  .msg__card--err { animation: none; }
}

@media (max-width: 860px) {
  .chat-stream { gap: 22px; }
  .msg--user .msg__col { max-width: 86%; }
}

/* ---- 友好错误卡：暖珊瑚/杏色左竖条 + 细腻阴影 + 淡入轻震 ---- */
.msg__error {
  display: flex;
  gap: 14px;
  padding: 18px 20px;
  border-radius: 14px;
  background: #fff9f6;
  border: 1px solid rgba(217, 119, 87, 0.24);
  border-left: 3.5px solid #d97757;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04), 0 4px 12px rgba(217, 119, 87, 0.06);
  animation: errEnter 0.32s cubic-bezier(0.2, 0.7, 0.2, 1) both;
  transition: transform 0.2s ease, box-shadow 0.2s ease;
}
.msg__error:hover {
  transform: translateY(-1px);
  box-shadow: 0 4px 10px rgba(0, 0, 0, 0.05), 0 10px 22px rgba(217, 119, 87, 0.08);
}
:root[data-theme='dark'] .msg__error {
  background: rgba(217, 119, 87, 0.09);
  border-color: rgba(232, 146, 117, 0.22);
  border-left-color: #e89275;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.28);
}
.msg__error-icon {
  flex-shrink: 0;
  display: grid;
  place-items: center;
  width: 24px;
  height: 24px;
  margin-top: 1px;
  border-radius: 8px;
  background: rgba(217, 119, 87, 0.14);
  color: #c25737;
  font-size: 0.82rem;
  font-weight: 800;
  line-height: 1;
}
:root[data-theme='dark'] .msg__error-icon {
  background: rgba(232, 146, 117, 0.18);
  color: #f3a68b;
}
.msg__error-body { min-width: 0; flex: 1; }
.msg__error-title {
  font-size: 0.94rem;
  font-weight: 650;
  color: var(--text);
  line-height: 1.5;
}
.msg__error-desc {
  margin-top: 4px;
  font-size: 0.84rem;
  line-height: 1.68;
  color: var(--text2);
}
.msg__error-acts {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px 16px;
  margin-top: 14px;
}
.msg__error-retry {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 7px 16px;
  border-radius: 10px;
  background: linear-gradient(180deg, #2563eb 0%, #1d4ed8 100%);
  color: #fff;
  font-size: 0.8rem;
  font-weight: 600;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.18),
    0 2px 6px rgba(30, 64, 175, 0.22);
  transition: transform 0.18s, box-shadow 0.18s, background 0.18s, opacity 0.18s;
}
.msg__error-retry:hover:not(:disabled) {
  background: linear-gradient(180deg, #1d4ed8 0%, #1e40af 100%);
  transform: translateY(-1px);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.22),
    0 6px 14px rgba(30, 64, 175, 0.28);
}
.msg__error-retry:disabled { opacity: 0.55; cursor: not-allowed; }
.msg__error-detail { font-size: 0.76rem; color: var(--text3); }
.msg__error-detail summary {
  cursor: pointer;
  list-style: none;
  user-select: none;
}
.msg__error-detail summary::-webkit-details-marker { display: none; }
.msg__error-detail summary:hover { color: var(--text2); text-decoration: underline; }
.msg__error-detail pre {
  margin: 8px 0 0;
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--panel2);
  border: 1px solid var(--hairline);
  font-family: var(--mono);
  font-size: 0.7rem;
  line-height: 1.6;
  color: var(--text3);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  max-height: 180px;
  overflow-y: auto;
}
</style>
