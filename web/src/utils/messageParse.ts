/**
 * 助手消息的 markdown 解析（纯函数，无 Vue 依赖，便于单测）。
 *
 * 设计出发点：普通 AI 聊天界面把回复原样当纯文本渲染，用户看到满屏
 * `**` 与 `-`，像在读 markdown 源码。旅行顾问不会那样给方案——他会分小节、
 * 列条目、把关键信息（名称、价格、时段）挑出来。
 *
 * 解析规则照**真实回复样本**定，不是照 markdown 规范猜的。
 * 实测 3 条真实回复的共同特征：
 *   - 无序列表 3/3
 *   - 「**粗体**」独占一行作小节标题 3/3
 *   - emoji 图标 3/3
 *   - 列表项普遍是「**名称**：描述」的推荐卡形态
 * 故「整行粗体 = 小节标题」这条规则是重点，它不是标准 markdown 写法，
 * 但在这套提示词下是模型的主要小标题形态。
 */

export type BlockKind =
  | 'heading'
  | 'list'
  | 'itinerary'
  | 'para'
  | 'tip'
  | 'quote'
  | 'divider'
  | 'table'

export interface ListItem {
  /** 条目标题（来自 **粗体** 前缀或「名称：」的前半段） */
  title: string
  /** 条目说明 */
  desc: string
  /** 条目自带的 emoji 图标 */
  icon: string
}

export interface ItineraryDay {
  no: string
  theme: string
  slots: string[]
}

/** 表格数据。模型常把车次、票价、天气这类多列信息写成 markdown 表格。 */
export interface TableData {
  /** 表头单元格（原始文本，可能含行内标记，渲染时再切 spans） */
  headers: string[]
  /** 数据行 */
  rows: string[][]
}

export interface Block {
  kind: BlockKind
  text: string
  level?: number
  items?: ListItem[]
  days?: ItineraryDay[]
  table?: TableData
}

/** 行首 emoji / 装饰符号 */
const LEAD_ICON = /^[\p{Extended_Pictographic}\uFE0F\u200D]+\s*/u

/** 提示类段落的开头词 */
export const TIP_LEAD =
  /^(?:提醒|注意|温馨提示|小贴士|建议|贴士|划重点|说明|注：|⚠️|💡)/

/** 行程特征：Day N / 第 N 天 / D1 */
export const DAY_RE = /(?:day\s*(\d+)|第\s*([一二三四五六七八九十\d]+)\s*天|d(\d+))/i

/** 时段词 */
export const SLOT_RE = /(上午|下午|晚上|傍晚|清晨|中午|早上)/

/**
 * 表格分隔行：`| --- | :---: | ---: |`（对齐标记可有可无）。
 *
 * 这一行是 markdown 表格的**判定依据** —— 只有「表头 + 分隔行 + 数据行」
 * 才是表格。仅凭某行含 `|` 就判定会把「A | B」这类正文误当成表格。
 */
export const TABLE_SEP_RE = /^\s*\|?\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)*\|?\s*$/

/** 该行是否可能是表格行 */
export function looksLikeTableRow(line: string): boolean {
  const t = line.trim()
  if (!t.includes('|')) return false
  // 至少两个竖线才算「多列」。
  //
  // 原先还要求以竖线开头或结尾，但 markdown 表格**允许省略外层竖线**
  // （`车次 | 出发 | 二等座` 是合法写法），那个条件会漏掉这类表格。
  // 真正的防线是「下一行必须是分隔行」——只在含竖线就判定才会误伤正文，
  // 而「北京 | 上海」这类正文只有一个竖线，两个竖线以上基本不会出现在散句里。
  return (t.match(/\|/g) || []).length >= 2
}

/** 按竖线切分单元格；去掉首尾空cell（来自行首/行尾的竖线） */
export function splitTableRow(line: string): string[] {
  let t = line.trim()
  if (t.startsWith('|')) t = t.slice(1)
  if (t.endsWith('|')) t = t.slice(0, -1)
  return t.split('|').map((c) => c.trim())
}

/** 去掉行内 markdown 标记，留下纯文本 */
export function stripInline(s: string): string {
  return s
    .replace(/\*\*(.+?)\*\*/g, '$1')
    .replace(/(^|[^*])\*([^*\n]+)\*/g, '$1$2')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .trim()
}

/**
 * 把一条列表项拆成「标题 + 说明」。
 *
 * 真实形态：
 *   **全季酒店（湖滨店）**：位置核心，出门就是湖滨步行街
 *   **杭州君悦、杭州四季**：多备有儿童备品
 *   🏨 中端之选（约 500–800 元/晚）——亲子性价比首选
 */
export function splitItem(raw: string): ListItem {
  let s = raw.trim()
  let icon = ''
  const im = s.match(LEAD_ICON)
  if (im) {
    icon = im[0].trim()
    s = s.slice(im[0].length)
  }

  const bold = s.match(/^\*\*(.+?)\*\*\s*[:：]\s*(.+)$/s)
  if (bold) return { title: stripInline(bold[1]), desc: bold[2].trim(), icon }

  const onlyBold = s.match(/^\*\*(.+?)\*\*\s*$/)
  if (onlyBold) return { title: stripInline(onlyBold[1]), desc: '', icon }

  const colon = s.match(/^([^：:]{2,24})\s*[:：]\s*(.+)$/s)
  if (colon) return { title: stripInline(colon[1]), desc: colon[2].trim(), icon }

  return { title: '', desc: s.trim(), icon }
}

/** 一批列表项是否构成行程（含天数或时段，且条目不少于 2 条） */
export function looksLikeItinerary(items: string[], whole: string): boolean {
  if (items.length < 2) return false
  const hasDay = DAY_RE.test(whole)
  const slotCount = (whole.match(new RegExp(SLOT_RE.source, 'g')) || []).length
  // 需要「有明确天数」或「时段出现 2 次以上」才算行程，
  // 否则任何提到「下午」的普通建议都会被误判
  return hasDay || slotCount >= 2
}

/** 把行程条目按天分组 */
export function groupByDay(items: string[]): ItineraryDay[] {
  const groups: ItineraryDay[] = []
  let cur: ItineraryDay | null = null
  let seq = 1

  for (const raw of items) {
    const line = stripInline(raw)
    /*
     * 匹配「Day 1 市区文化」「第 2 天：都江堰」「D3 返程」等开头。
     * 天数可能是阿拉伯数字或中文数字，主题可能没有。
     * 用非捕获组拼装，保证分组编号与下面取值一一对应。
     */
    const m = line.match(
      /^(?:day\s*(\d+)|第\s*([一二三四五六七八九十\d]+)\s*天|d(\d+))\s*[:：、\-—]*\s*(.*)$/i
    )
    if (m) {
      const no = m[1] || m[2] || m[3] || String(seq)
      cur = { no: `Day ${no}`, theme: (m[4] || '').trim(), slots: [] }
      groups.push(cur)
      seq += 1
      continue
    }
    if (!cur) {
      cur = { no: `Day ${seq}`, theme: '', slots: [] }
      groups.push(cur)
      seq += 1
    }
    if (line) cur.slots.push(line)
  }
  return groups.filter((g) => g.slots.length || g.theme)
}

/**
 * 主解析：markdown 文本 → 块数组。
 *
 * 用索引扫描而非逐行 for-of，是因为处理空行时需要**向前看一行**：
 * 模型常在「天数标题 + 条目」之间夹空行，
 *
 *     **Day 1 市区文化**
 *
 *     - 上午：宽窄巷子
 *
 *     **Day 2 都江堰**
 *
 * 若见到空行就结算列表，每个 Day 都会成为独立块。
 * 但空行也可能真的表示分段（例如「中端之选」与「高端之选」之间），
 * 所以不能一律忽略——必须看空行之后的那一行是否延续同一列表。
 */
export function parseMessage(src: string): Block[] {
  const lines = src.replace(/\r\n/g, '\n').split('\n')
  const blocks: Block[] = []
  let para: string[] = []
  let listBuf: string[] = []

  const flushPara = () => {
    const t = para.join(' ').trim()
    para = []
    if (!t) return
    if (TIP_LEAD.test(t)) {
      const lead = t.match(TIP_LEAD)?.[0] ?? ''
      // 保留行内标记（**粗体**/链接/代码），由渲染层 toSpans 切分；
      // 在这里 stripInline 会把粗体语义一起抹掉，段落里就永远没有加粗。
      blocks.push({ kind: 'tip', text: t.slice(lead.length).replace(/^[：:]\s*/, '').trim() })
    } else {
      blocks.push({ kind: 'para', text: t })
    }
  }

  const flushList = () => {
    if (!listBuf.length) return
    const whole = listBuf.join('\n')
    if (looksLikeItinerary(listBuf, whole)) {
      blocks.push({ kind: 'itinerary', text: '', days: groupByDay(listBuf) })
    } else {
      blocks.push({ kind: 'list', text: '', items: listBuf.map(splitItem) })
    }
    listBuf = []
  }

  /** 整行被粗体包裹时的内部文本 */
  const boldInner = (line: string): string | null => {
    const m = line.match(/^\s*\*\*(.+?)\*\*\s*[:：]?\s*$/)
    return m ? stripInline(m[1]) : null
  }

  /** 该行是否延续列表语义（列表项，或天数小标题） */
  const continuesList = (line: string): boolean => {
    if (/^\s*(?:[-*+]|\d+[.、])\s+/.test(line)) return true
    const inner = boldInner(line)
    return inner !== null && DAY_RE.test(inner)
  }

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i].trimEnd()

    // ---- 空行：看下一行决定是分段还是列表内的间隔 ----
    if (!line.trim()) {
      flushPara()
      if (listBuf.length) {
        // 找到下一个非空行
        let j = i + 1
        while (j < lines.length && !lines[j].trim()) j++
        const next = j < lines.length ? lines[j] : ''
        // 下一行仍属同一列表（含天数标题）→ 不结算，保留缓冲
        if (next && continuesList(next)) continue
      }
      flushList()
      continue
    }

    // ---- 天数小标题：并入列表，不结算 ----
    const inner = boldInner(line)
    if (inner !== null && DAY_RE.test(inner)) {
      flushPara()
      listBuf.push(line.trim())
      continue
    }

    // ---- 分隔线 ----
    if (/^\s*(?:-{3,}|\*{3,}|_{3,})\s*$/.test(line)) {
      flushList()
      flushPara()
      blocks.push({ kind: 'divider', text: '' })
      continue
    }

    // ---- # 标题 ----
    const h = line.match(/^\s*(#{1,4})\s+(.*)$/)
    if (h) {
      flushList()
      flushPara()
      blocks.push({ kind: 'heading', text: stripInline(h[2]), level: h[1].length })
      continue
    }

    // ---- 表格：表头 + 分隔行 + 若干数据行 ----
    //
    // 模型在给车次、票价、天气这类多列信息时会写 markdown 表格。
    // 原先解析器不认表格，那些行落进「普通段落」，配合 pre-wrap 渲染成
    // 一堆竖线与短横线的原始文本 —— 用户看到的就是「很乱」。
    //
    // 判定必须要求**分隔行**存在（|---|---|），不能只看含竖线：
    // 「北京 | 上海」这类正文里也可能有竖线，误判会把正文变成表格。
    if (
      looksLikeTableRow(line) &&
      i + 1 < lines.length &&
      TABLE_SEP_RE.test(lines[i + 1])
    ) {
      flushList()
      flushPara()

      const headers = splitTableRow(line)
      const rows: string[][] = []
      // 从分隔行的下一行开始收集数据行，直到不再是表格行或遇到空行
      let j = i + 2
      while (j < lines.length) {
        const cur = lines[j]
        if (!cur.trim() || !looksLikeTableRow(cur)) break
        const cells = splitTableRow(cur)
        // 列数与表头不一致时按表头宽度补齐/截断 —— 模型偶尔会多写或少写竖线，
        // 不补齐会让渲染出来的表格错位，比缺一格更难读
        if (cells.length < headers.length) {
          while (cells.length < headers.length) cells.push('')
        } else if (cells.length > headers.length) {
          cells.length = headers.length
        }
        rows.push(cells)
        j++
      }

      blocks.push({ kind: 'table', text: '', table: { headers, rows } })
      i = j - 1   // 跳过已消费的行（循环会再 +1）
      continue
    }

    // ---- 引用块：> 开头的连续行 ----
    // 模型常用「> 📌 预约提醒：…」给重点提醒。原先不认引用，
    // 「>」原样露出在正文里，看起来像 markdown 源码没渲染。
    if (/^\s*>\s?/.test(line)) {
      flushList()
      flushPara()
      const quoted: string[] = []
      let j = i
      while (j < lines.length && /^\s*>\s?/.test(lines[j])) {
        quoted.push(lines[j].replace(/^\s*>\s?/, '').trim())
        j++
      }
      const text = quoted.filter(Boolean).join(' ')
      // 带提醒语义的引用归入提示块（金色），其余作普通引用（左边线）
      if (TIP_LEAD.test(text) || /^[📌⚠️💡]/.test(text)) {
        const lead = text.match(TIP_LEAD)?.[0] ?? ''
        blocks.push({ kind: 'tip', text: text.slice(lead.length).replace(/^[：:]\s*/, '').trim() })
      } else if (text) {
        blocks.push({ kind: 'quote', text })
      }
      i = j - 1
      continue
    }

    // ---- 列表项 ----
    const li = line.match(/^\s*(?:[-*+]|\d+[.、])\s+(.*)$/)
    if (li) {
      flushPara()
      listBuf.push(li[1])
      continue
    }

    // ---- 其它整行粗体 → 小节标题 ----
    if (inner !== null) {
      flushList()
      flushPara()
      blocks.push({ kind: 'heading', text: inner, level: 3 })
      continue
    }

    // ---- 普通文本 ----
    flushList()
    para.push(line.trim())
  }
  flushList()
  flushPara()
  return blocks
}

/** 行内富文本切片：粗体 / 链接 / 行内代码，用于渲染富文本 */
export interface Span {
  bold: boolean
  text: string
  /** 链接地址；只接受 http/https，其余协议一律当纯文本（防 javascript: 注入） */
  href?: string
  /** 行内代码 */
  code?: boolean
}

export function toSpans(s: string): Span[] {
  const out: Span[] = []
  const re = /\*\*(.+?)\*\*|\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)|`([^`]+)`/g
  let last = 0
  let m: RegExpExecArray | null
  while ((m = re.exec(s))) {
    if (m.index > last) out.push({ bold: false, text: s.slice(last, m.index) })
    if (m[1] !== undefined) out.push({ bold: true, text: stripInline(m[1]) })
    else if (m[2] !== undefined) out.push({ bold: false, text: m[2], href: m[3] })
    else out.push({ bold: false, text: m[4], code: true })
    last = m.index + m[0].length
  }
  if (last < s.length) out.push({ bold: false, text: s.slice(last) })
  return out.length ? out : [{ bold: false, text: s }]
}

/* ==================== 按时段归组 ==================== */

/** 时段顺序：上午 → 下午 → 晚上 */
export const SLOT_ORDER = ['morning', 'afternoon', 'evening'] as const

export const SLOT_TEXT: Record<string, string> = {
  morning: '上午',
  afternoon: '下午',
  evening: '晚上',
}

/** 中文时段词 → 规范时段键 */
const CN_SLOT_TO_KEY: Record<string, string> = {
  上午: 'morning', 早上: 'morning', 清晨: 'morning',
  下午: 'afternoon', 中午: 'afternoon',
  晚上: 'evening', 傍晚: 'evening', 夜间: 'evening',
}

/** 把任意写法归一成 morning / afternoon / evening；认不出返回 undefined */
export function normalizeSlot(raw?: string | null): string | undefined {
  if (!raw) return undefined
  const s = String(raw).trim().toLowerCase()
  if (s in SLOT_TEXT) return s
  for (const [cn, key] of Object.entries(CN_SLOT_TO_KEY)) {
    if (s.includes(cn)) return key
  }
  return undefined
}

/**
 * 从一段文字里识别时段。
 * 用于对话中解析出的行程片段——那里的文本形如「上午：宽窄巷子，免费」，
 * 没有结构化字段，只能从字面识别。
 */
export function detectSlot(text: string): string | undefined {
  const m = text.match(SLOT_RE)
  return m ? normalizeSlot(m[1]) : undefined
}

/**
 * 去掉条目开头的时段词与紧随的分隔符。
 *
 * 归组后时段已作为分组标题出现，条目里再带一次「上午：」就是重复：
 *     上午
 *       上午：宽窄巷子，免费     ← 又一次「上午」
 * 故渲染前剥掉。只处理**开头**的时段词，句中出现的保留
 * （如「下午茶」这类词不能被误删）。
 */
export function stripSlotPrefix(text: string): string {
  return text
    .replace(/^\s*(?:上午|下午|晚上|傍晚|清晨|中午|早上|夜间)\s*[:：、,，\-—]*\s*/, '')
    .trim()
}

export interface SlotGroup<T> {
  /** morning / afternoon / evening；认不出时段时为 undefined */
  slot?: string
  /** 显示用标题，如「上午」；无时段时为空串 */
  label: string
  items: T[]
}

/**
 * 把条目按时段归组，并**保持原有顺序**。
 *
 * 为什么需要：原先每条活动前面都挂一个「上午/下午/晚上」标签，而一天内
 * 常有多条属于同一时段，同一个词于是重复出现好几次——真正的内容
 * （去哪、做什么）反而被这些重复标签淹没。归组后时段只作为分组标题
 * 出现一次，条目直接铺开。
 *
 * 归组规则：
 *  - 只与**紧邻的上一组**合并，从而不改变原有顺序语义
 *  - 认不出时段的条目不硬塞进相邻组（塞错比不分组更糟）
 *  - 相同时段不连续出现时（上午→下午→上午）各自成组，不重排
 *
 * 做成泛型的原因：行程详情页用结构化的 ItineraryActivity[]，
 * 对话页用从文本解析出的字符串，两者需要同一套归组语义。
 */
export function groupBySlot<T>(
  items: T[],
  getSlot: (item: T) => string | undefined,
): SlotGroup<T>[] {
  const groups: SlotGroup<T>[] = []
  for (const item of items) {
    const key = normalizeSlot(getSlot(item))
    const last = groups[groups.length - 1]
    if (last && last.slot === key) {
      last.items.push(item)
      continue
    }
    groups.push({ slot: key, label: key ? SLOT_TEXT[key] : '', items: [item] })
  }
  return groups
}

/**
 * 把时段组按「上午 → 下午 → 晚上」重排。
 *
 * 与 groupBySlot 的「保持原序」是两种策略，按场景选用：
 *  - 对话里解析出的片段：顺序往往就是模型给出的合理安排，保持原序
 *  - 行程详情页：数据是结构化的，按时间排序更符合阅读预期
 * 无时段的组排在最后，不打断有明确时段的安排。
 */
export function sortGroupsBySlot<T>(groups: SlotGroup<T>[]): SlotGroup<T>[] {
  const rank = (g: SlotGroup<T>) =>
    g.slot ? SLOT_ORDER.indexOf(g.slot as (typeof SLOT_ORDER)[number]) : 99
  return [...groups].sort((a, b) => {
    const ia = rank(a)
    const ib = rank(b)
    return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib)
  })
}
