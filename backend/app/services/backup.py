"""密钥备份领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class BackupService(BaseModuleService):
    MODULE = "backup"
    ENTITY = "密钥备份"
    OPERATION_TERM = "备份确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["备份编号", "备份日期", "备份方式", "恢复测试", "负责人", "附注"]
    REQUIRED_FIELDS = ["备份编号", "备份日期", "备份方式"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"备份确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
