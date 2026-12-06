/** 工作台的记录、分页结果与操作回执。 */

export type EntryRow = {
  id: number
  status: string
  pending: boolean
  abnormal: boolean
  [field: string]: string | number | boolean
}

export type ModuleMeta = {
  key: string
  name: string
  entity: string
  desc: string
  fields: string[]
  statuses: string[]
  actions: string[]
  actionTargets: Record<string, string>
  hold?: { action: string; source: string; match_field: string; source_status: string; message: string } | null
  metrics: string[]
}

export type PageResult = {
  items: EntryRow[]
  total: number
  page: number
  size: number
}

export type ActionResult = {
  ok: boolean
  message: string
}

export type OverviewResult = {
  cards: { label: string; value: number }[]
  modules: { name: string; created: number; pending: number; abnormal: number }[]
}

export type SlotDetail = {
  类型: '已采纳名额' | '待采纳名额' | '真空位'
  凭据编号: string
  请求编号: string
  值班员: string
  凭据状态: string
  采纳状态: string
  签发时间: string
  采纳时间: string
}

export type ChannelBoard = {
  通道编号: string
  并发上限: number
  已采纳占位: number
  待采纳占位: number
  已占用名额: number
  真空位: number
  当前负载: number
  名额明细: SlotDetail[]
}

export type DispatchTodo = {
  请求编号: string
  请求摘要: string
  通道编号: string
  值班员: string
  请求状态: string
  凭据编号: string
  凭据状态: string
  采纳状态: string
}

export type ReleasedSlot = {
  凭据编号: string
  请求编号: string
  通道编号: string
  值班员: string
  凭据状态: string
  采纳状态: string
  结案时间: string
}

export type CapacityBoard = {
  通道看板: ChannelBoard[]
  派单待办: DispatchTodo[]
  已释放名额: ReleasedSlot[]
}

export type TicketVerify = {
  有效: boolean
  通道编号: string
  凭据编号: string
  凭据状态: string
  采纳状态: string
  请求编号: string
  值班员?: string
  占用名额: boolean
  提示: string
}
