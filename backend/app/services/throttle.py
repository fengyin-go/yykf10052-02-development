"""频率限制领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ThrottleService(BaseModuleService):
    MODULE = "throttle"
    ENTITY = "频率"
    OPERATION_TERM = "限制确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["限制编号", "请求上限", "时间窗口", "超限动作", "负责人", "附注"]
    REQUIRED_FIELDS = ["限制编号", "请求上限", "时间窗口"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"限制确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
