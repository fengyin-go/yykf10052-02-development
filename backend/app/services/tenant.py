"""租户隔离领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class TenantService(BaseModuleService):
    MODULE = "tenant"
    ENTITY = "租户"
    OPERATION_TERM = "租户确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["租户编号", "租户名称", "签章额度", "隔离模式", "负责人", "附注"]
    REQUIRED_FIELDS = ["租户编号", "租户名称", "签章额度"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"租户确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
