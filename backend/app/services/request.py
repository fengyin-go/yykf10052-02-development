"""签名请求领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RequestService(BaseModuleService):
    def after_create(self, entry):
        from app.store import store
        cid = entry.get("签名类型", "")
        for row in store.rows("revoke"):
            if row.get("证书编号") == cid:
                entry["abnormal"] = True; entry["附注"] = "证书已吊销"; return
        for row in store.rows("limit"):
            rem = int(row.get("日剩余量", "0"))
            if rem <= 0: entry["abnormal"] = True; entry["附注"] = "日配额用完"; return
            row["日剩余量"] = str(rem - 1)
    MODULE = "request"
    ENTITY = "签名请求"
    OPERATION_TERM = "请求确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["请求编号", "请求摘要", "请求时间", "签名类型", "负责人", "附注"]
    REQUIRED_FIELDS = ["请求编号", "请求摘要", "请求时间"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"请求确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
