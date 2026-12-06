<template>
  <section class="page" data-testid="capacity-board">
    <header class="page-head">
      <div>
        <h2>签名通道容量看板</h2>
        <p class="page-desc">
          向值班员展示各通道可用名额：区分「凭据已发未采纳」与真空位，派单待办随采纳状态同步。
        </p>
      </div>
      <div class="page-actions">
        <label class="channel-switch">
          <span>通道</span>
          <select v-model="selectedChannel" data-testid="channel-switch" @change="reload">
            <option value="">全部通道</option>
            <option v-for="card in allChannels" :key="card.通道编号" :value="card.通道编号">
              {{ card.通道编号 }}
            </option>
          </select>
        </label>
        <button class="btn" data-testid="board-refresh" type="button" @click="reload">刷新看板</button>
      </div>
    </header>

    <p v-if="errorMessage" class="error-text" role="alert">{{ errorMessage }}</p>

    <div class="stat-row">
      <article v-for="card in board?.通道看板 ?? []" :key="card.通道编号" class="stat-card">
        <span class="stat-label">{{ card.通道编号 }} 真空位</span>
        <strong class="stat-value" data-testid="free-slot">{{ card.真空位 }} / {{ card.并发上限 }}</strong>
        <span class="stat-sub">已采纳 {{ card.已采纳占位 }} · 待采纳 {{ card.待采纳占位 }}</span>
      </article>
    </div>

    <h3 class="section-title">名额明细</h3>
    <div v-for="card in board?.通道看板 ?? []" :key="`slots-${card.通道编号}`" class="slot-board">
      <h4>{{ card.通道编号 }}（上限 {{ card.并发上限 }}）</h4>
      <div class="slot-grid">
        <div
          v-for="(slot, index) in card.名额明细"
          :key="`${card.通道编号}-${index}`"
          class="slot"
          :class="slotClass(slot.类型)"
          :data-testid="`slot-${card.通道编号}-${index}`"
        >
          <strong>{{ slot.类型 }}</strong>
          <template v-if="slot.类型 !== '真空位'">
            <span>凭据：{{ slot.凭据编号 }}</span>
            <span>请求：{{ slot.请求编号 }}（{{ slot.值班员 }}）</span>
            <span>采纳：{{ slot.采纳状态 }}</span>
          </template>
        </div>
      </div>
    </div>

    <h3 class="section-title">派单待办（办理中的请求）</h3>
    <div class="table-scroll">
      <table class="data-table">
        <thead>
          <tr>
            <th>请求编号</th>
            <th>请求摘要</th>
            <th>通道</th>
            <th>值班员</th>
            <th>请求状态</th>
            <th>凭据编号</th>
            <th>凭据状态</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in board?.派单待办 ?? []" :key="row.请求编号" :data-status="row.请求状态">
            <td>{{ row.请求编号 }}</td>
            <td>{{ row.请求摘要 }}</td>
            <td>{{ row.通道编号 }}</td>
            <td>{{ row.值班员 }}</td>
            <td>{{ row.请求状态 }}</td>
            <td>{{ row.凭据编号 || '—' }}</td>
            <td>
              <span :class="['badge', row.凭据状态 === '待采纳' ? 'badge-wait' : 'badge-ok']">
                {{ row.凭据状态 || '未派单' }}
              </span>
            </td>
            <td class="row-actions">
              <button
                v-if="!row.凭据编号"
                class="link"
                type="button"
                :data-testid="`issue-${row.请求编号}`"
                @click="issue(row)"
              >
                签发凭据
              </button>
              <button
                v-if="row.凭据状态 === '待采纳'"
                class="link"
                type="button"
                :data-testid="`adopt-${row.凭据编号}`"
                @click="adopt(row.通道编号, row.凭据编号)"
              >
                采纳凭据
              </button>
              <button
                v-if="row.凭据编号"
                class="link danger"
                type="button"
                :data-testid="`revoke-${row.凭据编号}`"
                @click="revoke(row.通道编号, row.凭据编号)"
              >
                撤回
              </button>
            </td>
          </tr>
          <tr v-if="!(board?.派单待办.length)">
            <td colspan="8" class="empty-state">暂无办理中的请求</td>
          </tr>
        </tbody>
      </table>
    </div>

    <h3 class="section-title">凭据核对（进程重启续办专用）</h3>
    <form class="filter-bar verify-bar" @submit.prevent="verify">
      <label class="filter-item">
        <span>通道编号</span>
        <input v-model="verifyForm.channel" placeholder="如 Q1" data-testid="verify-channel" required />
      </label>
      <label class="filter-item">
        <span>接单凭据编号</span>
        <input v-model="verifyForm.ticket" placeholder="如 DISP-0002" data-testid="verify-ticket" required />
      </label>
      <button class="btn primary" data-testid="verify-submit" type="submit">核对凭据</button>
    </form>
    <div v-if="verifyResult" class="verify-result" :data-testid="verifyResult.有效 ? 'verify-valid' : 'verify-invalid'">
      <p><strong>{{ verifyResult.凭据编号 }}</strong> · {{ verifyResult.提示 }}</p>
      <p class="stat-sub">
        凭据状态：{{ verifyResult.凭据状态 }} ｜ 采纳状态：{{ verifyResult.采纳状态 }}
        ｜ 是否占位：{{ verifyResult.占用名额 ? '是' : '否' }}
        <template v-if="verifyResult.有效 && verifyResult.凭据状态 === '待采纳'">
          <button
            class="link"
            type="button"
            :data-testid="`verify-adopt-${verifyResult.凭据编号}`"
            @click="adopt(verifyResult.通道编号, verifyResult.凭据编号)"
          >
            持原凭据采纳
          </button>
        </template>
      </p>
    </div>

    <h3 class="section-title">已释放名额（签完 / 撤回，可查询不占位）</h3>
    <div class="table-scroll">
      <table class="data-table">
        <thead>
          <tr>
            <th>凭据编号</th>
            <th>请求编号</th>
            <th>通道</th>
            <th>值班员</th>
            <th>凭据状态</th>
            <th>采纳状态</th>
            <th>结案时间</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in board?.已释放名额 ?? []" :key="row.凭据编号">
            <td>{{ row.凭据编号 }}</td>
            <td>{{ row.请求编号 }}</td>
            <td>{{ row.通道编号 }}</td>
            <td>{{ row.值班员 }}</td>
            <td>{{ row.凭据状态 }}</td>
            <td>{{ row.采纳状态 }}</td>
            <td>{{ row.结案时间 || '—' }}</td>
          </tr>
          <tr v-if="!(board?.已释放名额.length)">
            <td colspan="7" class="empty-state">暂无已释放名额</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'

import {
  adoptTicket,
  issueTicket,
  listEntries,
  loadCapacityBoard,
  revokeTicket,
  verifyTicket,
} from '@/api/backend-service'
import type { CapacityBoard, DispatchTodo, TicketVerify } from '@/data/types'

const board = ref<CapacityBoard | null>(null)
const selectedChannel = ref('')
const errorMessage = ref('')
const verifyForm = ref({ channel: 'Q1', ticket: '' })
const verifyResult = ref<TicketVerify | null>(null)

const allChannels = ref<CapacityBoard['通道看板']>([])

function slotClass(type: string): string {
  if (type === '真空位') return 'slot-free'
  return type === '待采纳名额' ? 'slot-wait' : 'slot-busy'
}

async function reload() {
  errorMessage.value = ''
  try {
    const payload = await loadCapacityBoard(selectedChannel.value || undefined)
    board.value = payload
    if (!selectedChannel.value) allChannels.value = payload.通道看板
    if (!allChannels.value.length) allChannels.value = payload.通道看板
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '容量看板读取失败'
  }
}

async function runAndRefresh(task: () => Promise<{ ok: boolean; message: string }>) {
  errorMessage.value = ''
  try {
    const result = await task()
    if (!result.ok) throw new Error(result.message)
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '操作失败'
  }
}

function issue(row: DispatchTodo) {
  // 待办列表来自请求记录，id 通过请求编号在请求清单中映射；这里用后端通用列表补齐。
  void runAndRefresh(async () => {
    const requestId = await resolveRequestId(row.请求编号)
    return issueTicket(requestId, row.值班员)
  })
}

async function resolveRequestId(requestNo: string): Promise<number> {
  const payload = await listEntries('request')
  const match = payload.items.find((item) => item.请求编号 === requestNo)
  if (!match) throw new Error(`未找到请求 ${requestNo}`)
  return Number(match.id)
}

function adopt(channelNo: string, ticketNo: string) {
  void runAndRefresh(() => adoptTicket(channelNo, ticketNo))
}

function revoke(channelNo: string, ticketNo: string) {
  void runAndRefresh(() => revokeTicket(channelNo, ticketNo))
}

async function verify() {
  errorMessage.value = ''
  verifyResult.value = null
  try {
    verifyResult.value = await verifyTicket(verifyForm.value.channel, verifyForm.value.ticket)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '凭据核对失败'
  }
}

onMounted(reload)
</script>

<style scoped>
.section-title { font-size: 16px; margin: 22px 0 10px; }
.stat-sub { display: block; color: var(--muted); font-size: 12px; margin-top: 4px; }
.channel-switch span { display: block; font-size: 12px; color: var(--muted); }
.channel-switch select { padding: 8px; border: 1px solid #9eafa4; border-radius: 6px; font: inherit; }
.slot-board { background: #fff; border: 1px solid var(--border); border-radius: 10px; padding: 14px; margin-bottom: 12px; }
.slot-board h4 { margin: 0 0 10px; font-size: 14px; }
.slot-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 10px; }
.slot { border-radius: 8px; padding: 10px 12px; display: flex; flex-direction: column; gap: 4px; font-size: 12px; border: 1px solid var(--border); }
.slot strong { font-size: 13px; }
.slot-busy { background: #e7f0ea; border-color: #708c70; }
.slot-wait { background: #fdf3e2; border-color: #d6a35c; }
.slot-free { background: #f4f6f8; border-style: dashed; color: var(--muted); }
.badge { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 12px; }
.badge-ok { background: #e7f0ea; color: #2f6b46; }
.badge-wait { background: #fdf3e2; color: #9a6a23; }
.link.danger { color: #b42318; }
.verify-bar { align-items: flex-end; }
.verify-result { background: #fff; border: 1px solid var(--border); border-left: 4px solid var(--brand); border-radius: 8px; padding: 10px 14px; margin-top: 10px; }
</style>
