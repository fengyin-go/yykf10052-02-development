"""链上存证领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class NotarizeService(BaseModuleService):
    MODULE = "notarize"
    ENTITY = "存证"
    OPERATION_TERM = "存证确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["存证编号", "交易哈希", "存证时间", "区块高度", "负责人", "附注"]
    REQUIRED_FIELDS = ["存证编号", "交易哈希", "存证时间"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"存证确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
