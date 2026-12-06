"""派单领域服务：通道容量看板、接单凭据的签发/采纳/撤回/结案与派单待办。

不变量（容量规则）：
1. 每个已发出且仍然有效的凭据（待采纳/已采纳）最多占用一个通道名额；
2. 同时提交的派单只能占用实际可用名额，待采纳凭据也占其中一份；
3. 签完（结案）或撤回的凭据立即释放名额，已完成/已撤回的请求不再占位；
4. 采纳是请求侧的独立动作，迟到或进程重启后凭原凭据重试必须幂等，
   既不能撤回已发资格，也不能让同一请求再占一个名额。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from app.services.base import BaseModuleService
from app.store import store

# 仍占用通道名额的凭据状态 / 采纳状态。
ACTIVE_TICKET_STATUS = ("待采纳", "已采纳")
RELEASED_TICKET_STATUS = ("已结案", "已撤回")
# 仍在通道流程中的请求状态；已完成/已撤回不占位。
ACTIVE_REQUEST_STATUS = ("待派单", "办理中")


def now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class DispatchService(BaseModuleService):
    MODULE = "dispatch"
    ENTITY = "接单凭据"
    OPERATION_TERM = "凭据受理"
    LIST_FIELDS = [
        "凭据编号", "请求编号", "通道编号", "值班员", "采纳状态",
        "签发时间", "采纳时间", "结案时间", "负责人", "附注",
    ]
    REQUIRED_FIELDS = ["凭据编号", "请求编号", "通道编号"]
    STATUS_ORDER = ["待采纳", "已采纳", "已结案", "已撤回"]
    ACTION_RULES = {
        "采纳凭据": "已采纳",
        "签名完成": "已结案",
        "撤回凭据": "已撤回",
    }
    NEGATIVE_ACTIONS = ["撤回凭据"]

    # ------------------------------------------------------------------ 容量
    def _channel(self, channel_no: str) -> dict[str, Any] | None:
        return next(
            (row for row in store.rows("channel")
             if row.get("通道编号") == channel_no and row.get("通道状态", "启用") == "启用"),
            None,
        )

    def active_tickets(self, channel_no: str) -> list[dict[str, Any]]:
        return [
            row for row in store.rows(self.MODULE)
            if row.get("通道编号") == channel_no and row.get("status") in ACTIVE_TICKET_STATUS
        ]

    def capacity_of(self, channel_no: str) -> dict[str, Any]:
        """单个通道的名额账：上限、已采纳占位、待采纳占位、真空位。"""
        channel = self._channel(channel_no)
        if channel is None:
            raise KeyError(f"通道 {channel_no} 不存在或已停用")
        limit = int(channel.get("最大并发") or 0)
        tickets = self.active_tickets(channel_no)
        accepted = [t for t in tickets if t["status"] == "已采纳"]
        waiting = [t for t in tickets if t["status"] == "待采纳"]
        used = len(tickets)
        return {
            "通道编号": channel_no,
            "并发上限": limit,
            "已采纳占位": len(accepted),
            "待采纳占位": len(waiting),
            "已占用名额": used,
            "真空位": max(limit - used, 0),
        }

    def has_free_slot(self, channel_no: str) -> bool:
        return self.capacity_of(channel_no)["真空位"] > 0

    # ------------------------------------------------------------------ 看板
    def board(self, channel_no: str | None = None) -> dict[str, Any]:
        channels = [
            row for row in store.rows("channel")
            if channel_no is None or row.get("通道编号") == channel_no
        ]
        channel_cards = []
        for channel in channels:
            no = channel["通道编号"]
            cap = self.capacity_of(no)
            tickets = self.active_tickets(no)
            slots = []
            # 每个名额一格：先摆已采纳（正在签名），再摆待采纳（凭据已发未获采纳），
            # 其余为真空位；看板因此能区分“凭据已给但未采纳”和真正空着的名额。
            for ticket in tickets:
                slots.append({
                    "类型": "已采纳名额" if ticket["status"] == "已采纳" else "待采纳名额",
                    "凭据编号": ticket["凭据编号"],
                    "请求编号": ticket["请求编号"],
                    "值班员": ticket["值班员"],
                    "凭据状态": ticket["status"],
                    "采纳状态": ticket.get("采纳状态"),
                    "签发时间": ticket.get("签发时间"),
                    "采纳时间": ticket.get("采纳时间") or "",
                })
            for index in range(cap["真空位"]):
                slots.append({"类型": "真空位", "凭据编号": "", "请求编号": "",
                              "值班员": "", "凭据状态": "", "采纳状态": "",
                              "签发时间": "", "采纳时间": ""})
            channel_cards.append({
                **cap,
                "当前负载": channel.get("当前负载"),
                "名额明细": slots,
            })

        # 派单待办：正在通道流程里的请求，附上其凭据与采纳情况，状态随采纳动作同步。
        requests_in_flight = []
        for req in store.rows("request"):
            if req.get("status") not in ACTIVE_REQUEST_STATUS:
                continue
            ticket = next(
                (t for t in store.rows(self.MODULE)
                 if t.get("请求编号") == req.get("请求编号")
                 and t.get("status") in ACTIVE_TICKET_STATUS),
                None,
            )
            requests_in_flight.append({
                "请求编号": req.get("请求编号"),
                "请求摘要": req.get("请求摘要"),
                "通道编号": req.get("通道编号"),
                "值班员": req.get("负责人"),
                "请求状态": req.get("status"),
                "凭据编号": ticket.get("凭据编号", "") if ticket else "",
                "凭据状态": ticket.get("status", "") if ticket else "",
                "采纳状态": ticket.get("采纳状态", "") if ticket else "",
            })

        # 已释放名额（签完/撤回）：仍可查询、可核对，但不参与占位。
        released = [
            {
                "凭据编号": row.get("凭据编号"),
                "请求编号": row.get("请求编号"),
                "通道编号": row.get("通道编号"),
                "值班员": row.get("值班员"),
                "凭据状态": row.get("status"),
                "采纳状态": row.get("采纳状态"),
                "结案时间": row.get("结案时间", ""),
            }
            for row in store.rows(self.MODULE)
            if row.get("status") in RELEASED_TICKET_STATUS
        ]
        return {
            "通道看板": channel_cards,
            "派单待办": requests_in_flight,
            "已释放名额": released,
        }

    def verify_ticket(self, channel_no: str, ticket_no: str) -> dict[str, Any]:
        """接班人持原凭据核对：究竟此前已获受理（已采纳），还是仍需通道确认（待采纳）。

        进程重启不改变磁盘上的凭据状态，因此重启后核对结果与重启前一致。
        """
        ticket = next(
            (row for row in store.rows(self.MODULE)
             if row.get("凭据编号") == ticket_no and row.get("通道编号") == channel_no),
            None,
        )
        if ticket is None:
            return {
                "有效": False,
                "通道编号": channel_no,
                "凭据编号": ticket_no,
                "凭据状态": "不存在",
                "采纳状态": "无此凭据",
                "请求编号": "",
                "占用名额": False,
                "提示": "凭据不存在或不属于该通道，不能据此办理",
            }
        active = ticket["status"] in ACTIVE_TICKET_STATUS
        if active:
            hint = ("凭据已获通道采纳，可直接续办，无需再次确认"
                    if ticket["status"] == "已采纳"
                    else "凭据已签发但采纳回包未获确认，仍需通道采纳确认")
        else:
            hint = f"凭据已{ticket['status']}，名额已释放，不能再占用通道"
        return {
            "有效": active,
            "通道编号": channel_no,
            "凭据编号": ticket_no,
            "凭据状态": ticket["status"],
            "采纳状态": ticket.get("采纳状态"),
            "请求编号": ticket.get("请求编号"),
            "值班员": ticket.get("值班员"),
            "占用名额": active,
            "提示": hint,
        }

    # ------------------------------------------------------------------ 动作
    def issue(self, request_id: int, operator: str = "") -> tuple[dict[str, Any] | None, str]:
        """为签名请求派单：有真空位才发凭据，待采纳凭据立即占住一份名额。"""
        with store.edit_many(self.MODULE, "request", "channel"):
            req = store.find("request", request_id)
            if req is None:
                return None, f"签名请求 {request_id} 不存在或已归档"
            if req.get("status") not in ACTIVE_REQUEST_STATUS:
                return None, f"请求 {req.get('请求编号')} 状态为{req.get('status')}，不再参与派单"
            channel_no = req.get("通道编号")
            channel = self._channel(channel_no)
            if channel is None:
                return None, f"通道 {channel_no} 不存在或已停用，无法派单"

            existing = next(
                (row for row in store.rows(self.MODULE)
                 if row.get("请求编号") == req.get("请求编号")
                 and row.get("status") in ACTIVE_TICKET_STATUS),
                None,
            )
            if existing is not None:
                # 重复派单幂等：返回原凭据，绝不新增第二张凭据、不重复占位。
                return existing, f"请求已持有有效凭据 {existing['凭据编号']}，沿用原凭据不重复占位"

            cap = self.capacity_of(channel_no)
            if cap["真空位"] <= 0:
                return None, (
                    f"通道 {channel_no} 名额已满（上限 {cap['并发上限']}，"
                    f"已采纳 {cap['已采纳占位']}、待采纳 {cap['待采纳占位']}），拒绝派单"
                )

            rows = store.rows(self.MODULE)
            ticket_id = max((int(row.get("id", 0)) for row in rows), default=0) + 1
            ticket_no = f"DISP-{ticket_id:04d}"
            issued_at = now_text()
            ticket = {
                "id": ticket_id,
                "status": "待采纳",
                "pending": True,
                "abnormal": False,
                "凭据编号": ticket_no,
                "请求编号": req.get("请求编号"),
                "通道编号": channel_no,
                "值班员": operator or req.get("负责人", ""),
                "采纳状态": "待采纳",
                "签发时间": issued_at,
                "采纳时间": "",
                "结案时间": "",
                "负责人": "派单台",
                "附注": "凭据已签发，等待签名请求侧采纳确认",
            }
            rows.append(ticket)
            req["status"] = "办理中"
            req["pending"] = True
            channel["当前负载"] = cap["已占用名额"] + 1
            return ticket, f"已签发凭据 {ticket_no}，占用通道 {channel_no} 一个名额（待采纳）"

    def adopt(self, ticket_no: str) -> tuple[dict[str, Any] | None, str]:
        """签名请求侧的独立采纳动作：按凭据编号核对后采纳，迟到/重试一律幂等。"""
        with store.edit_many(self.MODULE, "request"):
            ticket = next(
                (row for row in store.rows(self.MODULE) if row.get("凭据编号") == ticket_no),
                None,
            )
            if ticket is None:
                return None, f"凭据 {ticket_no} 不存在，拒绝采纳"
            if ticket["status"] == "已采纳":
                # 采纳回包迟到或进程重启后重放：确认此前已受理，不重复占位、不改状态。
                req = self._sync_request(ticket, "办理中")
                return ticket, f"凭据 {ticket_no} 此前已获采纳，确认受理结果，不重复占用名额"
            if ticket["status"] != "待采纳":
                return None, f"凭据 {ticket_no} 已{ticket['status']}，不能再采纳"
            ticket["status"] = "已采纳"
            ticket["采纳状态"] = "已采纳"
            ticket["采纳时间"] = now_text()
            ticket["附注"] = "签名请求已核对凭据并完成采纳"
            self._sync_request(ticket, "办理中")
            return ticket, f"凭据 {ticket_no} 已采纳，请求进入通道办理"

    def complete(self, ticket_no: str) -> tuple[dict[str, Any] | None, str]:
        """签名完成结案：凭据结案并释放名额，请求转为已完成、不再占位。"""
        with store.edit_many(self.MODULE, "request", "channel"):
            ticket = next(
                (row for row in store.rows(self.MODULE) if row.get("凭据编号") == ticket_no),
                None,
            )
            if ticket is None:
                return None, f"凭据 {ticket_no} 不存在"
            if ticket["status"] in RELEASED_TICKET_STATUS:
                return ticket, f"凭据 {ticket_no} 已{ticket['status']}，名额此前已释放"
            was_active = ticket["status"] in ACTIVE_TICKET_STATUS
            ticket["status"] = "已结案"
            ticket["采纳状态"] = "已结案"
            ticket["结案时间"] = now_text()
            ticket["pending"] = False
            req = self._find_request(ticket)
            if req is not None:
                req["status"] = "已完成"
                req["pending"] = False
            if was_active:
                self._refresh_load(ticket["通道编号"])
            return ticket, f"凭据 {ticket_no} 已结案并释放通道名额"

    def revoke(self, ticket_no: str) -> tuple[dict[str, Any] | None, str]:
        """撤回凭据：只释放该凭据自己的名额；同一请求若曾被重复采纳也不会再占第二位。"""
        with store.edit_many(self.MODULE, "request", "channel"):
            ticket = next(
                (row for row in store.rows(self.MODULE) if row.get("凭据编号") == ticket_no),
                None,
            )
            if ticket is None:
                return None, f"凭据 {ticket_no} 不存在"
            if ticket["status"] == "已撤回":
                return ticket, f"凭据 {ticket_no} 已撤回，名额此前已释放"
            if ticket["status"] == "已结案":
                return None, f"凭据 {ticket_no} 已结案，不能撤回"
            was_active = ticket["status"] in ACTIVE_TICKET_STATUS
            ticket["status"] = "已撤回"
            ticket["采纳状态"] = "已撤回"
            ticket["pending"] = False
            ticket["abnormal"] = True
            req = self._find_request(ticket)
            if req is not None and req.get("status") in ACTIVE_REQUEST_STATUS:
                req["status"] = "已撤回"
                req["pending"] = False
                req["abnormal"] = True
            if was_active:
                self._refresh_load(ticket["通道编号"])
            return ticket, f"凭据 {ticket_no} 已撤回，仅释放它自己占用的名额"

    # ------------------------------------------------------------------ 辅助
    def _find_request(self, ticket: dict[str, Any]) -> dict[str, Any] | None:
        return next(
            (row for row in store.rows("request")
             if row.get("请求编号") == ticket.get("请求编号")),
            None,
        )

    def _sync_request(self, ticket: dict[str, Any], status: str) -> dict[str, Any] | None:
        """采纳状态同步到派单待办：请求状态与凭据保持一致。"""
        req = self._find_request(ticket)
        if req is not None:
            req["status"] = status
            req["pending"] = status not in ("已完成", "已撤回")
        return req

    def _refresh_load(self, channel_no: str) -> None:
        channel = self._channel(channel_no)
        if channel is not None:
            channel["当前负载"] = len(self.active_tickets(channel_no))

    # 通用资源路由仍可列出/查看凭据，但登记与通用动作收口到上面的领域动作。
    def create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        return None, ["派单凭据由容量看板的“签发凭据”动作生成，不支持手工登记"]

    def run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        ticket = store.find(self.MODULE, entry_id)
        if ticket is None:
            return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
        if action == "采纳凭据":
            return self.adopt(ticket["凭据编号"])
        if action == "签名完成":
            return self.complete(ticket["凭据编号"])
        if action == "撤回凭据":
            return self.revoke(ticket["凭据编号"])
        return None, f"动作「{action}」不属于{self.MODULE}可执行范围"
