"""容量看板路由：派单台专用的只读看板与派单/采纳/撤回动作。

与通用资源路由并列注册（在其之前），固定路径优先于 /api/{module} 动态匹配。
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.schemas import ActionResult, DispatchIssuePayload, DispatchTicketPayload
from app.services import SERVICES

router = APIRouter(prefix="/api/dispatch", tags=["容量看板"])


def _dispatch():
    return SERVICES["dispatch"]


@router.get("/board")
def capacity_board(channel: str | None = Query(default=None, description="可选通道编号过滤")):
    """容量看板：各通道上限/占位/真空位、名额明细、派单待办与已释放名额。"""
    try:
        return _dispatch().board(channel)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc).strip("'")) from exc


@router.get("/tickets/verify")
def verify_ticket(
    channel: str = Query(..., description="通道编号"),
    ticket: str = Query(..., description="接单凭据编号"),
):
    """接班人持原凭据核对：此前已获受理还是仍需通道确认；进程重启后结果不变。"""
    return _dispatch().verify_ticket(channel, ticket)


@router.post("/tickets/issue", response_model=ActionResult)
def issue_ticket(payload: DispatchIssuePayload) -> ActionResult:
    """从看板为签名请求申请空位并签发凭据；无真空位时拒绝，待采纳凭据立即占位。"""
    entry, message = _dispatch().issue(payload.request_id, payload.operator or "")
    return ActionResult(ok=entry is not None, message=message, entry=entry)


@router.post("/tickets/adopt", response_model=ActionResult)
def adopt_ticket(payload: DispatchTicketPayload) -> ActionResult:
    """签名请求侧依据凭据完成独立采纳；迟到回包或重启后重放均幂等。"""
    entry, message = _dispatch().adopt(payload.ticket_no)
    return ActionResult(ok=entry is not None, message=message, entry=entry)


@router.post("/tickets/complete", response_model=ActionResult)
def complete_ticket(payload: DispatchTicketPayload) -> ActionResult:
    """签名完成结案，释放凭据占用的名额。"""
    entry, message = _dispatch().complete(payload.ticket_no)
    return ActionResult(ok=entry is not None, message=message, entry=entry)


@router.post("/tickets/revoke", response_model=ActionResult)
def revoke_ticket(payload: DispatchTicketPayload) -> ActionResult:
    """撤回凭据，仅释放该凭据自身名额。"""
    entry, message = _dispatch().revoke(payload.ticket_no)
    return ActionResult(ok=entry is not None, message=message, entry=entry)
