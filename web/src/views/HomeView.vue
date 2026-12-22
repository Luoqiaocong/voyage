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

/* ==================== 1.5 Hero 多景轮播 ==================== */
interface HeroSlide {
  id: string
  image: string
  alt: string
  location: string
  meta: string
  pos: string
  prompt: string
}

const heroSlides: HeroSlide[] = [
  {
    id: 'namtso',
    image: 'https://img.heiseven.top/file/background/Bi3WiwIP.jpg',
    alt: '纳木错雪山与深蓝湖面',
    location: '纳木错 · 雪山湖',
    meta: '最佳季 6–9 月 · 建议 2 天',
    pos: 'center 55%',
    prompt: '帮我规划纳木错 2 天行程，想看雪山湖和星空'
  },
  {
    id: 'chaka-salt-lake',
    image: 'https://img.heiseven.top/file/background/xwmCmLKO.jpg',
    alt: '茶卡盐湖天空之镜倒影',
    location: '茶卡盐湖 · 天空之镜',
    meta: '最佳季 6–9 月 · 建议 2 天',
    pos: 'center 55%',
    prompt: '帮我规划茶卡盐湖 2 天行程，想看天空之镜和盐湖日落'
  },
  {
    id: 'changbai-tianchi',
    image: 'https://img.heiseven.top/file/background/9Ffvn90w.jpg',
    alt: '长白山天池深蓝湖面',
    location: '长白山 · 天池',
    meta: '最佳季 7–9 月 / 冬季 · 建议 3 天',
    pos: 'center 45%',
    prompt: '帮我规划长白山 3 天行程，想登顶看天池和瀑布温泉'
  },
  {
    id: 'sayram-lake',
    image: 'https://img.heiseven.top/file/background/x5bzIghg.jpg',
    alt: '新疆赛里木湖碧蓝湖面与雪山草原',
    location: '新疆 · 赛里木湖',
    meta: '最佳季 6–8 月 · 建议 4 天',
    pos: 'center 50%',
    prompt: '帮我规划新疆赛里木湖 4 天自驾行程，想环湖看雪山草原'
  },
  {
    id: 'qinghai-lake',
    image: 'https://img.heiseven.top/file/background/U74BfLHw.jpg',
    alt: '青海湖油菜花海与深蓝湖面',
    location: '青海湖 · 油菜花',
    meta: '最佳季 7–8 月 · 建议 3 天',
    pos: 'center 55%',
    prompt: '帮我规划青海湖 3 天行程，夏天去看油菜花和环湖骑行'
  },
  {
    id: 'dunhuang',
    image: 'https://img.heiseven.top/file/background/GpSQ4IKN.jpg',
    alt: '敦煌鸣沙山月牙泉落日',
    location: '敦煌 · 鸣沙山',
    meta: '最佳季 5–10 月 · 建议 3 天',
    pos: 'center 50%',
    prompt: '帮我规划敦煌 3 天行程，想去鸣沙山月牙泉和莫高窟'
  },
  {
    id: 'huangshan',
    image: 'https://img.heiseven.top/file/background/OVPeNT7W.jpg',
    alt: '黄山云海奇松',
    location: '黄山 · 云海',
    meta: '四季皆宜 · 建议 2 天',
    pos: 'center 45%',
    prompt: '帮我规划黄山 2 天行程，想住山顶看日出云海'
  },
  {
    id: 'guilin-lijiang',
    image: 'https://img.heiseven.top/file/background/6BRfyVhh.jpg',
    alt: '桂林漓江喀斯特峰林',
    location: '桂林 · 漓江',
    meta: '最佳季 4–10 月 · 建议 4 天',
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
    city: '成都 · 慢游茶院',
    tag: '安逸慢游',
    desc: '竹影古院喝盖碗茶、大熊猫基地与地道牛油火锅',
    image: '/scenes/chengdu-food.jpg',
    alt: '成都暮色竹林古茶院',
    prompt: '成都 3 天慢生活攻略，想看大熊猫、喝盖碗茶、吃地道火锅'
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
    city: '丽江',
    subtitle: '雪山古城 · 3 天 2 晚',
    days: 3,
    budget: '¥2,600',
    transport: '昆明站动车直达丽江站',
    prompt: '帮我规划丽江 3 天行程，想去玉龙雪山、蓝月谷和束河古镇，节奏别太赶',
    plan: [
      {
        dayNo: 1,
        theme: '古城青瓦与狮子山日落',
        acts: [
          { slot: '上午', name: '丽江古城 · 木府', desc: '避开正午人流，沿着清溪穿行纳西院落', cost: '¥40' },
          { slot: '下午', name: '狮子山观景台 · 万古楼', desc: '俯瞰古城连片青瓦与远方雪山', cost: '¥35' },
          { slot: '晚上', name: '忠义市场 · 腊排骨火锅', desc: '逛本地烟火夜市，人均约 85 元', cost: '¥85' }
        ]
      },
      {
        dayNo: 2,
        theme: '玉龙雪山与蓝月谷',
        acts: [
          { slot: '上午', name: '玉龙雪山冰川公园大索道', desc: '提前 7 天抢票，登顶 4680 米观景台', cost: '¥240' },
          { slot: '下午', name: '蓝月谷漫步', desc: '晴日湖水如蒂芙尼蓝，沿栈道轻松拍照', cost: '¥50' },
          { slot: '晚上', name: '束河古镇安静晚餐', desc: '比大研更幽静，适合慢慢歇脚', cost: '¥90' }
        ]
      },
      {
        dayNo: 3,
        theme: '白沙古镇咖啡慢时光',
        acts: [
          { slot: '上午', name: '白沙古镇 · 屋顶雪山咖啡', desc: '直面玉龙雪山喝手冲，逛纳西扎染小店', cost: '¥45' },
          { slot: '下午', name: '黑龙潭公园 · 返程', desc: '看雪山倒影后从容前往车站', cost: '免费' }
        ]
      }
    ]
  },
  {
    city: '厦门',
    subtitle: '海风红瓦 · 2 天 1 晚',
    days: 2,
    budget: '¥1,680',
    transport: '高铁直达厦门站 / 厦门北站',
    prompt: '帮我规划厦门鼓浪屿周末 2 天海滨慢游，预算 1700，想看日落吃海鲜',
    plan: [
      {
        dayNo: 1,
        theme: '鼓浪屿红瓦与环岛落日',
        acts: [
          { slot: '上午', name: '鼓浪屿 · 日光岩与菽庄花园', desc: '早班轮渡登岛，登高俯瞰全岛红瓦碧海', cost: '¥90' },
          { slot: '下午', name: '最美转角 · 万国建筑漫步', desc: '避开主街人群，逛巷弄里的老别墅咖啡馆', cost: '免费' },
          { slot: '晚上', name: '八市海鲜排档 · 沙茶面', desc: '本地人常去的菜市场，现挑海鲜加工', cost: '¥120' }
        ]
      },
      {
        dayNo: 2,
        theme: '山海步道与椰风海滩',
        acts: [
          { slot: '上午', name: '厦门园林植物园 · 钟鼓索道', desc: '雨林雾森与高空海景一次打卡', cost: '¥110' },
          { slot: '下午', name: '环岛路骑行 · 黄厝海滩日落', desc: '沿椰风寨一路骑行看橘子海晚霞', cost: '¥20' }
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

/* ==================== 4. 首屏亮点浮卡（克制、真实、零假数字） ==================== */
const highlights = [
  { val: '30', unit: '秒', label: '一句话生成按天日程' },
  { val: '实时', unit: '', label: '12306 车次与天气核对' },
  { val: '3', unit: '种', label: 'PDF · Markdown · 日历导出' },
  { val: '专属', unit: '', label: 'AI 长期记忆越用越懂你' }
]

/* ==================== 5. 三步流程 ==================== */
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
      <!-- ==================== 1. 全视口沉浸式多景轮播 Hero ==================== -->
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
          <!-- 顶部护导航、中部轻柔衬字、底部雾感融入页面底色（深浅模式自适应） -->
          <div class="home-hero__scrim"></div>
          <div class="home-hero__fade"></div>
        </div>

        <div class="container home-hero__inner">
          <div class="home-hero__content">
            <h1 class="hero-h1">
              一句话，生成<span>可执行的</span>旅行日程
            </h1>

            <p class="hero-sub">说出目的地、天数和预算，剩下的交给 Voyage。</p>

            <!-- 居中胶囊提问框 + 唯一主 CTA -->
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
          </div>

          <!-- 底部一行：当前景点 + 圆点（取代原来的徽标 / 示例胶囊 / 玻璃轮播条堆叠） -->
          <div class="hero-foot" role="group" aria-label="切换首页背景实景">
            <button
              type="button"
              class="hero-foot__loc"
              :title="`试试规划：${activeHeroSlide.location}`"
              @click="usePrompt(activeHeroSlide.prompt)"
            >
              <TravelIcon name="map" :size="14" />
              <span>{{ activeHeroSlide.location }}</span>
              <span class="hero-foot__meta">{{ activeHeroSlide.meta }}</span>
            </button>

            <div class="hero-foot__dots">
              <button
                v-for="(slide, idx) in heroSlides"
                :key="slide.id"
                type="button"
                class="hero-foot__dot"
                :class="{ 'is-active': idx === heroIdx }"
                :aria-label="`切换到 ${slide.location}`"
                :aria-pressed="idx === heroIdx"
                @click="setHeroSlide(idx)"
              ></button>
            </div>
          </div>
        </div>
      </section>

      <!-- 首屏底部悬浮亮点条（跨在 Hero 雾化底边之上） -->
      <div class="container highlights-wrap">
        <div class="hero-highlights">
          <div v-for="h in highlights" :key="h.label" class="hero-hl">
            <strong class="hero-hl__val tabular-nums">
              {{ h.val }}<em v-if="h.unit">{{ h.unit }}</em>
            </strong>
            <span class="hero-hl__lbl">{{ h.label }}</span>
          </div>
        </div>
      </div>

      <!-- ==================== 2. 灵感场景马赛克 ==================== -->
      <section class="section">
        <div class="container">
          <div class="sec-head">
            <div>
              <p class="eyebrow">INSPIRATION</p>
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
              <img :src="s.image" :alt="s.alt" loading="lazy" />
              <div class="scene-card__scrim" aria-hidden="true"></div>
              <div class="scene-card__body">
                <span class="scene-card__tag">{{ s.tag }}</span>
                <h3>{{ s.city }}</h3>
                <p>{{ s.desc }}</p>
              </div>
            </button>
          </div>
        </div>
      </section>

      <!-- ==================== 3. 示例行程预览 ==================== -->
      <section class="section section--tinted">
        <div class="container">
          <div class="sec-head">
            <div>
              <p class="eyebrow">LIVE SAMPLE</p>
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
            <p class="eyebrow">HOW IT WORKS</p>
            <h2 class="sec-title">从一句随口聊聊，到真正能出发的行程</h2>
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

/* ==================== 1. 全视口沉浸式多景轮播 Hero（仿 mxre 空间比例） ==================== */
.home-hero {
  position: relative;
  color: #fff;
  min-height: clamp(640px, 88vh, 860px);
  padding: calc(var(--nav-h) + 54px) 0 118px;
  display: flex;
  align-items: center;
  overflow: hidden;
  background: #0f2540;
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
  transform: scale(1.04);
  filter: brightness(1.04) saturate(1.05);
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

/* 顶部保护透明导航可读、中部柔暗衬白字，四周留出通透自然风景 */
.home-hero__scrim {
  position: absolute;
  inset: 0;
  background:
    linear-gradient(
      180deg,
      rgba(8, 22, 42, 0.54) 0%,
      rgba(8, 22, 42, 0.24) 24%,
      rgba(8, 22, 42, 0.34) 58%,
      rgba(8, 22, 42, 0.16) 84%,
      rgba(8, 22, 42, 0) 100%
    ),
    radial-gradient(
      ellipse 72% 52% at 50% 48%,
      rgba(8, 22, 42, 0.34) 0%,
      rgba(8, 22, 42, 0) 100%
    );
}
/* 底部轻柔雾化融入页面底色（深浅主题共用 var(--bg)） */
.home-hero__fade {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 150px;
  background: linear-gradient(to bottom, transparent 0%, var(--bg) 100%);
  pointer-events: none;
}

.home-hero__inner {
  position: relative;
  z-index: 2;
  display: flex;
  flex-direction: column;
  align-items: center;
}
.home-hero__content {
  width: 100%;
  max-width: 820px;
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
}


.hero-h1 {
  margin-top: 22px;
  font-family: var(--font-display);
  font-size: clamp(1.72rem, 3.9vw, 3.2rem);
  font-weight: 800;
  letter-spacing: -0.02em;
  line-height: 1.2;
  text-wrap: balance;
  text-shadow: 0 3px 20px rgba(8, 20, 38, 0.45);
}
.hero-h1 span {
  color: #7dd3fc;
}

.hero-sub {
  margin: 16px auto 0;
  max-width: 40em;
  font-size: 1rem;
  line-height: 1.72;
  color: rgba(255, 255, 255, 0.94);
  text-shadow: 0 2px 12px rgba(8, 20, 38, 0.48);
}

/* 居中半透明磨砂胶囊提问条 */
.askbar {
  margin: 30px auto 0;
  width: 100%;
  max-width: 680px;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 7px 7px 22px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.2);
  color: #ffffff;
  border: 1px solid rgba(255, 255, 255, 0.38);
  -webkit-backdrop-filter: blur(20px) saturate(1.35);
  backdrop-filter: blur(20px) saturate(1.35);
  box-shadow: 0 18px 44px rgba(8, 20, 38, 0.24);
  transition: background-color 0.2s, box-shadow 0.2s, border-color 0.2s;
}
.askbar:focus-within {
  background: rgba(255, 255, 255, 0.28);
  border-color: rgba(125, 211, 252, 0.85);
  box-shadow: 0 20px 48px rgba(8, 20, 38, 0.32), 0 0 0 3px rgba(125, 211, 252, 0.25);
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
  color: #ffffff;
  outline: none;
}
.askbar__ph {
  position: absolute;
  left: 4px;
  right: 4px;
  pointer-events: none;
  color: rgba(255, 255, 255, 0.78);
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
  background: #7dd3fc;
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
  color: rgba(255, 255, 255, 0.84);
  display: grid;
  place-items: center;
  flex-shrink: 0;
  transition: background-color 0.18s, color 0.18s;
}
.askbar__mic:hover { background: rgba(255, 255, 255, 0.16); color: #ffffff; }
.askbar__mic.is-listening { background: rgba(239, 68, 68, 0.3); color: #fecaca; }

:root[data-theme='dark'] .askbar {
  background: rgba(12, 26, 44, 0.52);
  border-color: rgba(255, 255, 255, 0.26);
  color: #ffffff;
}
:root[data-theme='dark'] .askbar:focus-within {
  background: rgba(12, 26, 44, 0.68);
  border-color: rgba(125, 211, 252, 0.78);
}
:root[data-theme='dark'] .askbar__input { color: #ffffff; }
:root[data-theme='dark'] .askbar__ph { color: rgba(255, 255, 255, 0.74); }
:root[data-theme='dark'] .askbar__mic { color: rgba(255, 255, 255, 0.82); }
:root[data-theme='dark'] .askbar__mic:hover { background: rgba(255, 255, 255, 0.14); color: #7dd3fc; }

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

/* 轮播控制条 */

/* 首屏底部一行：当前景点 + 进度圆点 */
.hero-foot {
  width: 100%;
  margin-top: 56px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}
.hero-foot__loc {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 4px 0;
  border: none;
  background: transparent;
  color: rgba(255, 255, 255, 0.94);
  font-size: 0.84rem;
  font-weight: 600;
  text-shadow: 0 1px 10px rgba(8, 20, 38, 0.55);
  transition: color 0.18s;
}
.hero-foot__loc:hover { color: #fff; }
.hero-foot__meta {
  padding-left: 9px;
  border-left: 1px solid rgba(255, 255, 255, 0.4);
  font-weight: 400;
  opacity: 0.86;
}
.hero-foot__dots { display: flex; align-items: center; gap: 7px; }
.hero-foot__dot {
  width: 7px;
  height: 7px;
  padding: 0;
  border: none;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.5);
  transition: width 0.25s ease, background-color 0.25s ease;
}
.hero-foot__dot:hover { background: rgba(255, 255, 255, 0.85); }
.hero-foot__dot.is-active { width: 24px; background: #fff; }
@media (max-width: 640px) {
  .hero-foot { margin-top: 36px; }
  .hero-foot__meta { display: none; }
}

/* 首屏底部悬浮亮点条（跨在 Hero 雾化底边） */
.highlights-wrap {
  position: relative;
  z-index: 4;
  margin-top: -54px;
}
.hero-highlights {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  padding: 26px 20px;
  border-radius: 24px;
  background: var(--panel);
  border: 1px solid var(--border);
  box-shadow: var(--shadow-lg);
}
.hero-hl {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 5px;
  padding: 4px 12px;
}
.hero-hl + .hero-hl {
  border-left: 1px solid var(--hairline);
}
.hero-hl__val {
  font-family: var(--font-display);
  font-size: 1.75rem;
  font-weight: 800;
  letter-spacing: -0.02em;
  line-height: 1.15;
  color: var(--text);
}
.hero-hl__val em {
  font-style: normal;
  font-size: 1rem;
  font-weight: 700;
  color: var(--prim);
  margin-left: 2px;
}
.hero-hl__lbl {
  font-size: 0.82rem;
  color: var(--text3);
}
@media (max-width: 780px) {
  .highlights-wrap { margin-top: -32px; }
  .hero-highlights { grid-template-columns: repeat(2, minmax(0, 1fr)); row-gap: 18px; padding: 20px 14px; }
  .hero-hl:nth-child(3) { border-left: none; }
}



/* ==================== 通用区块 ==================== */
.section {
  padding: 64px 0;
}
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
  margin-bottom: 26px;
}
.sec-head--center {
  flex-direction: column;
  align-items: center;
  text-align: center;
}
.sec-title {
  margin-top: 6px;
  font-family: var(--font-display);
  font-size: clamp(1.45rem, 2.5vw, 1.9rem);
  font-weight: 800;
  letter-spacing: -0.02em;
  color: var(--text);
}
.sec-sub {
  font-size: 0.88rem;
  color: var(--text3);
}

/* ==================== 2. 5 卡实景马赛克 ==================== */
.mosaic {
  display: grid;
  grid-template-columns: 1.35fr 1fr 1fr;
  grid-template-rows: 210px 210px;
  gap: 16px;
}
.scene-card {
  position: relative;
  border: none;
  padding: 0;
  border-radius: var(--r-l);
  overflow: hidden;
  text-align: left;
  cursor: pointer;
  background: var(--panel2);
  box-shadow: var(--shadow-sm);
  transition: transform 0.25s cubic-bezier(0.2, 0.7, 0.2, 1), box-shadow 0.25s;
}
.scene-card--featured {
  grid-row: 1 / span 2;
}
.scene-card img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
  transition: transform 0.45s cubic-bezier(0.2, 0.7, 0.2, 1);
}
.scene-card:hover {
  transform: translateY(-4px);
  box-shadow: var(--shadow-lift);
}
.scene-card:hover img { transform: scale(1.05); }
.scene-card:focus-visible {
  outline: 3px solid var(--prim);
  outline-offset: 2px;
}
.scene-card__scrim {
  position: absolute;
  inset: 0;
  background: linear-gradient(
    180deg,
    rgba(14, 26, 41, 0.04) 30%,
    rgba(14, 26, 41, 0.78) 100%
  );
}
.scene-card__body {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  padding: 18px 20px;
  color: #fff;
}
.scene-card__tag {
  display: inline-block;
  padding: 3px 10px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.2);
  backdrop-filter: blur(6px);
  font-size: 0.72rem;
  font-weight: 600;
}
.scene-card__body h3 {
  margin-top: 8px;
  font-size: 1.15rem;
  font-weight: 750;
  text-shadow: 0 2px 10px rgba(0, 0, 0, 0.35);
}
.scene-card--featured .scene-card__body h3 { font-size: 1.45rem; }
.scene-card__body p {
  margin-top: 4px;
  font-size: 0.82rem;
  color: rgba(255, 255, 255, 0.88);
  display: -webkit-box;
  -webkit-line-clamp: 1;
  line-clamp: 1;
  -webkit-box-orient: vertical;
  overflow: hidden;
  text-shadow: 0 1px 6px rgba(0, 0, 0, 0.32);
}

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
  padding: 22px;
  border-radius: var(--r-l);
  background: var(--panel);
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
  .mosaic {
    grid-template-columns: 1fr 1fr;
    grid-template-rows: 240px 190px 190px;
  }
  .scene-card--featured {
    grid-column: 1 / -1;
    grid-row: 1;
  }
  .sample-card { grid-template-columns: 1fr; }
}
@media (max-width: 720px) {
  .home-hero {
    min-height: auto;
    padding: calc(var(--nav-h) + 32px) 0 56px;
  }
  .askbar {
    flex-wrap: wrap;
    border-radius: 20px;
    padding: 10px 12px;
  }
  .askbar__input { font-size: 16px; min-height: 44px; }
  .askbar__submit { width: 100%; min-height: 44px; justify-content: center; }
  .mosaic {
    grid-template-columns: 1fr;
    grid-template-rows: auto;
  }
  .scene-card { height: 200px; }
  .steps { grid-template-columns: 1fr; }
  .steps::before { display: none; }
  .sample-act { grid-template-columns: auto 1fr; }
  .sample-act__cost { grid-column: 2; }
}
</style>
