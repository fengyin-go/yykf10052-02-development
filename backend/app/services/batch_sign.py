"""批量签名领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class BatchSignService(BaseModuleService):
    MODULE = "batch_sign"
    ENTITY = "批量签名"
    OPERATION_TERM = "批次确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["批次编号", "待签数量", "完成数量", "批次状态", "负责人", "附注"]
    REQUIRED_FIELDS = ["批次编号", "待签数量", "完成数量"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"批次确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
