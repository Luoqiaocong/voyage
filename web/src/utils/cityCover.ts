/**
 * 目的地封面解析：有精选实景图时用照片，其余城市用优雅的主题纹理 + 城市大字兜底。
 * 保证任意冷门目的地都不会出现裂图或千篇一律的占位图。
 */

export interface CityCover {
  image: string | null
  alt: string
  /** 无图兜底时的渐变背景 */
  gradient: string
  /** 无图兜底时展示的简短城市名 */
  label: string
  /** 无图兜底时的副标（如地区/旅行气质） */
  sublabel: string
}

const PHOTO_RULES: { keys: string[]; image: string; alt: string }[] = [
  { keys: ['长城', '慕田峪', '八达岭'], image: '/scenes/beijing-greatwall.jpg', alt: '北京长城' },
  { keys: ['胡同', '前门', '南锣鼓巷'], image: '/scenes/beijing-hutong.jpg', alt: '北京胡同' },
  { keys: ['北京', '故宫', '颐和园', '天安门'], image: '/scenes/beijing-palace.jpg', alt: '北京故宫' },
  { keys: ['大理', '洱海', '苍山'], image: '/scenes/dali-erhai.jpg', alt: '大理洱海' },
  { keys: ['杭州', '西湖', '灵隐'], image: '/scenes/hangzhou-westlake.jpg', alt: '杭州西湖' },
  { keys: ['成都', '锦里', '宽窄', '火锅', '四川'], image: '/scenes/chengdu-food.jpg', alt: '成都美食街' },
  { keys: ['昆明', '滇池', '云南'], image: '/scenes/kunming-dianchi.jpg', alt: '昆明滇池' },
  { keys: ['桂林', '漓江', '阳朔'], image: '/scenes/hero-guilin.jpg', alt: '桂林漓江' },
  { keys: ['丽江', '玉龙雪山', '蓝月谷', '束河'], image: '/scenes/hero-lijiang.jpg', alt: '丽江古城与玉龙雪山' },
  { keys: ['厦门', '鼓浪屿', '曾厝垵'], image: '/scenes/hero-xiamen.jpg', alt: '厦门鼓浪屿' },
]

const FALLBACK_GRADIENTS: { gradient: string; sublabel: string }[] = [
  {
    gradient:
      'radial-gradient(220px 150px at 82% 12%, rgba(255,255,255,0.30), transparent 62%), radial-gradient(300px 200px at 8% 96%, rgba(255,255,255,0.18), transparent 60%), linear-gradient(140deg, #0f766e, #155e75 58%, #1d4ed8)',
    sublabel: 'VOYAGE TRIP',
  },
  {
    gradient:
      'radial-gradient(220px 150px at 80% 15%, rgba(255,255,255,0.28), transparent 62%), radial-gradient(280px 180px at 10% 95%, rgba(255,255,255,0.16), transparent 60%), linear-gradient(140deg, #1e3a8a, #1d4ed8 55%, #0284c7)',
    sublabel: 'VOYAGE ROUTE',
  },
  {
    gradient:
      'radial-gradient(220px 150px at 82% 14%, rgba(255,255,255,0.26), transparent 62%), radial-gradient(280px 180px at 10% 94%, rgba(255,255,255,0.16), transparent 60%), linear-gradient(140deg, #0f4c5c, #1d6fe0 60%, #0ea5e9)',
    sublabel: 'VOYAGE JOURNEY',
  },
  {
    gradient:
      'radial-gradient(220px 150px at 84% 14%, rgba(255,255,255,0.28), transparent 62%), radial-gradient(280px 180px at 10% 92%, rgba(255,255,255,0.18), transparent 60%), linear-gradient(140deg, #334155, #1e40af 58%, #0369a1)',
    sublabel: 'VOYAGE GUIDE',
  },
]

function hashIndex(text: string, mod: number): number {
  let h = 0
  for (let i = 0; i < text.length; i++) {
    h = (h * 31 + text.charCodeAt(i)) >>> 0
  }
  return h % mod
}

export function resolveCityCover(destination?: string | null, extraText?: string | null): CityCover {
  const dest = (destination || '').trim()
  const hay = `${dest} ${extraText || ''}`

  for (const rule of PHOTO_RULES) {
    if (rule.keys.some((k) => hay.includes(k))) {
      return {
        image: rule.image,
        alt: rule.alt,
        gradient: FALLBACK_GRADIENTS[0].gradient,
        label: dest || '旅程',
        sublabel: 'VOYAGE TRIP',
      }
    }
  }

  const shortLabel = (dest || '探索旅程').replace(/[省市区县]$/, '').slice(0, 4)
  const palette = FALLBACK_GRADIENTS[hashIndex(shortLabel, FALLBACK_GRADIENTS.length)]
  return {
    image: null,
    alt: dest || '目的地封面',
    gradient: palette.gradient,
    label: shortLabel,
    sublabel: palette.sublabel,
  }
}

/** 根据活动名称/描述猜测是否有对应精选景图 */
export function resolveActivityPhoto(text: string): { image: string; alt: string } | null {
  for (const rule of PHOTO_RULES) {
    if (rule.keys.some((k) => text.includes(k))) {
      return { image: rule.image, alt: rule.alt }
    }
  }
  return null
}
