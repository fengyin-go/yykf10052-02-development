"""批量签章领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class BatchService(BaseModuleService):
    MODULE = "batch"
    ENTITY = "批量签章"
    OPERATION_TERM = "批次确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["批次编号", "任务数量", "完成条数", "开始时间", "负责人", "附注"]
    REQUIRED_FIELDS = ["批次编号", "任务数量", "完成条数"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"批次确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
