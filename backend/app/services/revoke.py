"""证书吊销领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RevokeService(BaseModuleService):
    MODULE = "revoke"
    ENTITY = "吊销"
    OPERATION_TERM = "吊销确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["吊销编号", "证书编号", "吊销原因", "吊销日期", "负责人", "附注"]
    REQUIRED_FIELDS = ["吊销编号", "证书编号", "吊销原因"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"吊销确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
