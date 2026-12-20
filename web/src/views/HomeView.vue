<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { useRotatingPlaceholder } from '@/composables/useTypewriter'
import { useVoiceInput } from '@/composables/useVoiceInput'
import { resolveCityCover } from '@/utils/cityCover'
import AppNavbar from '@/components/AppNavbar.vue'
import AppFooter from '@/components/AppFooter.vue'
import BackToTop from '@/components/BackToTop.vue'
import TravelIcon from '@/components/TravelIcon.vue'

const user = useUserStore()
const router = useRouter()

/* ==================== 1. Hero 输入与轮换占位 ==================== */
const PLACEHOLDER_SAMPLES = [
  '广州到北京 3 天，预算 3000，坐高铁',
  '大理洱海 5 天慢游，带父母节奏轻松点',
  '成都周末两日游，帮我看看天气和火锅推荐',
  '杭州西湖 2 天，想住湖边看日出',
  '西安 4 天，想拍古建筑，避开人挤人'
]

/*
 * 入场打字机只在首次访问播放：标题已是静态呈现，剩下的逐字动效只有
 * 输入框占位轮换。老用户每次回来都看它逐字打一遍是噪音，
 * 故用 localStorage 标记，第二次起直接静态显示第一条示例。
 */
const HERO_SEEN_KEY = 'voyage:home-hero-seen'
let heroSeenBefore = false
try {
  heroSeenBefore = localStorage.getItem(HERO_SEEN_KEY) === '1'
} catch {
  heroSeenBefore = false
}
const ph = useRotatingPlaceholder(PLACEHOLDER_SAMPLES, {
  charMs: 55,
  holdMs: 2400,
  eraseMs: 24,
  animate: !heroSeenBefore
})
onMounted(() => {
  try {
    localStorage.setItem(HERO_SEEN_KEY, '1')
  } catch {
    /* 隐私模式下写不进去也无妨，下次再播一次而已 */
  }
})

const draft = ref('')
const inputEl = ref<HTMLInputElement | null>(null)
const inputFocused = ref(false)
const showPlaceholder = computed(() => draft.value.length === 0 && !inputFocused.value)

function goWithPrompt(text: string) {
  const clean = text.trim()
  if (user.isLoggedIn) {
    router.push(clean ? { path: '/chat', query: { example: clean } } : { path: '/chat' })
    return
  }
  router.push(
    clean
      ? { path: '/login', query: { example: clean, redirect: '/chat' } }
      : { path: '/login', query: { redirect: '/chat' } }
  )
}

function submitPlan() {
  goWithPrompt(draft.value)
}

function usePrompt(text: string) {
  draft.value = text
  inputEl.value?.focus()
}

const {
  listening: voiceListening,
  error: voiceError,
  supported: voiceSupported,
  toggle: toggleVoice
} = useVoiceInput((text) => {
  draft.value = text
})

const heroChips = [
  '大理 · 周末看洱海',
  '成都 · 美食 3 天',
  '杭州 · 带老人慢游',
  '昆明 · 滇池与老街'
]

/* ==================== 1.5 Hero 多景轮播 ==================== */
interface HeroSlide {
  id: string
  image: string
  alt: string
  location: string
  pos: string
  prompt: string
}

const heroSlides: HeroSlide[] = [
  {
    id: 'namtso',
    image: 'https://img.heiseven.top/file/background/Bi3WiwIP.jpg',
    alt: '纳木错雪山与深蓝湖面',
    location: '纳木错 · 雪山湖',
    pos: 'center 50%',
    prompt: '帮我规划纳木错 2 天行程，想看雪山湖和星空'
  },
  {
    id: 'chaka-salt-lake',
    image: 'https://img.heiseven.top/file/background/xwmCmLKO.jpg',
    alt: '茶卡盐湖天空之镜倒影',
    location: '茶卡盐湖 · 天空之镜',
    pos: 'center 55%',
    prompt: '帮我规划茶卡盐湖 2 天行程，想看天空之镜和盐湖日落'
  },
  {
    id: 'changbai-tianchi',
    image: 'https://img.heiseven.top/file/background/9Ffvn90w.jpg',
    alt: '长白山天池深蓝湖面',
    location: '长白山 · 天池',
    pos: 'center 45%',
    prompt: '帮我规划长白山 3 天行程，想登顶看天池和瀑布温泉'
  },
  {
    id: 'sayram-lake',
    image: 'https://img.heiseven.top/file/background/x5bzIghg.jpg',
    alt: '新疆赛里木湖碧蓝湖面与雪山草原',
    location: '新疆 · 赛里木湖',
    pos: 'center 50%',
    prompt: '帮我规划新疆赛里木湖 4 天自驾行程，想环湖看雪山草原'
  },
  {
    id: 'qinghai-lake',
    image: 'https://img.heiseven.top/file/background/U74BfLHw.jpg',
    alt: '青海湖油菜花海与深蓝湖面',
    location: '青海湖 · 油菜花',
    pos: 'center 55%',
    prompt: '帮我规划青海湖 3 天行程，夏天去看油菜花和环湖骑行'
  },
  {
    id: 'dunhuang',
    image: 'https://img.heiseven.top/file/background/GpSQ4IKN.jpg',
    alt: '敦煌鸣沙山月牙泉落日',
    location: '敦煌 · 鸣沙山',
    pos: 'center 50%',
    prompt: '帮我规划敦煌 3 天行程，想去鸣沙山月牙泉和莫高窟'
  },
  {
    id: 'huangshan',
    image: 'https://img.heiseven.top/file/background/OVPeNT7W.jpg',
    alt: '黄山云海奇松',
    location: '黄山 · 云海',
    pos: 'center 45%',
    prompt: '帮我规划黄山 2 天行程，想住山顶看日出云海'
  },
  {
    id: 'guilin-lijiang',
    image: 'https://img.heiseven.top/file/background/6BRfyVhh.jpg',
    alt: '桂林漓江喀斯特峰林',
    location: '桂林 · 漓江',
    pos: 'center 48%',
    prompt: '帮我规划桂林阳朔 4 天山水慢游，包含漓江竹筏与遇龙河骑行'
  }
]

const heroIdx = ref(0)
const heroPaused = ref(false)
const activeHeroSlide = computed(() => heroSlides[heroIdx.value])
let heroTimer: number | null = null

function setHeroSlide(idx: number) {
  heroIdx.value = (idx + heroSlides.length) % heroSlides.length
}

function stepHeroSlide(delta: number) {
  setHeroSlide(heroIdx.value + delta)
}

function startHeroAuto() {
  if (heroTimer !== null) return
  if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return
  heroTimer = window.setInterval(() => {
    if (!heroPaused.value && !inputFocused.value) {
      stepHeroSlide(1)
    }
  }, 6000)
}

function stopHeroAuto() {
  if (heroTimer !== null) {
    window.clearInterval(heroTimer)
    heroTimer = null
  }
}

onMounted(startHeroAuto)
onUnmounted(stopHeroAuto)

/* ==================== 2. 灵感场景马赛克（点击直接带入对话） ==================== */
interface SceneCard {
  city: string
  tag: string
  desc: string
  image: string
  alt: string
  prompt: string
  featured?: boolean
}

const scenes: SceneCard[] = [
  {
    city: '北京 · 皇城古韵',
    tag: '3 天经典',
    desc: '故宫中轴线、慕田峪长城与胡同烟火，动线不绕路',
    image: '/scenes/beijing-greatwall.jpg',
    alt: '北京慕田峪长城青山实景',
    prompt: '帮我规划北京 3 天经典行程，预算 3000，包含故宫、长城和胡同美食',
    featured: true
  },
  {
    city: '大理 · 洱海环湖',
    tag: '慢游放松',
    desc: '喜洲古镇、环海骑行与苍山云海，节奏舒缓',
    image: '/scenes/dali-erhai.jpg',
    alt: '大理洱海风光',
    prompt: '帮我规划大理洱海 4 天慢游，适合放松拍照，预算 3500'
  },
  {
    city: '杭州 · 西湖诗画',
    tag: '周末 2 天',
    desc: '断桥晨雾、龙井茶山与灵隐禅意',
    image: '/scenes/hangzhou-westlake.jpg',
    alt: '杭州西湖景色',
    prompt: '帮我规划杭州西湖周末 2 天行程，顺便查一下这周末天气'
  },
  {
    city: '成都 · 烟火食肆',
    tag: '吃货必去',
    desc: '大熊猫基地、人民公园盖碗茶与地道牛油火锅',
    image: '/scenes/chengdu-food.jpg',
    alt: '成都美食街夜景',
    prompt: '成都 3 天吃货慢生活攻略，想看大熊猫、喝茶、吃地道火锅'
  },
  {
    city: '昆明 · 滇池暖冬',
    tag: '四季如春',
    desc: '海埂大坝看红嘴鸥、翠湖漫步与菌子火锅',
    image: '/scenes/kunming-dianchi.jpg',
    alt: '昆明滇池风光',
    prompt: '昆明 3 天轻松游，想去滇池、翠湖和斗南花市，预算 2500'
  }
]

/* ==================== 3. 示例行程预览（未登录也能直观看到成品） ==================== */
interface DemoActivity {
  slot: string
  name: string
  desc: string
  cost: string
}
interface DemoDay {
  dayNo: number
  theme: string
  acts: DemoActivity[]
}
interface DemoTrip {
  city: string
  subtitle: string
  days: number
  budget: string
  transport: string
  prompt: string
  plan: DemoDay[]
}

const demos: DemoTrip[] = [
  {
    city: '北京',
    subtitle: '文化古都 · 3 天 2 晚',
    days: 3,
    budget: '¥2,850',
    transport: '广州南 → 北京西 · 高铁 G78',
    prompt: '帮我规划广州到北京的 3 天行程，预算 3000，坐高铁',
    plan: [
      {
        dayNo: 1,
        theme: '中轴线与老胡同',
        acts: [
          { slot: '上午', name: '故宫博物院（午门进神武门出）', desc: '建议提前 7 天预约，深度游览约 4 小时', cost: '¥60' },
          { slot: '下午', name: '景山公园 · 南锣鼓巷胡同漫步', desc: '万春亭俯瞰故宫全景，穿行什刹海胡同', cost: '¥2' },
          { slot: '晚上', name: '四季民福烤鸭 · 王府井夜景', desc: '建议提前线上取号，人均约 130 元', cost: '¥130' }
        ]
      },
      {
        dayNo: 2,
        theme: '长城壮阔与奥体夜色',
        acts: [
          { slot: '上午', name: '慕田峪长城（含往返缆车）', desc: '人少景美，避开旅行团高峰，游览约 4 小时', cost: '¥180' },
          { slot: '下午', name: '奥林匹克公园 · 鸟巢水立方', desc: '打卡双奥地标，等待蓝调时刻亮灯', cost: '免费' },
          { slot: '晚上', name: '簋街夜市小龙虾', desc: '宵夜氛围拉满，地铁 5 号线直达', cost: '¥110' }
        ]
      },
      {
        dayNo: 3,
        theme: '皇家园林收官',
        acts: [
          { slot: '上午', name: '颐和园（东宫门进北宫门出）', desc: '长廊、佛香阁与昆明湖泛舟', cost: '¥30' },
          { slot: '下午', name: '前门大街 · 杨梅竹斜街', desc: '买老字号伴手礼，轻松返程', cost: '免费' }
        ]
      }
    ]
  },
  {
    city: '成都',
    subtitle: '安逸慢生活 · 3 天 2 晚',
    days: 3,
    budget: '¥2,200',
    transport: '高铁直达成都东站',
    prompt: '成都 3 天慢生活行程，看大熊猫、喝盖碗茶、吃火锅，预算 2200',
    plan: [
      {
        dayNo: 1,
        theme: '滚滚与古街夜色',
        acts: [
          { slot: '上午', name: '大熊猫繁育研究基地', desc: '8 点前入园看花花与幼崽最活跃时段', cost: '¥55' },
          { slot: '下午', name: '宽窄巷子 · 奎星楼街', desc: '边逛边吃糖油果子与冒椒火辣', cost: '¥60' },
          { slot: '晚上', name: '锦里古街 · 老火锅', desc: '红灯笼夜景配地道牛油锅底', cost: '¥120' }
        ]
      },
      {
        dayNo: 2,
        theme: '三国文化与茶馆发呆',
        acts: [
          { slot: '上午', name: '武侯祠红墙竹影', desc: '川西园林与三国文化圣地', cost: '¥50' },
          { slot: '下午', name: '人民公园 · 鹤鸣茶社', desc: '点一杯竹叶青，体验成都式松弛', cost: '¥35' },
          { slot: '晚上', name: '玉林路小酒馆街区', desc: '漫步市井街巷，听一场民谣', cost: '¥70' }
        ]
      },
      {
        dayNo: 3,
        theme: '青城山与都江堰',
        acts: [
          { slot: '上午', name: '都江堰水利工程', desc: '犀浦站城际快铁 30 分钟直达', cost: '¥80' },
          { slot: '下午', name: '南桥蓝眼泪 · 建设路收官', desc: '打卡夜景后返程吃烤脑花与甜水面', cost: '¥55' }
        ]
      }
    ]
  },
  {
    city: '杭州',
    subtitle: '江南水墨 · 2 天 1 晚',
    days: 2,
    budget: '¥1,450',
    transport: '高铁直达杭州东站',
    prompt: '杭州西湖周末 2 天行程，预算 1500，节奏轻松',
    plan: [
      {
        dayNo: 1,
        theme: '环湖经典画卷',
        acts: [
          { slot: '上午', name: '断桥残雪 · 孤山白堤', desc: '清晨人少，沿着湖岸慢慢散步', cost: '免费' },
          { slot: '下午', name: '摇橹船游三潭印月 · 雷峰塔', desc: '水上视角赏西湖十景', cost: '¥110' },
          { slot: '晚上', name: '河坊街 · 杭帮菜晚餐', desc: '东坡肉配龙井虾仁，人均 95 元', cost: '¥95' }
        ]
      },
      {
        dayNo: 2,
        theme: '禅意灵隐与茶山',
        acts: [
          { slot: '上午', name: '灵隐寺 · 飞来峰石窟', desc: '清晨听钟声，游览约 3 小时', cost: '¥75' },
          { slot: '下午', name: '龙井村 · 九溪十八涧', desc: '徒步茶园溪谷，喝一杯明前茶', cost: '¥50' }
        ]
      }
    ]
  }
]

const demoIdx = ref(0)
const demoDayIdx = ref(0)
const activeDemo = computed(() => demos[demoIdx.value])
const activeDemoCover = computed(() => resolveCityCover(activeDemo.value.city))
const activeDemoDay = computed(() => activeDemo.value.plan[demoDayIdx.value] ?? activeDemo.value.plan[0])

function selectDemo(idx: number) {
  demoIdx.value = idx
  demoDayIdx.value = 0
}

/* ==================== 3.5 Hero 下方能力数据条（mxre 式重叠白条） ====================
 * 数字只用可验证口径：轮播目的地数、灵感卡数、示例行程数均来自本页数据；
 * 「1 句话」是产品交互事实。不编造用户量/行程量。 */
const stats = [
  { value: heroSlides.length, suffix: ' 个', label: '精选目的地轮播' },
  { value: scenes.length, suffix: ' 张', label: '灵感目的地卡片' },
  { value: demos.length, suffix: ' 份', label: '示例行程可预览' },
  { value: 1, suffix: ' 句话', label: '生成可执行日程' }
]
const statShown = ref(stats.map(() => 0))
const statsEl = ref<HTMLElement | null>(null)
let statObserver: IntersectionObserver | null = null

function runCountUp() {
  if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) {
    statShown.value = stats.map((st) => st.value)
    return
  }
  const t0 = performance.now()
  const dur = 1100
  const tick = (now: number) => {
    const k = Math.min(1, (now - t0) / dur)
    const eased = 1 - Math.pow(1 - k, 3)
    statShown.value = stats.map((st) => Math.round(st.value * eased))
    if (k < 1) requestAnimationFrame(tick)
  }
  requestAnimationFrame(tick)
}

onMounted(() => {
  if (!statsEl.value || !('IntersectionObserver' in window)) {
    runCountUp()
    return
  }
  statObserver = new IntersectionObserver(
    (entries) => {
      if (entries.some((e) => e.isIntersecting)) {
        runCountUp()
        statObserver?.disconnect()
      }
    },
    { threshold: 0.4 }
  )
  statObserver.observe(statsEl.value)
})
onUnmounted(() => statObserver?.disconnect())

/* ==================== 3.6 多维视界横向手风琴（主题带） ==================== */
const themes = [
  { name: '古都', en: 'HISTORY', desc: '故宫中轴与胡同烟火', image: '/scenes/beijing-palace.jpg', alt: '北京故宫', prompt: '帮我规划北京 3 天古都行程，包含故宫、长城和胡同' },
  { name: '湖光', en: 'LAKES', desc: '洱海环湖与苍山云海', image: '/scenes/dali-erhai.jpg', alt: '大理洱海', prompt: '帮我规划大理洱海 4 天慢游，环湖骑行看日出' },
  { name: '江南', en: 'JIANGNAN', desc: '西湖诗画与龙井茶山', image: '/scenes/hangzhou-westlake.jpg', alt: '杭州西湖', prompt: '帮我规划杭州西湖周末 2 天，顺便查天气' },
  { name: '烟火', en: 'FOOD', desc: '火锅盖碗茶与熊猫', image: '/scenes/chengdu-food.jpg', alt: '成都美食街', prompt: '成都 3 天吃货慢生活，看大熊猫吃火锅' },
  { name: '暖冬', en: 'WARM WINTER', desc: '滇池红嘴鸥与花市', image: '/scenes/kunming-dianchi.jpg', alt: '昆明滇池', prompt: '昆明 3 天轻松游，去滇池、翠湖和斗南花市' }
]
const activeTheme = ref(1)

/* ==================== 4. 三步流程 ==================== */
const steps = [
  {
    no: '01',
    icon: 'compass',
    title: '一句话说出想法',
    desc: '目的地、天数、预算和偏好随口说就行，不用填繁琐表单。'
  },
  {
    no: '02',
    icon: 'train',
    title: '实时查票查天气',
    desc: '后台调用真实车次、天气与路线工具核对，告别瞎编数据。'
  },
  {
    no: '03',
    icon: 'map',
    title: '一键成稿可编辑',
    desc: '按天按时段整理成时间线，支持页内微调、导出日历与加密分享。'
  }
]
</script>

<template>
  <div class="home-page">
    <AppNavbar />

    <main id="main" tabindex="-1">
      <!-- ==================== 1. 明亮多景轮播 Hero ==================== -->
      <section
        class="home-hero"
        @mouseenter="heroPaused = true"
        @mouseleave="heroPaused = false"
      >
        <div class="home-hero__bg" aria-hidden="true">
          <img
            v-for="(slide, idx) in heroSlides"
            :key="slide.id"
            :src="slide.image"
            :alt="slide.alt"
            class="home-hero__img"
            :class="{ 'is-active': idx === heroIdx }"
            :style="{ objectPosition: slide.pos }"
            :loading="idx === 0 ? 'eager' : 'lazy'"
          />
          <!-- 左侧可读、右侧透亮的方向性渐变遮罩，保留原图阳光通透感 -->
          <div class="home-hero__scrim"></div>
          <svg class="home-hero__arc" viewBox="0 0 1200 220" fill="none">
            <path
              d="M520 212 Q 790 124, 960 116 T 1185 48"
              stroke="rgba(125,211,252,0.55)"
              stroke-width="2"
              stroke-dasharray="6 9"
              stroke-linecap="round"
            />
            <circle cx="534" cy="206" r="5" fill="#ffffff" />
            <circle cx="958" cy="116" r="4.5" fill="rgba(255,255,255,0.8)" />
          </svg>
        </div>

        <div class="container home-hero__inner">
          <div class="home-hero__content">
            <p class="hero-badge">
              <TravelIcon name="spark" :size="14" />
              AI 旅行规划 · 车次 / 住宿 / 景点一次排好
            </p>

            <h1 class="hero-h1">
              一句话，生成<span>可执行的</span>旅行日程
            </h1>

            <p class="hero-sub">
              说清去哪、几天、和谁去，Voyage 就把交通、住宿和每天的安排排成一张能照着走的时间线——不用再开十几个标签页拼攻略。
            </p>

            <!-- 白色胶囊提问框 + 唯一主 CTA -->
            <form class="askbar" @submit.prevent="submitPlan">
              <div class="askbar__field">
                <input
                  ref="inputEl"
                  v-model="draft"
                  type="text"
                  class="askbar__input"
                  aria-label="描述你的旅行想法"
                  @focus="inputFocused = true"
                  @blur="inputFocused = false"
                />
                <span v-if="showPlaceholder" class="askbar__ph" aria-hidden="true">
                  {{ ph.text.value }}<i v-if="ph.caretVisible.value" class="askbar__caret"></i>
                </span>
              </div>

              <button
                v-if="voiceSupported"
                type="button"
                class="askbar__mic"
                :class="{ 'is-listening': voiceListening }"
                :aria-label="voiceListening ? '停止语音输入' : '语音输入旅行需求'"
                :title="voiceListening ? '点击停止录音' : '语音输入'"
                @click="toggleVoice"
              >
                <TravelIcon name="mic" :size="18" />
              </button>

              <button type="submit" class="btn btn-cta askbar__submit">
                开始规划
                <TravelIcon name="plane" :size="15" />
              </button>
            </form>

            <p v-if="voiceError" class="hero-voice-err" role="alert">{{ voiceError }}</p>

            <!-- 4 个半透明快捷提示胶囊 -->
            <div class="hero-chips">
              <button
                v-for="chip in heroChips"
                :key="chip"
                type="button"
                class="hero-chip"
                @click="usePrompt(chip)"
              >
                {{ chip }}
              </button>
            </div>
          </div>

          <!-- 右下角实景轮播控制器 -->
          <div class="hero-pager" role="group" aria-label="切换首页背景实景">
            <button
              type="button"
              class="hero-pager__loc"
              :title="`试试规划：${activeHeroSlide.location}`"
              @click="usePrompt(activeHeroSlide.prompt)"
            >
              <TravelIcon name="map" :size="13" />
              <span>{{ activeHeroSlide.location }}</span>
            </button>

            <div class="hero-pager__dots">
              <button
                v-for="(slide, idx) in heroSlides"
                :key="slide.id"
                type="button"
                class="hero-pager__dot"
                :class="{ 'is-active': idx === heroIdx }"
                :aria-label="`切换到 ${slide.location}`"
                :aria-pressed="idx === heroIdx"
                @click="setHeroSlide(idx)"
              ></button>
            </div>

            <div class="hero-pager__arrows">
              <button
                type="button"
                class="hero-pager__btn"
                aria-label="上一张实景"
                @click="stepHeroSlide(-1)"
              >
                ‹
              </button>
              <button
                type="button"
                class="hero-pager__btn"
                aria-label="下一张实景"
                @click="stepHeroSlide(1)"
              >
                ›
              </button>
            </div>
          </div>
        </div>
      </section>

      <!-- Hero 底边重叠的白色能力数据条 -->
      <div ref="statsEl" class="stats-bar container" aria-label="Voyage 能力概览">
        <div v-for="(st, i) in stats" :key="st.label" class="stats-bar__item">
          <strong class="tabular-nums">{{ statShown[i] }}<small>{{ st.suffix }}</small></strong>
          <span>{{ st.label }}</span>
        </div>
      </div>

      <!-- ==================== 2. 灵感场景卡片 ==================== -->
      <section class="section">
        <div class="container">
          <div class="sec-head">
            <div>
              <p class="eyebrow">热门推荐</p>
              <h2 class="sec-title">不知道去哪？挑个灵感直接开聊</h2>
            </div>
            <p class="sec-sub">点击任意目的地卡片，自动带上需求进入 AI 规划</p>
          </div>

          <div class="mosaic">
            <button
              v-for="s in scenes"
              :key="s.city"
              type="button"
              class="scene-card"
              :class="{ 'scene-card--featured': s.featured }"
              @click="goWithPrompt(s.prompt)"
            >
              <span class="scene-card__media">
                <img :src="s.image" :alt="s.alt" loading="lazy" />
                <span class="scene-card__tag">{{ s.tag }}</span>
              </span>
              <span class="scene-card__body">
                <h3>{{ s.city }}</h3>
                <p>{{ s.desc }}</p>
                <span class="scene-card__foot">
                  <span class="scene-card__meta">{{ s.tag }}</span>
                  <span class="scene-card__go">开始规划 →</span>
                </span>
              </span>
            </button>
          </div>
        </div>
      </section>

      <!-- ==================== 2.5 多维视界横向手风琴 ==================== -->
      <section class="section section--tight">
        <div class="container">
          <div class="sec-head sec-head--center">
            <p class="eyebrow">多维视界</p>
            <h2 class="sec-title">五种旅行气质，挑一种出发</h2>
            <p class="sec-sub">悬停展开预览，点击任意主题直接带入 AI 规划</p>
          </div>
          <div class="accordion" role="list" aria-label="旅行主题">
            <button
              v-for="(t, i) in themes"
              :key="t.name"
              type="button"
              role="listitem"
              class="accordion__panel"
              :class="{ 'is-active': activeTheme === i }"
              @mouseenter="activeTheme = i"
              @focus="activeTheme = i"
              @click="goWithPrompt(t.prompt)"
            >
              <img :src="t.image" :alt="t.alt" loading="lazy" />
              <span class="accordion__scrim" aria-hidden="true"></span>
              <span class="accordion__label">
                <small>{{ t.en }}</small>
                <strong>{{ t.name }}</strong>
                <span class="accordion__desc">{{ t.desc }}</span>
              </span>
            </button>
          </div>
        </div>
      </section>

      <!-- ==================== 3. 示例行程预览 ==================== -->
      <section class="section section--tinted">
        <div class="container">
          <div class="sec-head">
            <div>
              <p class="eyebrow">智能规划</p>
              <h2 class="sec-title">生成的行程单长什么样？先看成品</h2>
            </div>
            <div class="demo-tabs" role="tablist" aria-label="切换示例城市">
              <button
                v-for="(d, idx) in demos"
                :key="d.city"
                type="button"
                role="tab"
                :aria-selected="demoIdx === idx"
                class="demo-tab"
                :class="{ 'is-active': demoIdx === idx }"
                @click="selectDemo(idx)"
              >
                {{ d.city }} {{ d.days }} 天
              </button>
            </div>
          </div>

          <div class="sample-card">
            <!-- 左侧城市封面与概要 -->
            <div class="sample-left">
              <div class="sample-cover">
                <img
                  v-if="activeDemoCover.image"
                  :src="activeDemoCover.image"
                  :alt="activeDemoCover.alt"
                  loading="lazy"
                />
                <div class="sample-cover__scrim" aria-hidden="true"></div>
                <div class="sample-cover__txt">
                  <h3>{{ activeDemo.city }}</h3>
                  <p>{{ activeDemo.subtitle }}</p>
                </div>
              </div>

              <div class="sample-facts">
                <div class="sample-fact">
                  <span>往返建议</span>
                  <strong>{{ activeDemo.transport }}</strong>
                </div>
                <div class="sample-fact tabular-nums">
                  <span>参考预算</span>
                  <strong>{{ activeDemo.budget }} / 人</strong>
                </div>
              </div>

              <button
                type="button"
                class="btn btn-primary btn--block"
                @click="goWithPrompt(activeDemo.prompt)"
              >
                用这份灵感开始规划
                <TravelIcon name="arrow-right" :size="15" />
              </button>
            </div>

            <!-- 右侧按天可切换时间线预览 -->
            <div class="sample-right">
              <div class="sample-days">
                <button
                  v-for="(d, di) in activeDemo.plan"
                  :key="d.dayNo"
                  type="button"
                  class="sample-day-btn"
                  :class="{ 'is-active': demoDayIdx === di }"
                  @click="demoDayIdx = di"
                >
                  <strong class="tabular-nums">Day {{ d.dayNo }}</strong>
                  <span>{{ d.theme }}</span>
                </button>
              </div>

              <ul class="sample-list">
                <li v-for="act in activeDemoDay.acts" :key="act.name" class="sample-act">
                  <span class="sample-act__slot">{{ act.slot }}</span>
                  <div class="sample-act__body">
                    <h4>{{ act.name }}</h4>
                    <p>{{ act.desc }}</p>
                  </div>
                  <span class="sample-act__cost tabular-nums">{{ act.cost }}</span>
                </li>
              </ul>
            </div>
          </div>
        </div>
      </section>

      <!-- ==================== 4. 三步水平虚线流程 ==================== -->
      <section class="section">
        <div class="container">
          <div class="sec-head sec-head--center">
            <p class="eyebrow">使用流程</p>
            <h2 class="sec-title">从一句随口聊聊，到真正能出发的行程</h2>
            <p class="sec-sub">不用填表，不用拼攻略，三步拿到能照着走的时间线</p>
          </div>

          <ol class="steps">
            <li v-for="st in steps" :key="st.no" class="step">
              <div class="step__head">
                <span class="step__no tabular-nums">{{ st.no }}</span>
                <span class="step__ico" aria-hidden="true">
                  <TravelIcon :name="st.icon" :size="18" />
                </span>
              </div>
              <h3>{{ st.title }}</h3>
              <p>{{ st.desc }}</p>
            </li>
          </ol>
        </div>
      </section>
    </main>

    <AppFooter />
    <BackToTop />
  </div>
</template>

<style scoped>
.home-page {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

/* ==================== 1. 明亮多景轮播 Hero ==================== */
.home-hero {
  position: relative;
  color: #fff;
  /* 限宽圆角卡片：避免全宽大屏把轮播图横向拉满放大 */
  width: min(1440px, calc(100% - 40px));
  margin: 18px auto 0;
  border-radius: 28px;
  padding: 104px 0 72px;
  overflow: hidden;
  background: #0f2540;
}
@media (max-width: 720px) {
  .home-hero {
    width: calc(100% - 24px);
    margin-top: 12px;
    border-radius: 20px;
    padding: 40px 0 36px;
  }
}
.home-hero__bg {
  position: absolute;
  inset: 0;
  z-index: 0;
}
.home-hero__img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
  opacity: 0;
  transform: scale(1.015);
  filter: brightness(1.06) saturate(1.06);
  transition: opacity 1.05s ease, transform 6.5s ease-out;
  will-change: opacity, transform;
}
.home-hero__img.is-active {
  opacity: 1;
  transform: scale(1);
}
@media (prefers-reduced-motion: reduce) {
  .home-hero__img {
    transform: none;
    transition: opacity 0.35s ease;
  }
}

/* mxre 式遮罩：顶部护顶栏、中心护标题、底部深色渐变收尾 */
.home-hero__scrim {
  position: absolute;
  inset: 0;
  background:
    linear-gradient(180deg, rgba(10, 26, 48, 0.42) 0%, rgba(10, 26, 48, 0) 26%),
    radial-gradient(ellipse 72% 62% at 50% 46%, rgba(10, 26, 48, 0.44) 0%, rgba(10, 26, 48, 0) 72%),
    linear-gradient(180deg, rgba(10, 26, 48, 0) 52%, rgba(10, 26, 48, 0.55) 100%);
}
.home-hero__arc {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  width: 100%;
  height: 200px;
  pointer-events: none;
}

.home-hero__inner {
  position: relative;
  z-index: 2;
  display: flex;
  flex-direction: column;
  gap: 28px;
}
.home-hero__content {
  max-width: 820px;
  margin-inline: auto;
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.hero-badge {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 6px 15px;
  border-radius: 999px;
  background: rgba(15, 32, 56, 0.38);
  border: 1px solid rgba(255, 255, 255, 0.32);
  font-size: 0.8rem;
  font-weight: 500;
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
}

.hero-h1 {
  margin-top: 20px;
  font-family: var(--font-display);
  font-size: clamp(2.3rem, 4.6vw, 3.6rem);
  font-weight: 800;
  letter-spacing: -0.025em;
  line-height: 1.16;
  text-shadow: 0 3px 18px rgba(8, 20, 38, 0.38);
}
.hero-h1 span {
  color: #7dd3fc;
}

.hero-sub {
  margin: 14px 0 0;
  max-width: 40em;
  font-size: 0.98rem;
  line-height: 1.7;
  color: rgba(255, 255, 255, 0.92);
  text-shadow: 0 1px 10px rgba(8, 20, 38, 0.32);
}

/* 白色胶囊提问条 */
.askbar {
  margin: 28px 0 0;
  width: 100%;
  max-width: 760px;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 7px 7px 22px;
  border-radius: 999px;
  background: #ffffff;
  color: #12263d;
  box-shadow: 0 16px 40px rgba(10, 22, 40, 0.28);
  border: 2px solid rgba(255, 255, 255, 0.94);
  transition: box-shadow 0.2s, border-color 0.2s;
}
.askbar:focus-within {
  border-color: #60a5fa;
  box-shadow: 0 20px 48px rgba(10, 22, 40, 0.36), 0 0 0 4px rgba(96, 165, 250, 0.32);
}
.askbar__field {
  position: relative;
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
}
.askbar__input {
  width: 100%;
  border: none;
  background: transparent;
  padding: 10px 4px;
  font-size: 0.96rem;
  color: #12263d;
  outline: none;
}
.askbar__ph {
  position: absolute;
  left: 4px;
  right: 4px;
  pointer-events: none;
  color: #6b8099;
  font-size: 0.94rem;
  text-align: left;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.askbar__caret {
  display: inline-block;
  width: 1.5px;
  height: 1em;
  margin-left: 2px;
  vertical-align: -2px;
  background: #1d6fe0;
  animation: blinkCaret 1.1s steps(1) infinite;
}
@keyframes blinkCaret {
  50% { opacity: 0; }
}
@media (prefers-reduced-motion: reduce) {
  .askbar__caret { animation: none; }
}

.askbar__mic {
  width: 38px;
  height: 38px;
  border-radius: 50%;
  border: none;
  background: transparent;
  color: #5b728d;
  display: grid;
  place-items: center;
  flex-shrink: 0;
  transition: background-color 0.18s, color 0.18s;
}
.askbar__mic:hover { background: #f1f5f9; color: #1d6fe0; }
.askbar__mic.is-listening { background: #fee2e2; color: #dc2626; }

.askbar__submit {
  padding: 11px 22px;
  font-size: 0.92rem;
  flex-shrink: 0;
}

.hero-voice-err {
  margin-top: 10px;
  font-size: 0.82rem;
  color: #fecaca;
}

/* 快捷提示胶囊 */
.hero-chips {
  margin-top: 16px;
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
}
.hero-chip {
  padding: 7px 14px;
  border-radius: 999px;
  border: 1px solid rgba(255, 255, 255, 0.34);
  background: rgba(15, 32, 56, 0.36);
  color: rgba(255, 255, 255, 0.96);
  font-size: 0.8rem;
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  transition: background-color 0.18s, border-color 0.18s, transform 0.18s;
}
.hero-chip:hover {
  background: rgba(15, 32, 56, 0.56);
  border-color: rgba(255, 255, 255, 0.62);
  transform: translateY(-1px);
}

/* 右下角轮播控制条 */
.hero-pager {
  align-self: center;
  display: inline-flex;
  align-items: center;
  gap: 12px;
  padding: 6px 8px 6px 14px;
  border-radius: 999px;
  background: rgba(15, 32, 56, 0.42);
  border: 1px solid rgba(255, 255, 255, 0.28);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
}
.hero-pager__loc {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  border: none;
  background: transparent;
  color: #fff;
  font-size: 0.78rem;
  font-weight: 600;
  padding: 2px 4px;
  border-radius: 999px;
  transition: opacity 0.18s;
}
.hero-pager__loc:hover { opacity: 0.84; }

.hero-pager__dots {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.hero-pager__dot {
  width: 7px;
  height: 7px;
  padding: 0;
  border: none;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.42);
  transition: width 0.25s ease, background-color 0.25s ease;
}
.hero-pager__dot:hover { background: rgba(255, 255, 255, 0.75); }
.hero-pager__dot.is-active {
  width: 22px;
  background: #ffffff;
}

.hero-pager__arrows {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}
.hero-pager__btn {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  border: 1px solid rgba(255, 255, 255, 0.26);
  background: rgba(255, 255, 255, 0.12);
  color: #fff;
  font-size: 1rem;
  line-height: 1;
  display: grid;
  place-items: center;
  transition: background-color 0.18s;
}
.hero-pager__btn:hover { background: rgba(255, 255, 255, 0.28); }

/* ==================== Hero 重叠数据条 ==================== */
.stats-bar {
  position: relative;
  z-index: 3;
  margin-top: -44px;
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 8px;
  padding: 26px 32px;
  background: var(--panel);
  border: 1px solid var(--hairline);
  border-radius: 24px;
  box-shadow: var(--shadow);
}
.stats-bar__item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  text-align: center;
}
.stats-bar__item + .stats-bar__item { border-left: 1px solid var(--hairline); }
.stats-bar__item strong {
  font-size: 1.9rem;
  font-weight: 800;
  line-height: 1.1;
  color: var(--prim);
}
.stats-bar__item strong small { font-size: 0.95rem; font-weight: 700; margin-left: 2px; }
.stats-bar__item span { font-size: 0.85rem; color: var(--text3); }
@media (max-width: 720px) {
  .stats-bar { grid-template-columns: repeat(2, 1fr); padding: 20px 16px; margin-top: -32px; row-gap: 18px; }
  .stats-bar__item:nth-child(3) { border-left: none; }
}

/* ==================== 多维视界手风琴 ==================== */
.accordion {
  display: flex;
  gap: 12px;
  height: 380px;
}
.accordion__panel {
  position: relative;
  flex: 1 1 0;
  min-width: 0;
  padding: 0;
  border: none;
  border-radius: 20px;
  overflow: hidden;
  cursor: pointer;
  background: var(--panel2);
  transition: flex-grow 0.55s cubic-bezier(0.2, 0.7, 0.2, 1);
}
.accordion__panel.is-active { flex-grow: 3.4; }
.accordion__panel img {
  position: absolute; inset: 0;
  width: 100%; height: 100%;
  object-fit: cover; display: block;
}
.accordion__scrim {
  position: absolute; inset: 0;
  background: linear-gradient(180deg, transparent 42%, rgba(10, 26, 48, 0.72) 100%);
}
.accordion__label {
  position: absolute;
  left: 18px; right: 18px; bottom: 16px;
  display: flex; flex-direction: column; align-items: flex-start;
  color: #fff; text-align: left;
}
.accordion__label small {
  font-size: 0.66rem; font-weight: 700; letter-spacing: 0.18em; opacity: 0.85;
}
.accordion__label strong { font-size: 1.35rem; font-weight: 800; line-height: 1.2; white-space: nowrap; }
.accordion__desc {
  font-size: 0.84rem; color: rgba(255, 255, 255, 0.9);
  white-space: nowrap; overflow: hidden;
  opacity: 0; max-height: 0;
  transition: opacity 0.35s ease 0.12s, max-height 0.35s ease;
}
.accordion__panel.is-active .accordion__desc { opacity: 1; max-height: 1.6em; }
.accordion__panel:focus-visible { outline: 3px solid var(--prim); outline-offset: 2px; }
@media (prefers-reduced-motion: reduce) {
  .accordion__panel, .accordion__desc { transition: none; }
}
@media (max-width: 720px) {
  .accordion {
    height: 260px;
    overflow-x: auto;
    scroll-snap-type: x mandatory;
    padding-bottom: 6px;
  }
  .accordion__panel { flex: 0 0 72%; scroll-snap-align: start; }
  .accordion__panel.is-active { flex-grow: 0; }
  .accordion__desc { opacity: 1; max-height: 1.6em; }
}

/* ==================== 通用区块 ==================== */
.section {
  padding: 88px 0;
}
.section--tight { padding-top: 8px; }
.section--tinted {
  background: var(--panel2);
  border-top: 1px solid var(--hairline);
  border-bottom: 1px solid var(--hairline);
}
.sec-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  margin-bottom: 36px;
}
.sec-head--center {
  flex-direction: column;
  align-items: center;
  text-align: center;
}
.sec-title {
  margin-top: 6px;
  font-family: var(--font-display);
  font-size: clamp(1.7rem, 3vw, 2.4rem);
  font-weight: 800;
  letter-spacing: -0.02em;
  color: var(--text);
}
.sec-sub {
  font-size: 0.98rem;
  color: var(--text3);
  margin-top: 10px;
}

/* ==================== 2. 目的地卡片（mxre 卡片公式，Voyage 配色） ==================== */
.mosaic {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 24px;
}
.scene-card {
  display: flex;
  flex-direction: column;
  border: 1px solid var(--hairline);
  padding: 0;
  border-radius: 20px;
  overflow: hidden;
  text-align: left;
  cursor: pointer;
  background: var(--panel);
  box-shadow: var(--shadow-sm);
  transition: transform 0.25s cubic-bezier(0.2, 0.7, 0.2, 1), box-shadow 0.25s;
}
.scene-card--featured { grid-column: span 2; }
.scene-card__media {
  position: relative;
  display: block;
  height: 210px;
  overflow: hidden;
  flex-shrink: 0;
}
.scene-card--featured .scene-card__media { height: 250px; }
.scene-card__media img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
  transition: transform 0.45s cubic-bezier(0.2, 0.7, 0.2, 1);
}
.scene-card:hover {
  transform: translateY(-5px);
  box-shadow: var(--shadow-lift);
}
.scene-card:hover .scene-card__media img { transform: scale(1.05); }
.scene-card:hover h3 { color: var(--prim); }
.scene-card:focus-visible {
  outline: 3px solid var(--prim);
  outline-offset: 2px;
}
.scene-card__tag {
  position: absolute;
  top: 14px;
  left: 14px;
  padding: 4px 12px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.92);
  color: var(--blue-700);
  font-size: 0.74rem;
  font-weight: 650;
}
.scene-card__body {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 18px 20px 16px;
  flex: 1;
}
.scene-card__body h3 {
  font-size: 1.18rem;
  font-weight: 750;
  color: var(--text);
  transition: color 0.18s;
}
.scene-card__body p {
  font-size: 0.88rem;
  line-height: 1.6;
  color: var(--text3);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.scene-card__foot {
  margin-top: auto;
  padding-top: 12px;
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.scene-card__meta {
  font-size: 0.95rem;
  font-weight: 750;
  color: var(--prim);
}
.scene-card__go {
  font-size: 0.84rem;
  font-weight: 600;
  color: var(--text3);
  transition: color 0.18s, transform 0.18s;
}
.scene-card:hover .scene-card__go { color: var(--prim); transform: translateX(2px); }

/* ==================== 3. 示例行程预览 ==================== */
.demo-tabs {
  display: inline-flex;
  gap: 6px;
  padding: 4px;
  border-radius: 999px;
  background: var(--panel);
  border: 1px solid var(--border);
}
.demo-tab {
  padding: 7px 16px;
  border-radius: 999px;
  border: none;
  background: transparent;
  color: var(--text2);
  font-size: 0.84rem;
  font-weight: 600;
  transition: background-color 0.18s, color 0.18s;
}
.demo-tab:hover { color: var(--text); }
.demo-tab.is-active {
  background: var(--prim);
  color: #fff;
}

.sample-card {
  display: grid;
  grid-template-columns: 320px 1fr;
  gap: 24px;
  padding: 22px;
  border-radius: var(--r-xl);
  background: var(--panel);
  border: 1px solid var(--border);
  box-shadow: var(--shadow-md);
}
.sample-left {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.sample-cover {
  position: relative;
  height: 184px;
  border-radius: var(--r-m);
  overflow: hidden;
}
.sample-cover img { width: 100%; height: 100%; object-fit: cover; display: block; }
.sample-cover__scrim {
  position: absolute;
  inset: 0;
  background: linear-gradient(180deg, transparent 35%, rgba(14, 26, 41, 0.78) 100%);
}
.sample-cover__txt {
  position: absolute;
  left: 16px;
  right: 16px;
  bottom: 14px;
  color: #fff;
}
.sample-cover__txt h3 { font-size: 1.4rem; font-weight: 800; }
.sample-cover__txt p { font-size: 0.82rem; opacity: 0.9; margin-top: 2px; }

.sample-facts {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px 14px;
  border-radius: 12px;
  background: var(--panel2);
  border: 1px solid var(--border);
}
.sample-fact {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  font-size: 0.82rem;
}
.sample-fact span { color: var(--text3); }
.sample-fact strong { color: var(--text); font-weight: 650; text-align: right; }

.sample-right {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.sample-days {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.sample-day-btn {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 7px 14px;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: var(--panel2);
  color: var(--text2);
  font-size: 0.82rem;
  transition: background-color 0.18s, border-color 0.18s, color 0.18s;
}
.sample-day-btn:hover { border-color: var(--blue-300); color: var(--text); }
.sample-day-btn.is-active {
  background: var(--prim);
  border-color: var(--prim);
  color: #fff;
}
.sample-day-btn strong { font-weight: 700; }

.sample-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.sample-act {
  display: grid;
  grid-template-columns: 52px 1fr auto;
  gap: 12px;
  align-items: center;
  padding: 13px 16px;
  border-radius: 12px;
  background: var(--panel2);
  border: 1px solid var(--border);
}
.sample-act__slot {
  padding: 3px 8px;
  border-radius: 6px;
  background: var(--primary-soft);
  color: var(--prim);
  font-size: 0.74rem;
  font-weight: 700;
  text-align: center;
}
.sample-act__body h4 { font-size: 0.94rem; font-weight: 700; color: var(--text); }
.sample-act__body p { font-size: 0.82rem; color: var(--text2); margin-top: 2px; }
.sample-act__cost { font-size: 0.88rem; font-weight: 700; color: var(--text); }

/* ==================== 4. 三步水平虚线流程 ==================== */
.steps {
  position: relative;
  list-style: none;
  margin: 12px 0 0;
  padding: 0;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 24px;
}
.steps::before {
  content: '';
  position: absolute;
  top: 22px;
  left: 14%;
  right: 14%;
  border-top: 2px dashed var(--border-strong);
  z-index: 0;
}
.step {
  position: relative;
  z-index: 1;
  padding: 26px;
  border-radius: var(--r-l);
  background: var(--blue-50);
  border: 1px solid var(--border);
  box-shadow: var(--shadow-sm);
}
.step__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14px;
}
.step__no {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 38px;
  height: 38px;
  border-radius: 50%;
  background: var(--prim);
  color: #fff;
  font-size: 0.88rem;
  font-weight: 800;
}
.step:nth-child(2) { background: #eaf7fb; }
.step:nth-child(3) { background: #fdf6e7; }
:root[data-theme='dark'] .step { background: var(--panel); }
.step__ico {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  background: var(--primary-soft);
  color: var(--prim);
  display: grid;
  place-items: center;
}
.step h3 { font-size: 1.05rem; font-weight: 750; color: var(--text); }
.step p { margin-top: 6px; font-size: 0.86rem; line-height: 1.65; color: var(--text2); }

/* ==================== 响应式 ==================== */
@media (max-width: 960px) {
  .mosaic { grid-template-columns: 1fr 1fr; }
  .scene-card--featured { grid-column: 1 / -1; }
  .sample-card { grid-template-columns: 1fr; }
}
@media (max-width: 720px) {
  .home-hero { padding: 92px 0 60px; }
  .askbar {
    flex-wrap: wrap;
    border-radius: 20px;
    padding: 10px 12px;
  }
  .askbar__submit { width: 100%; justify-content: center; }
  .mosaic { grid-template-columns: 1fr; }
  .scene-card__media, .scene-card--featured .scene-card__media { height: 190px; }
  .steps { grid-template-columns: 1fr; }
  .steps::before { display: none; }
  .sample-act { grid-template-columns: auto 1fr; }
  .sample-act__cost { grid-column: 2; }
}
</style>
