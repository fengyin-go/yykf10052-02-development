"""时间戳服务领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class TimestampService(BaseModuleService):
    MODULE = "timestamp"
    ENTITY = "时间戳"
    OPERATION_TERM = "时间戳确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["时间戳编号", "签章时间", "时间戳令牌", "验证状态", "负责人", "附注"]
    REQUIRED_FIELDS = ["时间戳编号", "签章时间", "时间戳令牌"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"时间戳确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
