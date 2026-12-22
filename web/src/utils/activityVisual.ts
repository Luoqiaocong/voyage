import type { ItineraryActivity, ItineraryPlan } from '@/api/itinerary'

export type ActivityTone = 'attraction' | 'restaurant' | 'hotel' | 'transport' | 'rest'

export interface ActivitySymbol {
  emoji: string
  label: string
  tone: ActivityTone
}

/** 仅这三类活动展示高德真实 POI 实景图；交通/休整一律用语义符号，避免高铁贴风景图 */
export const PHOTO_KINDS = new Set<string>(['attraction', 'restaurant', 'hotel'])

/** 提取合法的高德实景图 HTTPS URL；非实景类型、空串或非法协议返回 null */
export function resolveActivityRealPhoto(
  act: Pick<ItineraryActivity, 'kind' | 'photo_url'>
): string | null {
  if (!PHOTO_KINDS.has(act.kind)) return null
  const raw = (act.photo_url ?? '').trim()
  if (!raw) return null
  if (raw.startsWith('http://')) return `https://${raw.slice('http://'.length)}`
  if (raw.startsWith('https://')) return raw
  return null
}

/** 根据活动类型与名称/描述解析语义 Emoji 兜底图标（无图或加载失败时展示） */
export function resolveActivitySymbol(
  act: Pick<ItineraryActivity, 'kind' | 'name' | 'description'>
): ActivitySymbol {
  const text = `${act.name || ''} ${act.description || ''}`

  switch (act.kind) {
    case 'transport': {
      if (/飞机|航班|机场|航站楼|登机|值机/.test(text)) {
        return { emoji: '✈️', label: '航班', tone: 'transport' }
      }
      if (/地铁|轻轨|轨交|\d+号线/.test(text)) {
        return { emoji: '🚇', label: '地铁', tone: 'transport' }
      }
      if (/高铁|动车|火车|列车|铁路|二等座|一等座|[GDCZTK]\d{1,4}/i.test(text)) {
        return { emoji: '🚄', label: '高铁', tone: 'transport' }
      }
      if (/轮渡|渡轮|游船|码头|船票|客船/.test(text)) {
        return { emoji: '⛴️', label: '船运', tone: 'transport' }
      }
      if (/公交|大巴|班车|客车|专线/.test(text)) {
        return { emoji: '🚌', label: '客运', tone: 'transport' }
      }
      return { emoji: '🚗', label: '交通', tone: 'transport' }
    }

    case 'restaurant': {
      if (/火锅|串串|麻辣烫|涮肉|铜锅/.test(text)) {
        return { emoji: '🍲', label: '火锅', tone: 'restaurant' }
      }
      if (/咖啡|茶馆|茶室|茶楼|下午茶|奶茶|饮品/.test(text)) {
        return { emoji: '🍵', label: '茶饮', tone: 'restaurant' }
      }
      if (/面馆|拉面|米线|米粉|馄饨|饺子|汤面|拌面/.test(text)) {
        return { emoji: '🍜', label: '面食', tone: 'restaurant' }
      }
      if (/烧烤|烤肉|烤鸭|海鲜|排骨|炸鸡|叫花鸡|东坡肉|牛排|鹅/.test(text)) {
        return { emoji: '🍗', label: '硬菜', tone: 'restaurant' }
      }
      if (/小吃|夜市|甜品|糕点|早茶|点心|糖水/.test(text)) {
        return { emoji: '🍢', label: '小吃', tone: 'restaurant' }
      }
      return { emoji: '🍽️', label: '美食', tone: 'restaurant' }
    }

    case 'hotel': {
      if (/民宿|客栈|青旅|山庄/.test(text)) {
        return { emoji: '🏡', label: '民宿', tone: 'hotel' }
      }
      return { emoji: '🏨', label: '住宿', tone: 'hotel' }
    }

    case 'rest': {
      if (/午休|回酒店|睡觉|休整/.test(text)) {
        return { emoji: '🛋️', label: '休整', tone: 'rest' }
      }
      return { emoji: '☕', label: '歇脚', tone: 'rest' }
    }

    default: {
      if (/博物|美术|展览|纪念馆|科技馆|故居|书院|印社|遗址/.test(text)) {
        return { emoji: '🏛️', label: '场馆', tone: 'attraction' }
      }
      if (/寺|庙|禅|庵|道观|塔|古刹|石窟|大佛/.test(text)) {
        return { emoji: '🛕', label: '古迹', tone: 'attraction' }
      }
      if (/乐园|动物园|植物园|海洋馆|游乐|迪士尼|环球/.test(text)) {
        return { emoji: '🎡', label: '乐园', tone: 'attraction' }
      }
      if (/步行街|老街|古镇|古城|夜市|夜景|广场|商圈|胡同|坊|巷/.test(text)) {
        return { emoji: '🏮', label: '街区', tone: 'attraction' }
      }
      if (/湖|山|峰|溪|瀑|公园|湿地|海|岛|江|河|林|谷|堤|桥|海滩/.test(text)) {
        return { emoji: '🏞️', label: '风光', tone: 'attraction' }
      }
      return { emoji: '📍', label: '景点', tone: 'attraction' }
    }
  }
}

/** 判断行程是否存在尚未补齐坐标或实景图的活动（触发一次懒加载 enrich-map） */
export function needsMapOrPhotoEnrich(plan: ItineraryPlan | null | undefined): boolean {
  if (!plan) return false
  const needs = (a: ItineraryActivity | null | undefined) => {
    if (!a || a.kind === 'rest') return false
    if (a.lng == null || a.lat == null) return true
    if (PHOTO_KINDS.has(a.kind) && a.photo_url == null) return true
    return false
  }
  if (needs(plan.accommodation)) return true
  return (plan.daily_plans ?? []).some((d) => (d.activities ?? []).some((a) => needs(a)))
}
