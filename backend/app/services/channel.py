"""签名通道领域服务：字段、状态和动作来自业务配置，容量核算由派单服务负责。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ChannelService(BaseModuleService):
    MODULE = "channel"
    ENTITY = "通道"
    OPERATION_TERM = "通道确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["通道编号", "通道类型", "当前负载", "最大并发", "通道状态", "负责人", "附注"]
    REQUIRED_FIELDS = ["通道编号", "通道类型", "当前负载", "最大并发"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"通道确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
