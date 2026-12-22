import http from './http'

export interface AiPublicStatus {
  available: boolean
  paused: boolean
  reason: 'ok' | 'paused' | 'no_provider'
  message: string
  active_provider_name?: string | null
  active_model?: string | null
}

/** 获取 AI 对话服务当前是否在线（公开只读，用于对话页展示「没 Token 暂停」提示） */
export async function getAiStatus(): Promise<AiPublicStatus> {
  return (await http.get('/system/ai-status')) as unknown as AiPublicStatus
}

/** 基于高德 IP 定位获取访客参考出发城市（公开只读，失败或海外 IP 返回 null） */
export async function getClientCity(): Promise<string | null> {
  const res = (await http.get('/system/client-city')) as unknown as { city?: string | null }
  return res?.city ?? null
}
