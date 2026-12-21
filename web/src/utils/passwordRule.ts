/** 密码强度规则校验（与后端 app/modules/user/auth.py::password_weak_reason 严格对齐）。 */

export interface PasswordRuleItem {
  key: 'length' | 'lower' | 'upper' | 'digit'
  label: string
  ok: boolean
}

export function getPasswordRules(password: string): PasswordRuleItem[] {
  return [
    { key: 'length', label: '至少 8 位', ok: password.length >= 8 },
    { key: 'lower', label: '小写字母', ok: /[a-z]/.test(password) },
    { key: 'upper', label: '大写字母', ok: /[A-Z]/.test(password) },
    { key: 'digit', label: '数字', ok: /[0-9]/.test(password) }
  ]
}

/** 返回第一条未满足的密码规则文案；全部满足返回 null。 */
export function passwordWeakReason(password: string): string | null {
  if (password.length < 8) return '密码长度至少 8 位'
  if (!/[a-z]/.test(password)) return '密码需要包含小写字母'
  if (!/[A-Z]/.test(password)) return '密码需要包含大写字母'
  if (!/[0-9]/.test(password)) return '密码需要包含数字'
  return null
}
