"""Durable module records; a write transaction holds its snapshot through validation."""

from contextlib import closing, contextmanager, nullcontext
from contextvars import ContextVar
import json
import os
from pathlib import Path
import sqlite3

from app.seed import SEED_ROWS


class Store:
    def __init__(self):
        self.path = Path(os.environ.get("WORKBENCH_DB", "runtime/workbench.sqlite3"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # 活动事务：(连接, 模块名 -> 内存记录列表)；单模块与跨模块写共用同一套读取逻辑。
        self.active = ContextVar("workbench_transaction", default=None)
        with closing(self.connect()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS modules (name TEXT PRIMARY KEY, records TEXT NOT NULL)"
            )
            db.executemany(
                "INSERT OR IGNORE INTO modules VALUES (?,?)",
                [
                    (name, json.dumps(rows, ensure_ascii=False))
                    for name, rows in SEED_ROWS.items()
                ],
            )

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    @contextmanager
    def edit(self, module):
        """单模块写事务，保留原接口；内部直接复用跨模块事务。"""
        with self.edit_many(module):
            yield

    @contextmanager
    def edit_many(self, *modules):
        """跨模块写事务：所有被改模块共享一次 BEGIN IMMEDIATE，提交前其他读取只能看到旧值。

        可重入：若调用栈已在事务中，内层只把新模块并入同一快照，由最外层统一提交，
        避免服务间互相调用时再开 SQLite 连接造成自锁。
        """
        active = self.active.get()
        if active is not None:
            db, snapshots = active
            added = []
            for name in dict.fromkeys(modules):
                if name not in snapshots:
                    snapshots[name] = self.read(db, name)
                    added.append(name)
            with nullcontext():
                yield
            return
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            snapshots = {name: self.read(db, name) for name in dict.fromkeys(modules)}
            token = self.active.set((db, snapshots))
            try:
                yield
                for name, records in snapshots.items():
                    db.execute(
                        "UPDATE modules SET records=? WHERE name=?",
                        (json.dumps(records, ensure_ascii=False), name),
                    )
            finally:
                self.active.reset(token)

    @staticmethod
    def read(db, module):
        row = db.execute(
            "SELECT records FROM modules WHERE name=?", (module,)
        ).fetchone()
        return json.loads(row[0]) if row else []

    def module_names(self):
        return sorted(SEED_ROWS)

    def rows(self, module):
        active = self.active.get()
        if active:
            db, snapshots = active
            if module in snapshots:
                return snapshots[module]
            return self.read(db, module)
        with closing(self.connect()) as db:
            return self.read(db, module)

    def find(self, module, entry_id):
        return next((row for row in self.rows(module) if row["id"] == entry_id), None)

    def reseed(self):
        """丢弃运行期改动并按 SEED_ROWS 重建；测试隔离与“通道进程重启后磁盘状态仍在”的核验都用它。"""
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM modules")
            db.executemany(
                "INSERT INTO modules VALUES (?,?)",
                [
                    (name, json.dumps(rows, ensure_ascii=False))
                    for name, rows in SEED_ROWS.items()
                ],
            )

    def overview(self):
        with closing(self.connect()) as db:
            modules = []
            for key, encoded in db.execute(
                "SELECT name, records FROM modules ORDER BY name"
            ):
                rows = json.loads(encoded)
                modules.append(
                    dict(
                        name=key,
                        created=len(rows),
                        pending=sum(bool(r.get("pending")) for r in rows),
                        abnormal=sum(bool(r.get("abnormal")) for r in rows),
                    )
                )
        cards = [{"label": "业务模块", "value": len(modules)}]
        for field, label in [
            ("created", "记录总数"),
            ("pending", "待处理"),
            ("abnormal", "异常量"),
        ]:
            cards.append({"label": label, "value": sum(row[field] for row in modules)})
        return {"cards": cards, "modules": modules}


store = Store()
