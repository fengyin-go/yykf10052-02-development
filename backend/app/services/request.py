"""签名请求领域服务：请求状态机与派单凭据联动。

请求生命周期：待派单 → 办理中（已发凭据，可能待采纳/已采纳）→ 已完成；
任一在途环节可撤回。采纳是请求侧核对凭据后的独立动作，具体凭据规则在 dispatch 服务。
"""
from __future__ import annotations

from app.services.base import BaseModuleService
from app.store import store


class RequestService(BaseModuleService):
    MODULE = "request"
    ENTITY = "签名请求"
    OPERATION_TERM = "请求确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["请求编号", "请求摘要", "请求时间", "签名类型", "通道编号", "负责人", "附注"]
    REQUIRED_FIELDS = ["请求编号", "请求摘要", "请求时间", "通道编号"]
    STATUS_ORDER = ["待派单", "办理中", "已完成", "已撤回"]
    ACTION_RULES = {"采纳凭据": "办理中", "签名完成": "已完成", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def after_create(self, entry):
        """沿用原有日配额扣减；种子/录入出现非数字配额时不再让整笔登记失败。"""
        cid = entry.get("签名类型", "")
        for row in store.rows("revoke"):
            if row.get("证书编号") == cid:
                entry["abnormal"] = True
                entry["附注"] = "证书已吊销"
                return
        for row in store.rows("limit"):
            try:
                rem = int(row.get("日剩余量", 0))
            except (TypeError, ValueError):
                continue
            if rem <= 0:
                entry["abnormal"] = True
                entry["附注"] = "日配额用完"
                return
            row["日剩余量"] = rem - 1

    def _active_ticket(self, req: dict) -> dict | None:
        from app.services.dispatch import ACTIVE_TICKET_STATUS
        return next(
            (t for t in store.rows("dispatch")
             if t.get("请求编号") == req.get("请求编号")
             and t.get("status") in ACTIVE_TICKET_STATUS),
            None,
        )

    def run_action(self, entry_id: int, action: str):
        """请求侧动作转成凭据领域动作，保证请求状态与派单待办、名额账始终同步。"""
        from app.services import SERVICES

        dispatch = SERVICES["dispatch"]
        with store.edit_many(self.MODULE):
            req = store.find(self.MODULE, entry_id)
            if req is None:
                return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
            ticket = self._active_ticket(req)
            if action == "采纳凭据":
                if ticket is None:
                    return None, "请求尚未派单，没有可核对采纳的接单凭据"
                _, message = dispatch.adopt(ticket["凭据编号"])
                return store.find(self.MODULE, entry_id), message
            if action == "签名完成":
                if ticket is None:
                    return None, "请求没有有效凭据，不能结案"
                _, message = dispatch.complete(ticket["凭据编号"])
                return store.find(self.MODULE, entry_id), message
            if action == "撤回记录":
                if ticket is not None:
                    _, message = dispatch.revoke(ticket["凭据编号"])
                    return store.find(self.MODULE, entry_id), message
                if req.get("status") in ("已完成", "已撤回"):
                    return None, f"请求已{req['status']}，不能撤回"
                # 待派单、从未发凭据：不占名额，直接撤回。
                req["status"] = "已撤回"
                req["pending"] = False
                req["abnormal"] = True
                return req, "签名请求已撤回（未派单，不涉及名额释放）"
            return None, f"动作「{action}」不属于{self.MODULE}可执行范围"
