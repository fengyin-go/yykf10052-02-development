"""在线验证领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class OcspService(BaseModuleService):
    MODULE = "ocsp"
    ENTITY = "在线验证"
    OPERATION_TERM = "验证确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["验证编号", "证书编号", "验证时间", "验证结果", "负责人", "附注"]
    REQUIRED_FIELDS = ["验证编号", "证书编号", "验证时间"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"验证确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
