"""加密机状态领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class HsmService(BaseModuleService):
    MODULE = "hsm"
    ENTITY = "加密机"
    OPERATION_TERM = "状态确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["设备编号", "运行状态", "密钥槽数", "温度读数", "负责人", "附注"]
    REQUIRED_FIELDS = ["设备编号", "运行状态", "密钥槽数"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"状态确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
