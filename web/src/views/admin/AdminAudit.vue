<script setup lang="ts">
/**
 * 审计日志：管理端写操作的留痕（谁、何时、对谁、改前改后）。
 *
 * detail 字段后端存的是 JSON 字符串，这里解析出来渲染成易读的「改前 → 改后」，
 * 解析失败则退回原文展示，避免因格式意外变化而丢信息。
 */
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { AUDIT_ACTION_LABEL, listAuditLogs, type AuditLogItem } from '@/api/admin'
import { formatDateTime } from '@/utils/datetime'
import { roleLabel } from '@/utils/role'
import { useUiStore } from '@/stores/ui'

const ui = useUiStore()

const loading = ref(false)
const items = ref<AuditLogItem[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const actionFilter = ref('')
const targetFilter = ref('')

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize.value)))

const actionOptions = computed(() => Object.entries(AUDIT_ACTION_LABEL))

function actionText(action: string): string {
  return AUDIT_ACTION_LABEL[action] ?? action
}

/** 把 detail 的 JSON 解析成易读摘要（兼容角色/状态变更与密钥管理审计）；解析不了就原样返回 */
function detailText(raw: string | null): string {
  if (!raw) return '—'
  try {
    const obj = JSON.parse(raw) as Record<string, unknown>
    if (obj.before !== undefined || obj.after !== undefined) {
      return `${fmt(obj.before)} → ${fmt(obj.after)}`
    }
    if (Array.isArray(obj.updated_keys) || Array.isArray(obj.cleared_keys)) {
      const parts: string[] = []
      if (Array.isArray(obj.updated_keys) && obj.updated_keys.length) {
        parts.push(`更新 ${obj.updated_keys.join(', ')}`)
      }
      if (Array.isArray(obj.cleared_keys) && obj.cleared_keys.length) {
        parts.push(`恢复默认 ${obj.cleared_keys.join(', ')}`)
      }
      return parts.join('；') || '无变更'
    }
    if (obj.paused !== undefined || obj.message_updated !== undefined) {
      const parts: string[] = []
      if (obj.paused !== undefined && obj.paused !== null) {
        parts.push(obj.paused ? '开启没 Token 暂停模式' : '恢复 AI 对话服务')
      }
      if (obj.message_updated) parts.push('更新公告文案')
      return parts.join(' · ') || '—'
    }
    if (obj.name || obj.slug) {
      const parts = [String(obj.name || obj.slug)]
      if (obj.model) parts.push(String(obj.model))
      if (Array.isArray(obj.fields) && obj.fields.length) {
        parts.push(`改动: ${obj.fields.join(', ')}`)
      }
      if (obj.activated) parts.push('已激活')
      return parts.join(' · ')
    }
    return raw
  } catch {
    return raw
  }
}

function fmt(v: unknown): string {
  if (v === null || v === undefined) return '—'
  if (typeof v === 'boolean') return v ? '启用/是' : '禁用/否'
  return String(v)
}

async function load() {
  loading.value = true
  try {
    const res = await listAuditLogs({
      page: page.value,
      page_size: pageSize.value,
      action: actionFilter.value || undefined,
      target_id: targetFilter.value.trim() || undefined
    })
    items.value = res.items
    total.value = res.total
  } catch (e: any) {
    ui.toast(e?.message ?? '审计日志加载失败', 'error')
  } finally {
    loading.value = false
  }
}

watch(actionFilter, () => {
  page.value = 1
  load()
})

let targetTimer: ReturnType<typeof setTimeout> | null = null
watch(targetFilter, () => {
  if (targetTimer) clearTimeout(targetTimer)
  targetTimer = setTimeout(() => {
    targetTimer = null
    page.value = 1
    load()
  }, 320)
})

// 卸载时清理挂起的防抖请求，避免离开后台后仍触发一次列表加载
onUnmounted(() => {
  if (targetTimer) {
    clearTimeout(targetTimer)
    targetTimer = null
  }
})

watch(page, load)

function goto(next: number) {
  if (next < 1 || next > totalPages.value) return
  page.value = next
}

onMounted(load)
</script>

<template>
  <div class="audit">
    <div class="toolbar">
      <select v-model="actionFilter" class="select toolbar__select" aria-label="按操作类型筛选">
        <option value="">全部动作</option>
        <option v-for="[key, label] in actionOptions" :key="key" :value="key">{{ label }}</option>
      </select>
      <input
        v-model="targetFilter"
        class="input toolbar__search"
        type="search"
        placeholder="按目标用户 ID 筛选…"
        aria-label="按目标用户 ID 筛选审计日志"
      />
      <span class="toolbar__count">共 {{ total }} 条</span>
    </div>

    <div class="card audit__panel">
      <div class="table-wrap" tabindex="0" role="region" aria-label="审计日志列表">
        <table class="table">
          <thead>
            <tr>
              <th>时间</th>
              <th>操作者</th>
              <th>动作</th>
              <th>目标</th>
              <th>变更</th>
              <th>来源 IP</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="log in items" :key="log.id">
              <td class="table__mono table__date">{{ formatDateTime(log.created_at) }}</td>
              <!--
                只显示角色，不显示邮箱：普通管理员能读全部审计日志，
                若这里放出邮箱，其中绝大多数是超级管理员的账号，
                等于绕过「普通管理员看不到更高层级账号」的约束。
                具体是哪一位可用来源 IP 辅助对账。
              -->
              <td>
                <span class="oprole" :class="`oprole--${log.operator_role || 'unknown'}`">
                  {{ roleLabel(log.operator_role) }}
                </span>
              </td>
              <td>
                <span class="tag">{{ actionText(log.action) }}</span>
              </td>
              <td class="table__mono">{{ log.target_type }}#{{ log.target_id }}</td>
              <td class="table__mono table__change">{{ detailText(log.detail) }}</td>
              <td class="table__mono table__date">{{ log.ip ?? '—' }}</td>
            </tr>
            <tr v-if="!loading && !items.length">
              <td colspan="6" class="table__empty">暂无审计记录</td>
            </tr>
            <tr v-if="loading">
              <td colspan="6" class="table__empty">加载中…</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="pager">
        <button class="btn btn-ghost btn--sm" :disabled="page <= 1" @click="goto(page - 1)">上一页</button>
        <span class="pager__info">{{ page }} / {{ totalPages }}</span>
        <button class="btn btn-ghost btn--sm" :disabled="page >= totalPages" @click="goto(page + 1)">
          下一页
        </button>
      </div>
    </div>

    <p class="audit__note">
      审计记录与业务变更写在同一事务中——「改了」与「留痕」要么都生效、要么都不生效，
      不会出现操作成功却没有记录的缺口。
    </p>
  </div>
</template>

<style scoped>
.toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  margin-bottom: 18px;
}
.toolbar__search {
  flex: 1 1 220px;
  min-width: 160px;
  height: 40px;
  padding: 0 16px;
  border-radius: 999px;
  border-width: 1px;
  font-size: 0.86rem;
}
.toolbar__select {
  flex: 0 0 168px;
  height: 40px;
  padding: 0 14px;
  border-radius: 999px;
  border-width: 1px;
  font-size: 0.85rem;
}
.toolbar__count {
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--text3);
  margin-left: auto;
  font-variant-numeric: tabular-nums;
}

.audit__panel { padding: 0; overflow: hidden; }

.table-wrap { overflow: auto; max-block-size: min(640px, 72vh); }
.table { width: 100%; border-collapse: separate; border-spacing: 0; font-size: 0.85rem; }
.table thead { position: sticky; top: 0; z-index: 1; }
.table th {
  text-align: left;
  font-weight: 600;
  color: var(--text3);
  font-size: 0.75rem;
  padding: 13px 16px;
  border-bottom: 1px solid var(--hairline);
  white-space: nowrap;
  background: var(--panel2);
}
.table td {
  padding: 13px 16px;
  border-bottom: 1px solid var(--hairline);
  transition: background-color 0.14s;
}
.table tbody tr:last-child td { border-bottom: none; }
.table tbody tr:hover td { background: var(--panel2); }
.table__mono { font-family: var(--mono); font-size: 0.78rem; }
.table__date { color: var(--text3); white-space: nowrap; }

.oprole {
  display: inline-block;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 0.73rem;
  font-weight: 650;
  white-space: nowrap;
  background: var(--panel2);
  color: var(--text2);
}
.oprole--super_admin {
  background: var(--primary-soft);
  color: var(--prim);
}
.oprole--admin {
  background: rgba(72, 187, 120, 0.14);
  color: var(--success);
}
.oprole--user {
  background: var(--panel2);
  color: var(--text3);
}
.oprole--unknown {
  background: var(--panel2);
  color: var(--text3);
  font-style: italic;
}

.table__change { color: var(--prim); }
.table__empty { text-align: center; color: var(--text3); padding: 32px 0; }

.tag {
  display: inline-block;
  font-size: 0.72rem;
  padding: 3px 9px;
  border-radius: 999px;
  font-weight: 600;
  background: var(--panel2);
  border: 1px solid var(--hairline);
  color: var(--text2);
  white-space: nowrap;
}

.pager {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 14px;
  padding: 14px;
  border-top: 1px solid var(--hairline);
}
.pager__info { font-size: 0.82rem; color: var(--text2); font-family: var(--mono); }

.audit__note { margin-top: 14px; font-size: 0.75rem; color: var(--text3); line-height: 1.6; }
</style>
