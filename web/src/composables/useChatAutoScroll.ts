import { nextTick, onUnmounted, ref, type Ref } from 'vue'

/**
 * 对话流的「自动跟随」行为。
 *
 * 从 ChatView 抽出：这段逻辑自成一体（只依赖滚动容器本身），
 * 且夹杂了大段「为什么这么写」的说明，继续留在 3700 行的视图里
 * 会淹没在其它状态中。视图只需把容器的 ref 传进来，再拿去绑定事件。
 *
 * @param scrollEl 消息区滚动容器的 ref
 */
export function useChatAutoScroll(scrollEl: Ref<HTMLElement | null>) {
  /**
   * 用户是否**主动**滚离了底部。
   *
   * 它同时决定两件事：「要不要自动跟随流式输出」与「是否显示回到底部按钮」。
   *
   * ## 为什么必须是「用户意图」而不是「容器位置」
   *
   * 原实现是在容器的 scroll 事件里按间距判断（gap > 80px 即视为离开底部），
   * 看起来合理，但**在流式输出下必然失效**：
   *
   *   AI 每吐一段字，内容就变长 → 容器位置被动改变 → 触发 scroll 事件
   *   → 重新计算 gap → 一旦落回 80px 内就把本标志置回 false
   *   → 自动跟随恢复 → 用户刚拉上去又被拽回底部
   *
   * 也就是说，用户想往上读时，只要 AI 还在输出，就永远「甩不掉」底部。
   *
   * 现在改为：**只有用户的滚动动作才能把它置为 true**（滚轮向上、触摸下拉、
   * 键盘上翻）。程序性的内容增长不再影响它。
   * 复位只发生在两个明确的时刻：用户点「回到底部」、或用户发送新消息。
   */
  const awayFromBottom = ref(false)

  /** 距底部多少像素内仍视为「在底部」（仅用于判断按钮显隐，不再用于自动复位） */
  const NEAR_BOTTOM_PX = 80

  /** 上一次观察到的 scrollTop，用于识别「用户主动上滑」 */
  let lastScrollTop = 0

  /**
   * 程序性滚动保护截止时间戳（ms）。
   *
   * 发送新消息 / 切换会话的瞬间，输入区会从多行缩回单行、历史消息操作条会隐藏，
   * 容器 clientHeight/scrollHeight 变化会让浏览器被动夹小 scrollTop，触发 scroll 事件。
   * 在这个短暂窗口内忽略 scrollTop 变小，避免程序把自己误判为「用户往上拉」。
   * 一旦用户真的触发滚轮/触摸/键盘上翻，立即清零退出保护。
   */
  let programmaticUntil = 0

  /** jumpToBottom 的补正定时器句柄；卸载时需清理，避免作用于已销毁组件 */
  let jumpTimer: number | null = null

  function clearJumpTimer() {
    if (jumpTimer !== null) {
      window.clearTimeout(jumpTimer)
      jumpTimer = null
    }
  }

  onUnmounted(clearJumpTimer)

  function snapBottom(el: HTMLElement) {
    el.scrollTop = el.scrollHeight
    lastScrollTop = el.scrollTop
  }

  /**
   * 容器滚动时维护两件事：
   *   1. 识别**用户主动上滑**（位置相对上次变小）→ 停止自动跟随；
   *   2. 用户已滚回最底 → 恢复自动跟随。
   */
  function onStreamScroll() {
    const el = scrollEl.value
    if (!el) return
    const top = el.scrollTop
    const inProgrammaticWindow = performance.now() < programmaticUntil
    if (!inProgrammaticWindow && top < lastScrollTop - 2) {
      markUserScrolledUp()
    }
    lastScrollTop = top

    const gap = el.scrollHeight - top - el.clientHeight
    // 已到底（容差内）→ 视为用户回到了跟随状态
    if (awayFromBottom.value && gap <= NEAR_BOTTOM_PX) {
      awayFromBottom.value = false
    }
  }

  /** 用户往上滚 → 停止自动跟随并立即退出程序滚动保护 */
  function markUserScrolledUp() {
    programmaticUntil = 0
    clearJumpTimer()
    awayFromBottom.value = true
  }

  /** 滚轮：只认向上的滚动（往下滚交给 onStreamScroll 的到底复位） */
  function onWheelIntent(e: WheelEvent) {
    if (e.deltaY < 0) markUserScrolledUp()
  }

  let touchStartY: number | null = null
  function onTouchStartIntent(e: TouchEvent) {
    touchStartY = e.touches[0]?.clientY ?? null
  }
  /** 触摸：手指下拉（y 变大）表示在看上面的内容 */
  function onTouchMoveIntent(e: TouchEvent) {
    if (touchStartY === null) return
    const y = e.touches[0]?.clientY
    if (y === undefined) return
    if (y - touchStartY > 12) markUserScrolledUp()
  }

  /** 键盘：PageUp / 方向键上 / Home 都是「往上读」的明确意图（忽略输入框内编辑） */
  function onKeyIntent(e: KeyboardEvent) {
    const target = e.target as HTMLElement | null
    if (
      target &&
      (target.tagName === 'TEXTAREA' ||
        target.tagName === 'INPUT' ||
        target.tagName === 'SELECT' ||
        target.isContentEditable)
    ) {
      return
    }
    if (['PageUp', 'ArrowUp', 'Home'].includes(e.key)) markUserScrolledUp()
  }

  /**
   * 滚动到底部。
   *
   * @param smooth 是否平滑滚动
   * @param force  是否无视「用户已滚上去」强制拉到底
   *
   * 默认**只在用户本来就在底部时才自动跟随**；
   * 用户主动触发的操作（发送消息、切换会话）用 force 强制弹到底。
   */
  function scrollToBottom(smooth = false, force = false) {
    if (force) {
      clearJumpTimer()
      awayFromBottom.value = false
      programmaticUntil = performance.now() + 260
    } else if (awayFromBottom.value) {
      return
    }

    nextTick(() => {
      const el = scrollEl.value
      if (!el) return
      if (!force && awayFromBottom.value) return

      if (smooth) {
        programmaticUntil = Math.max(programmaticUntil, performance.now() + 420)
        el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' })
        awayFromBottom.value = false
        return
      }

      snapBottom(el)
      awayFromBottom.value = false

      /*
       * 瞬时滚动后跨两帧校正一次：
       *   · 发送时输入框清空收缩、历史消息操作条隐藏都会在布局后改变高度；
       *   · content-visibility 让未进入过视口的历史消息在展开后改变 scrollHeight。
       * 期间若用户主动上翻（awayFromBottom=true）则立刻放弃校正。
       */
      requestAnimationFrame(() => {
        const e2 = scrollEl.value
        if (!e2 || awayFromBottom.value) return
        snapBottom(e2)
        if (force) {
          requestAnimationFrame(() => {
            const e3 = scrollEl.value
            if (e3 && !awayFromBottom.value) snapBottom(e3)
          })
        }
      })
    })
  }

  /** 点箭头：回到底部并恢复自动跟随 */
  function jumpToBottom() {
    clearJumpTimer()
    awayFromBottom.value = false
    programmaticUntil = performance.now() + 460
    nextTick(() => {
      const el = scrollEl.value
      if (!el) return
      el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' })
      jumpTimer = window.setTimeout(() => {
        jumpTimer = null
        const e2 = scrollEl.value
        if (e2 && !awayFromBottom.value) {
          snapBottom(e2)
        }
      }, 420)
    })
  }

  return {
    awayFromBottom,
    onStreamScroll,
    onWheelIntent,
    onTouchStartIntent,
    onTouchMoveIntent,
    onKeyIntent,
    scrollToBottom,
    jumpToBottom
  }
}
