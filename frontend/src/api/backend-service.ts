import { request } from './client'
import { moduleMeta } from '@/data/modules'
import type {
  ActionResult,
  CapacityBoard,
  EntryRow,
  OverviewResult,
  PageResult,
  TicketVerify,
} from '@/data/types'

export { moduleMeta }

export async function listEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<PageResult> {
  const query = new URLSearchParams(filters)
  query.set('size', '200')
  const items: EntryRow[] = []
  for (let page = 1; ; page++) {
    query.set('page', String(page))
    const response = await request(`/api/${key}?${query}`)
    if (!response.ok) throw new Error('业务数据读取失败')
    const result: PageResult = await response.json()
    items.push(...result.items)
    if (!result.items.length || items.length >= result.total) {
      return { ...result, items, total: items.length }
    }
  }
}

export async function createEntry(
  key: string,
  values: Record<string, string>,
): Promise<ActionResult> {
  const response = await request(`/api/${key}`, {
    method: 'POST',
    body: JSON.stringify({ values }),
  })
  return await response.json()
}

export async function runAction(
  key: string,
  id: number,
  action: string,
): Promise<ActionResult> {
  const response = await request(`/api/${key}/${id}/actions`, {
    method: 'POST',
    body: JSON.stringify({ action }),
  })
  return await response.json()
}

export async function downloadEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<void> {
  const query = new URLSearchParams(filters).toString()
  const response = await request(`/api/${key}/export?${query}`)
  if (!response.ok) throw new Error('业务数据导出失败')
  const url = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `${key}.csv`
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  URL.revokeObjectURL(url)
}

export async function loadOverview(): Promise<OverviewResult> {
  const response = await request('/api/overview')
  if (!response.ok) throw new Error('运营概览读取失败')
  return await response.json()
}

// 容量看板专用接口。
export async function loadCapacityBoard(channel?: string): Promise<CapacityBoard> {
  const query = new URLSearchParams()
  if (channel) query.set('channel', channel)
  const suffix = query.toString() ? `?${query}` : ''
  const response = await request(`/api/dispatch/board${suffix}`)
  if (!response.ok) throw new Error('容量看板读取失败')
  return await response.json()
}

export async function verifyTicket(channelNo: string, ticketNo: string): Promise<TicketVerify> {
  const query = new URLSearchParams({ channel: channelNo, ticket: ticketNo })
  const response = await request(`/api/dispatch/tickets/verify?${query}`)
  if (!response.ok) throw new Error('凭据核对失败')
  return await response.json()
}

async function postDispatch(path: string, body: Record<string, unknown>): Promise<ActionResult> {
  const response = await request(path, {
    method: 'POST',
    body: JSON.stringify(body),
  })
  if (!response.ok) throw new Error('派单动作未送达')
  return await response.json()
}

export function issueTicket(requestId: number, operator = ''): Promise<ActionResult> {
  return postDispatch('/api/dispatch/tickets/issue', { request_id: requestId, operator })
}

export function adoptTicket(channelNo: string, ticketNo: string): Promise<ActionResult> {
  return postDispatch('/api/dispatch/tickets/adopt', {
    channel_no: channelNo,
    ticket_no: ticketNo,
  })
}

export function completeTicket(channelNo: string, ticketNo: string): Promise<ActionResult> {
  return postDispatch('/api/dispatch/tickets/complete', {
    channel_no: channelNo,
    ticket_no: ticketNo,
  })
}

export function revokeTicket(channelNo: string, ticketNo: string): Promise<ActionResult> {
  return postDispatch('/api/dispatch/tickets/revoke', {
    channel_no: channelNo,
    ticket_no: ticketNo,
  })
}
