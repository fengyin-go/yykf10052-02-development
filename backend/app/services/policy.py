"""签名策略领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class PolicyService(BaseModuleService):
    MODULE = "policy"
    ENTITY = "策略"
    OPERATION_TERM = "策略确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["策略名称", "算法类型", "密钥长度", "签名格式", "负责人", "附注"]
    REQUIRED_FIELDS = ["策略名称", "算法类型", "密钥长度"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"策略确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
