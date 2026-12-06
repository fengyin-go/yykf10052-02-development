# 容量看板与派单凭据全场景测试
# 覆盖：真空位/待采纳名额区分、容量拒绝、采纳幂等、进程重启续办、撤回只释放自身名额。
import json
import sqlite3
from contextlib import closing

import pytest

from app.services import SERVICES
from app.store import store


@pytest.fixture(autouse=True)
def fresh_seed():
    """每个用例回到种子初始态：Q1 上限 2，仅 S1 持已采纳凭据在签，S0 已完成。"""
    store.reseed()
    yield


def req_id(number: str) -> int:
    return next(row["id"] for row in store.rows("request") if row["请求编号"] == number)


def ticket_no(number: str) -> str:
    return next(
        row["凭据编号"] for row in store.rows("dispatch") if row["请求编号"] == number
    )


def persisted_records(module: str):
    """绕过内存态直读磁盘文件，模拟“通道进程重启后”新进程看到的持久化数据。"""
    with closing(sqlite3.connect(store.path)) as db:
        encoded = db.execute(
            "SELECT records FROM modules WHERE name=?", (module,)
        ).fetchone()[0]
    return json.loads(encoded)


class TestCapacityBoard:
    def test_initial_board_one_free_slot(self):
        # Q1 上限 2，只有 S1 在签 → 1 个真空位；S0 已完成可查询但不占位。
        board = SERVICES["dispatch"].board("Q1")
        q1 = board["通道看板"][0]
        assert q1["并发上限"] == 2
        assert q1["已采纳占位"] == 1
        assert q1["待采纳占位"] == 0
        assert q1["真空位"] == 1
        kinds = [slot["类型"] for slot in q1["名额明细"]]
        assert kinds == ["已采纳名额", "真空位"]

        numbers = {row["请求编号"] for row in store.rows("request")}
        assert "REQU-S0" in numbers  # 历史完成请求仍可查询
        s0_cap = [
            slot for slot in q1["名额明细"] if slot["请求编号"] == "REQU-S0"
        ]
        assert s0_cap == []  # 已完成请求不占位
        todo = {row["请求编号"]: row for row in board["派单待办"]}
        assert todo["REQU-S1"]["凭据状态"] == "已采纳"
        assert todo["REQU-S2"]["凭据编号"] == ""

    def test_pending_ticket_occupies_a_slot(self):
        # 为 S2 签发有效凭据但暂不采纳 → 看板剩余真空位为 0。
        ticket, message = SERVICES["dispatch"].issue(req_id("REQU-S2"), "S2")
        assert ticket is not None, message
        assert ticket["status"] == "待采纳"
        q1 = SERVICES["dispatch"].board("Q1")["通道看板"][0]
        assert q1["已采纳占位"] == 1
        assert q1["待采纳占位"] == 1
        assert q1["真空位"] == 0
        kinds = {slot["类型"] for slot in q1["名额明细"]}
        assert kinds == {"已采纳名额", "待采纳名额"}

    def test_dispatch_rejected_when_no_free_slot(self):
        # 待采纳凭据也占名额：S2 凭据发出后，S3 的派单必须被拒绝。
        SERVICES["dispatch"].issue(req_id("REQU-S2"), "S2")
        ticket, message = SERVICES["dispatch"].issue(req_id("REQU-S3"), "S3")
        assert ticket is None
        assert "名额已满" in message
        # 被拒绝的派单不得产生任何凭据。
        assert all(
            row["请求编号"] != "REQU-S3" for row in store.rows("dispatch")
        )

    def test_duplicate_issue_is_idempotent(self):
        first, _ = SERVICES["dispatch"].issue(req_id("REQU-S2"), "S2")
        second, message = SERVICES["dispatch"].issue(req_id("REQU-S2"), "S2")
        assert second["凭据编号"] == first["凭据编号"]
        assert "不重复占位" in message
        q1 = SERVICES["dispatch"].board("Q1")["通道看板"][0]
        assert q1["已占用名额"] == 2  # S1 已采纳 + S2 待采纳，没有第三位

    def test_signed_request_releases_slot_then_s3_takes_it(self):
        # 遮住 S2 采纳回包：先给 S2 发凭据（不采纳），再结案 S1 释放名额。
        s2_ticket, _ = SERVICES["dispatch"].issue(req_id("REQU-S2"), "S2")
        _, msg = SERVICES["dispatch"].complete("DISP-S1")
        assert "释放" in msg
        q1 = SERVICES["dispatch"].board("Q1")["通道看板"][0]
        assert q1["已采纳占位"] == 0
        assert q1["待采纳占位"] == 1
        assert q1["真空位"] == 1
        # S1 已完成、不再占位，但仍在请求清单里可查询。
        s1 = next(r for r in store.rows("request") if r["请求编号"] == "REQU-S1")
        assert s1["status"] == "已完成"

        # 另一值班员从看板为 S3 申请空位。
        s3_ticket, issue_msg = SERVICES["dispatch"].issue(req_id("REQU-S3"), "S3")
        assert s3_ticket is not None, issue_msg
        q1 = SERVICES["dispatch"].board("Q1")["通道看板"][0]
        assert q1["待采纳占位"] == 2
        assert q1["真空位"] == 0

        # 进程重启：磁盘上 S2 仍是“待采纳”、S3 仍是“待采纳”，资格没有被撤回。
        disk_dispatch = {row["请求编号"]: row for row in persisted_records("dispatch")}
        assert disk_dispatch["REQU-S2"]["status"] == "待采纳"
        assert disk_dispatch["REQU-S3"]["status"] == "待采纳"

        # 接班人持 S2 原凭据重新采纳：幂等成功，不能再占一位。
        adopted, adopt_msg = SERVICES["dispatch"].adopt(s2_ticket["凭据编号"])
        assert adopted is not None
        assert adopted["status"] == "已采纳"
        q1 = SERVICES["dispatch"].board("Q1")["通道看板"][0]
        assert q1["已占用名额"] == 2
        assert q1["已采纳占位"] == 1
        assert q1["待采纳占位"] == 1
        assert "不重复占用名额" not in adopt_msg  # 首次采纳正常受理

    def test_adopt_is_idempotent_after_restart_and_late_reply(self):
        s2_ticket, _ = SERVICES["dispatch"].issue(req_id("REQU-S2"), "S2")
        adopted, _ = SERVICES["dispatch"].adopt(s2_ticket["凭据编号"])
        assert adopted["采纳状态"] == "已采纳"
        # 采纳回包迟到 / 重启后续办：再次采纳只能确认既有受理结果。
        again, message = SERVICES["dispatch"].adopt(s2_ticket["凭据编号"])
        assert again is not None
        assert "已获采纳" in message
        assert again["凭据编号"] == s2_ticket["凭据编号"]
        # 同一凭据最多一个名额：没有产生第二条 S2 凭据。
        s2_rows = [t for t in store.rows("dispatch") if t["请求编号"] == "REQU-S2"]
        assert len(s2_rows) == 1
        q1 = SERVICES["dispatch"].board("Q1")["通道看板"][0]
        assert q1["已占用名额"] == 2  # S1 + S2

    def test_verify_ticket_distinguishes_accepted_from_pending(self):
        s2_ticket, _ = SERVICES["dispatch"].issue(req_id("REQU-S2"), "S2")
        # 重启前核对：待采纳，仍需通道确认。
        pending_check = SERVICES["dispatch"].verify_ticket("Q1", s2_ticket["凭据编号"])
        assert pending_check["有效"] is True
        assert pending_check["凭据状态"] == "待采纳"
        assert pending_check["占用名额"] is True
        assert "仍需通道采纳确认" in pending_check["提示"]

        SERVICES["dispatch"].adopt(s2_ticket["凭据编号"])
        # 重新打开看板核对：已获受理，可直接续办。
        accepted_check = SERVICES["dispatch"].verify_ticket("Q1", s2_ticket["凭据编号"])
        assert accepted_check["凭据状态"] == "已采纳"
        assert "已获通道采纳" in accepted_check["提示"]

        # 重启后新进程直读磁盘，核对结果与重启前一致。
        disk = {row["凭据编号"]: row for row in persisted_records("dispatch")}
        assert disk[s2_ticket["凭据编号"]]["status"] == "已采纳"

        # 不存在/不属于该通道的凭据不能办理。
        bad = SERVICES["dispatch"].verify_ticket("Q1", "DISP-9999")
        assert bad["有效"] is False
        bad_channel = SERVICES["dispatch"].verify_ticket("Q2", s2_ticket["凭据编号"])
        assert bad_channel["有效"] is False

    def test_revoke_s3_only_releases_its_own_slot(self):
        s2_ticket, _ = SERVICES["dispatch"].issue(req_id("REQU-S2"), "S2")
        SERVICES["dispatch"].complete("DISP-S1")
        s3_ticket, _ = SERVICES["dispatch"].issue(req_id("REQU-S3"), "S3")
        SERVICES["dispatch"].adopt(s2_ticket["凭据编号"])
        assert SERVICES["dispatch"].board("Q1")["通道看板"][0]["真空位"] == 0

        # 撤回 S3：只释放 S3 自己的名额，S2 不受影响。
        revoked, message = SERVICES["dispatch"].revoke(s3_ticket["凭据编号"])
        assert revoked is not None, message
        q1 = SERVICES["dispatch"].board("Q1")["通道看板"][0]
        assert q1["真空位"] == 1
        assert q1["已占用名额"] == 1
        held = [slot for slot in q1["名额明细"] if slot["类型"] != "真空位"]
        assert len(held) == 1 and held[0]["请求编号"] == "REQU-S2"

        s3_req = next(r for r in store.rows("request") if r["请求编号"] == "REQU-S3")
        assert s3_req["status"] == "已撤回"
        # 已撤回凭据进入“已释放名额”，仍可查询但不占位。
        released = {row["请求编号"]: row for row in SERVICES["dispatch"].board()["已释放名额"]}
        assert "REQU-S3" in released and released["REQU-S3"]["凭据状态"] == "已撤回"
        # 撤回幂等：再次撤回不改变名额账。
        again, msg = SERVICES["dispatch"].revoke(s3_ticket["凭据编号"])
        assert again["status"] == "已撤回"
        assert SERVICES["dispatch"].board("Q1")["通道看板"][0]["真空位"] == 1

    def test_completed_ticket_cannot_be_revoked_and_complete_is_idempotent(self):
        _, _ = SERVICES["dispatch"].complete("DISP-S1")
        ticket, message = SERVICES["dispatch"].revoke("DISP-S1")
        assert ticket is None
        assert "已结案" in message
        again, msg = SERVICES["dispatch"].complete("DISP-S1")
        assert again["status"] == "已结案"
        assert "已释放" in msg

    def test_request_side_actions_sync_dispatch_todo(self):
        # 从签名请求侧采纳/结案，派单待办与名额账同步更新。
        s2 = req_id("REQU-S2")
        ticket, _ = SERVICES["dispatch"].issue(s2, "S2")
        entry, message = SERVICES["request"].run_action(s2, "采纳凭据")
        assert entry is not None, message
        todo = {r["请求编号"]: r for r in SERVICES["dispatch"].board()["派单待办"]}
        assert todo["REQU-S2"]["凭据状态"] == "已采纳"
        assert todo["REQU-S2"]["请求状态"] == "办理中"

        entry, message = SERVICES["request"].run_action(s2, "签名完成")
        assert entry is not None, message
        q1 = SERVICES["dispatch"].board("Q1")["通道看板"][0]
        assert q1["真空位"] == 1  # S2 结案释放名额，S1 仍在签
        assert entry["status"] == "已完成"

        # 待派单请求直接撤回：从未发凭据，不影响名额。
        s3 = req_id("REQU-S3")
        entry, message = SERVICES["request"].run_action(s3, "撤回记录")
        assert entry["status"] == "已撤回"
        assert "不涉及名额" in message

    def test_concurrent_submissions_only_take_real_slots(self):
        # S1 结案后只剩 2 个名额；S2、S3 同时派单成功，第四个派单必须被拒。
        SERVICES["dispatch"].complete("DISP-S1")
        ok_ids = []
        for number in ("REQU-S2", "REQU-S3"):
            ticket, message = SERVICES["dispatch"].issue(req_id(number), number[-2:])
            assert ticket is not None, message
            ok_ids.append(ticket["凭据编号"])
        assert len(set(ok_ids)) == 2
        # 新建一个请求模拟同时到达的第三个派单（上限 2，已被 S2/S3 占满）。
        extra, missing = SERVICES["request"].create_entry({
            "请求编号": "REQU-S4",
            "请求摘要": "超额并发请求",
            "请求时间": "2026-12-06 10:00",
            "签名类型": "RSA-SHA256",
            "通道编号": "Q1",
            "负责人": "S4",
        })
        assert not missing
        rejected, message = SERVICES["dispatch"].issue(extra["id"], "S4")
        assert rejected is None
        assert "名额已满" in message
        q1 = SERVICES["dispatch"].board("Q1")["通道看板"][0]
        assert q1["已占用名额"] == 2 and q1["真空位"] == 0

    def test_q2_isolated_capacity(self):
        # Q2 上限 1，与 Q1 名额互不影响。
        extra, _ = SERVICES["request"].create_entry({
            "请求编号": "REQU-Q2A",
            "请求摘要": "Q2 通道请求",
            "请求时间": "2026-12-06 10:05",
            "签名类型": "RSA-SHA256",
            "通道编号": "Q2",
            "负责人": "S5",
        })
        ticket, _ = SERVICES["dispatch"].issue(extra["id"], "S5")
        assert ticket is not None and ticket["通道编号"] == "Q2"
        q2 = SERVICES["dispatch"].board("Q2")["通道看板"][0]
        assert q2["并发上限"] == 1 and q2["真空位"] == 0
        q1 = SERVICES["dispatch"].board("Q1")["通道看板"][0]
        assert q1["真空位"] == 1  # Q1 不受 Q2 影响
