"""业务路由汇总：容量看板固定路径先注册，通用模块资源路由兜底。"""
from __future__ import annotations

from app.routers import dispatch, resource

ROUTERS = [dispatch, resource]
