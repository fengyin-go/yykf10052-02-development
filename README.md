# 签名网关

接收签名请求并按证书类型分配签名通道，核验签名结果、记录操作审计和证书轮换。

界面使用 Vue 3 + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 证书管理 | `certificate` | 证书 | 证书编号、证书类型、颁发机构 |
| 签名通道 | `channel` | 通道 | 通道编号、通道类型、当前负载、最大并发、通道状态 |
| 签名请求 | `request` | 签名请求 | 请求编号、请求摘要、通道编号、请求时间 |
| 派单待办 | `dispatch` | 接单凭据 | 凭据编号、请求编号、通道编号、采纳状态 |
| 签名结果 | `result` | 签名结果 | 结果编号、签名值、签名时间 |
| 轮换策略 | `rotate` | 轮换 | 轮换编号、旧证书号、新证书号 |
| 审计记录 | `audit` | 审计 | 审计编号、操作时间、操作类型 |
| 证书吊销 | `revoke` | 吊销 | 吊销编号、证书编号、吊销原因 |
| 签名策略 | `policy` | 策略 | 策略名称、算法类型、密钥长度 |
| 频率限制 | `throttle` | 频率 | 限制编号、请求上限、时间窗口 |
| 时间戳服务 | `timestamp` | 时间戳 | 时间戳编号、签章时间、时间戳令牌 |
| 批量签名 | `batch_sign` | 批量签名 | 批次编号、待签数量、完成数量 |
| 证书链 | `chain` | 证书链 | 链编号、根证书号、中间证书 |
| 在线验证 | `ocsp` | 在线验证 | 验证编号、证书编号、验证时间 |
| 加密机状态 | `hsm` | 加密机 | 设备编号、运行状态、密钥槽数 |
| 密钥备份 | `backup` | 密钥备份 | 备份编号、备份日期、备份方式 |
| 租户隔离 | `tenant` | 租户 | 租户编号、租户名称、签章额度 |
| 异常告警 | `alert` | 告警 | 告警编号、告警类型、告警时间 |
| 批量签章 | `batch` | 批量签章 | 批次编号、任务数量、完成条数 |
| 链上存证 | `notarize` | 存证 | 存证编号、交易哈希、存证时间 |
| 额度管理 | `limit` | 额度 | 额度编号、日剩余量、月剩余量 |

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。

## 容量看板（派单）

值班员在「容量看板」（路由 `/capacity-board`，后端 `app/services/dispatch.py`）查看通道名额并派单。
示例数据中通道 Q1 并发上限为 2，初始仅 S1 持已采纳凭据在签，看板呈现 1 个真空位。

名额规则：

- 每个已发出且仍有效的接单凭据（待采纳/已采纳）最多占用一个通道名额；
- 待采纳凭据与已采纳凭据同样占位，因此同时提交的派单只能占用实际可用名额，满员即拒绝；
- 看板把每个名额区分为「已采纳名额」「待采纳名额（凭据已发未获采纳）」「真空位」；
- 签名完成结案或撤回凭据立即释放名额；已完成/已撤回的请求仍可查询但不再占位；
- 采纳是签名请求侧的独立动作，依据凭据编号核对后执行；采纳回包迟到或通道进程重启后
  持原凭据重试一律幂等，不会撤回已发资格，也不会让同一请求再占一个名额；
- 撤回只释放该凭据自身的名额。

专用接口（见 `app/routers/dispatch.py`）：

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/dispatch/board?channel=Q1` | 容量看板：名额账、名额明细、派单待办、已释放名额 |
| GET | `/api/dispatch/tickets/verify?channel=Q1&ticket=DISP-0002` | 持原凭据核对此前是否已获受理 |
| POST | `/api/dispatch/tickets/issue` | 按签名请求 id 派单，有真空位才签发凭据 |
| POST | `/api/dispatch/tickets/adopt` | 依据凭据独立采纳，迟到/重启重放幂等 |
| POST | `/api/dispatch/tickets/complete` | 签名完成结案并释放名额 |
| POST | `/api/dispatch/tickets/revoke` | 撤回凭据，仅释放自身名额 |

凭据与请求状态同步：待派单 → 办理中（待采纳/已采纳）→ 已完成；撤回进入已撤回。
跨模块写入通过 `store.edit_many(...)` 在单个 SQLite 事务内提交，事务可重入，
保证「发凭据 + 改请求状态 + 更新负载」要么全部生效要么全部回滚。
