# Novel2Film 技术架构 · v2.1.0

## Windows 桌面运行

`backend/windows_app.py` 在 PDF 子进程分流后检查 WebView2，按用户目录设置单实例互斥锁。桌面数据由 `app/windows_data.py` 初始化，先校验旧库并备份，再补建现有模型定义的表。媒体和成片沿用 SQLite 字节存储。日志仅记录运行状态、错误类型和代码位置。

`app/windows_server.py` 绑定 IPv4 回环地址和端口 0，保留同一个套接字交给 Uvicorn。服务线程与窗口在同一个进程，健康接口和数据库检查成功后才创建窗口。WebView2 使用实际端口的同源 API。窗口关闭后停止媒体子进程，等待服务退出并释放监听。桌面版优先从包内加载固定版本的 FFmpeg 及 ffprobe。

生产页面由 `app/desktop.py` 提供，覆盖 Windows 文件关联中的错误 MIME 映射。窗口检测 React 顶栏，启动超时显示排查提示。详见[构建与验证](WINDOWS_DESKTOP.md)。

## 本地请求路径

React 页面向 `/api/health`、`/api/projects` 和 `/api/novel` 发起同源请求。Vite 开发服务器（5173）与预览服务器（4173）均把 `/api` 转发到 `http://127.0.0.1:8000`。FastAPI 通过 SQLAlchemy 访问本机 SQLite。两个服务默认只监听回环地址。当前代理使前端无需额外的跨域配置。单独部署 dist 时需将 /api 转发至后端，并让 /projects/{id} 回退到 index.html，确保刷新详情链接有效。

前后端可以独立重启。相比先制作桌面安装包，这种方式便于分开验证浏览器、HTTP 和数据库。SQLite 随 Python 使用，适用于当前单机项目管理，无需独立的数据库服务。

## 代码职责

| 路径 | 当前职责 |
| --- | --- |
| frontend/src/App.tsx | 页面外壳、首页与详情的链接分派、版本号与原始响应入口 |
| frontend/src/Connection.tsx | 展示状态、手动重试、自动重查和清理计时器 |
| frontend/src/health.ts | 调用健康接口，核对服务名、响应状态与数据库字段 |
| frontend/src/pages/ | ProjectList 处理列表、筛选、排序和创建成功刷新，ProjectDetail 展示元数据并管理编辑、删除交互 |
| frontend/src/components/ | CreateProjectDialog 与 EditProjectDialog 处理输入、提交和错误；ConfirmDeleteDialog 负责删除确认；ProjectInfo 复用卡片、时间、请求状态 |
| frontend/src/api/projects.ts、types.ts、useResource.ts | 请求与响应检查、类型及长度约定、加载与取消、失败重试 |
| frontend/tests/projects_e2e.py | 真实浏览器、预览服务器与临时数据库的可选集成测试 |
| frontend/vite.config.ts | React、Tailwind、端口和代理配置 |
| backend/app/main.py | 创建应用、注册路由、管理 SQLite 引擎生命周期 |
| backend/app/api/health.py | 将数据库检查结果映射到 HTTP 状态和响应模型 |
| backend/app/schemas/health.py | 使用 Pydantic 定义健康检查响应 |
| backend/app/core/database.py | 解析路径、管理引擎和建表、读取 SQLite 结构版本 |
| backend/tests/test_health.py | 成功、异常和路径优先级的自动化测试 |

### 项目请求的处理顺序

1. `backend/app/api/projects.py` 通过依赖注入为请求分配 SQLAlchemy Session 和项目服务。`schemas/project.py` 用 Pydantic 校验创建、部分更新和响应，拒绝未声明的字段。
2. `services/projects.py` 负责创建时间、更新时间和项目不存在的处理。`repositories/projects.py` 通过 ORM 实现事务写入、更新、删除、排序和按主键查询。写入失败自动回滚。
3. `domain/project.py` 定义项目表、约束与 UTC 转换。`api/errors.py` 负责项目接口的统一错误结构。`backend/tests/test_projects.py` 验证正常、异常、回滚和持久化行为。
4. `pipeline` 执行阶段及校验，`providers` 适配模型。见[工作台技术说明](STUDIO.md)。项目详情页并列展示“小说原文”和“项目描述”，小说列表按项目 UUID 独立加载。

## 项目接口

| HTTP | 成功响应 | 约定 |
| --- | --- | --- |
| POST /api/projects | 201，单个项目 | JSON 仅接受 name 和可选的 description，提交完成才返回 |
| GET /api/projects | 200，项目数组 | 默认按更新时间、创建时间降序，最后用 UUID 升序打破并列。无项目时返回空数组 |
| GET /api/projects/{project_id} | 200，单个项目 | project_id 为 UUID，读取不会改变更新时间 |
| PATCH /api/projects/{project_id} | 200，更新后的项目 | 支持部分更新 name、description；至少提供一个字段。description 显式 null 表示清空；更新时间由服务端刷新 |
| DELETE /api/projects/{project_id} | 204，无响应体 | 删除项目和关联版本，前端须明确告知删除范围并确认 |

例如创建时提交以下 JSON。

```json
{"name":"雾港来信","description":"一封寄往旧码头的信。"}
```

单条成功响应的示例数据如下。实际 ID 和时间由后端生成。

```json
{
  "id": "777c8458-0201-4c4c-a53c-4aa3c339a62d",
  "name": "雾港来信",
  "description": "一封寄往旧码头的信。",
  "created_at": "2026-12-18T12:00:00Z",
  "updated_at": "2026-12-18T12:00:00Z"
}
```

项目接口错误统一为 `{"error":{"code":"PROJECT_NOT_FOUND","message":"项目不存在，请返回项目首页。"}}` 这样的结构。

| HTTP | code | 原因 |
| --- | --- | --- |
| 404 | PROJECT_NOT_FOUND | UUID 有效但无记录 |
| 422 | INVALID_PROJECT_ID | 路径中的 UUID 格式错误 |
| 422 | INVALID_PROJECT_NAME、INVALID_DESCRIPTION、INVALID_REQUEST | 名称、描述或请求结构不符合约定 |
| 503 | DATABASE_UNAVAILABLE | 建表、读取或提交失败，不回显 SQL、路径和请求数据 |

PATCH 与 DELETE 对有效但不存在的 UUID 均返回 404 `PROJECT_NOT_FOUND`；格式无效返回 422 `INVALID_PROJECT_ID`。版本 0.4.0 的删除操作会核对关联小说数量，规则见下文。

项目请求超时为 8 秒。读取失败可以重试。创建超时意味着保存结果未知，前端提示先核对列表，避免自动重放产生重复项目。

## GET /api/health

无需鉴权、请求体或查询参数。响应为 JSON，禁止缓存。三个必填字段均为字符串，取值组合如下。

| HTTP 状态 | service | status | database | 首页提示 |
| --- | --- | --- | --- | --- |
| 200 | novel2film | ok | ok | 后端已连接 |
| 503 | novel2film | error | unavailable | 数据库不可用 |

正常响应示例

```json
{"service":"novel2film","status":"ok","database":"ok"}
```

数据库异常示例

```json
{"service":"novel2film","status":"error","database":"unavailable"}
```

接口不返回文件路径、异常堆栈或配置内容。数据库检查读取 `PRAGMA schema_version`，可识别无法打开的文件和无效的 SQLite 文件。此检查无法保证后续写入一定成功，也不检查任何 AI 渠道。

页面首次加载时立即检测。每次请求最多等待 5 秒，结束 15 秒后自动重查。手动检测会取消上一轮的请求和定时器。网络故障或代理错误显示“无法连接后端”，超时显示“连接超时”，错误的响应结构显示“接口响应异常”。

## 数据位置与边界

环境变量 `NOVEL2FILM_DB_PATH` 优先于仓库根目录 `.env`，默认值为 `backend/novel2film.sqlite3`。相对路径基于 backend 目录，绝对路径按原值使用。启动时借助 SQLAlchemy 的 `create_all` 创建缺失的表，兼容 Task 001 的空数据库。启动时若数据库不可访问，健康接口仍可用，后续项目请求会重试建表。关闭后端会释放连接，文件保留。当前不执行旧表结构迁移。

### projects 表

| 列 | SQLite 存储 | 约束与处理 |
| --- | --- | --- |
| id | CHAR(32) | SQLAlchemy Uuid 主键，后端生成 UUID v4，API 使用带连字符的字符串 |
| name | VARCHAR(100) | 非空。去除首尾空白后 1–100 个字符，接口拒绝纯空白。允许多个同名版本 |
| description | TEXT | 可为 NULL。首尾去空白后最多 1000 个字符，空描述存为 NULL |
| created_at | DATETIME | 非空。创建时由服务端生成 |
| updated_at | DATETIME | 非空。初值等于创建时间，ORM 预留 onupdate |

SQLite 不保留时区。写入前规范为 UTC，读取时恢复 UTC 时区。Pydantic 通过带时区的 ISO 8601 字符串返回，浏览器再按本地时区展示。项目表只存元数据，小说来源、正文版本和版本说明分别存储。

## 小说来源和版本

`backend/app/domain/__init__.py` 在建表前加载全部 ORM 映射。旧库启动时只补建缺失表，未重建 projects 表。每条 SQLite 连接都启用 `PRAGMA foreign_keys=ON`。

| 模型 | 字段与存储 | 约束 |
| --- | --- | --- |
| NovelSource · novel_sources | id 和 project_id 为 UUID，title 为名称，source_type 为来源，created_at 和 updated_at 使用 UTC | id 为主键，project_id 指向 projects.id，按项目和更新时间建立复合索引。来源为 `paste` 或 `txt`，由对应的创建路径决定 |
| NovelVersion · novel_versions | id 和 novel_source_id 为 UUID，version_number 为正整数，content 为 TEXT，content_hash 为 64 位小写十六进制，character_count 为整数，created_at 使用 UTC，is_current 为布尔值 | id 为主键，novel_source_id 指向 novel_sources.id。来源和版本号联合唯一。仅对 is_current=1 的行建立来源唯一索引 |
| NovelRevision · novel_revisions | version_id 为 UUID，note 为 1–200 字符的说明，restored_from_number 为可空正整数 | version_id 同时是主键和指向 novel_versions.id 的级联外键。每版最多一行说明。恢复编号指同一小说的历史版号 |

- 一个项目可有多部同名或不同名小说，每个来源可有多个版本。来源类型 `source_type` 一直保留 `txt` 或 `paste`。版本来源 `origin` 在读取时推导，V1 为 `original`，有恢复编号的后续版本为 `restore`，其他后续版本为 `user_edit`。AI 产物不写入这些表。
- 服务端按收到的 Unicode 字符串直接计算码点数量和 UTF-8 字节的 SHA-256，不做排版、换行转换或 Unicode 规范化。哈希用于内容核对，正文以明文存储。SQLite 约束检查长度、非空和哈希格式。
- `api/session.py` 提供请求级 Session。`schemas/novel.py` 拒绝客户端指定版本号、哈希、项目归属等额外字段。`services/novels.py` 生成时间和内容信息。`repositories/novels.py` 把触碰项目更新时间、创建来源、插入 V1 放进一个事务。失败全量回滚。
- 唯一索引保证至多一个当前版本。应用的创建和追加事务保证成功后恰有一个。所有追加操作要求预期版本 UUID，只有当前版本匹配才能切换当前标志和追加新行。冲突或失败不会丢失旧版本。数据库触发器禁止在原行改写正文、哈希、归属、编号和时间。另有触发器禁止改写版本说明及恢复编号。

### 接口与项目隔离

四个原文接口、两个 TXT 接口、五个版本接口和四个章节接口都要求独立请求头 `X-Project-ID: <当前项目 UUID>`，响应使用 `Cache-Control: no-store`。前端从已加载的项目详情传入 ID。集合接口比对路径和请求头，单部查询在同一条 SQL 中匹配项目、小说和当前版本。只改 URL 或追加查询参数均不能跨项目读写。系统面向单个本机用户，能自行构造请求的客户端可以选择其他项目，不应将项目头用作多用户身份凭据。

| 方法与路径 | 成功 | 说明 |
| --- | --- | --- |
| POST /api/projects/{project_id}/novel | 201 | JSON 接收 title、content 和可省略的 source_type（paste），返回新来源摘要 |
| GET /api/projects/{project_id}/novel | 200 | 摘要数组，按更新时间倒序和 ID 升序排列。无记录返回空数组。SQL 不选取正文 |
| GET /api/novel/{novel_id} | 200 | 摘要加当前版本的 content 和 content_hash |
| GET /api/novel/{novel_id}/content | 200 | JSON 含 id、project_id、version_id、current_version、origin、character_count、content、content_hash |

摘要包含 id、project_id、title、source_type、created_at、updated_at、version_id、current_version、character_count 和 origin。错误沿用 `error.code` 和 `error.message`。404 表示项目或当前项目内的小说不存在，422 表示请求头、UUID、标题、正文、来源或请求结构错误，503 表示数据库错误。错误不会回显原文和数据库参数。

`frontend/src/api/http.ts` 管理请求、超时和错误，`api/novels.ts` 校验响应和项目归属。`NovelLibrary` 展示列表，`NovelDialogs` 负责粘贴保存和公共弹窗，`NovelReader` 负责阅读、编辑及恢复确认。文本通过 React 文本节点显示，保留空白。

### 版本接口

前缀为 `/api/novel/{novel_id}/versions`。路径和请求体中的版本 ID 都是 UUID。`api/versions.py` 只负责路由与依赖注入，调用 `NovelService`。`schemas/versions.py` 声明输入输出，写请求禁止多余字段。

| 方法 | 前缀之后的路径 | 请求和响应 |
| --- | --- | --- |
| GET | 无 | 200，按版号降序返回摘要数组，SQL 不取正文 |
| POST | 无 | JSON 必填 `expected_version_id`、`content`，可选 `note`。201 返回新增后的小说详情，含正文和哈希 |
| GET | `/{version_id}` | 200，返回单版摘要及 `content` |
| GET | `/compare?from_id={uuid}&to_id={uuid}` | 200，返回项目、小说、起点和终点 ID，以及 `blocks`、`coarse`。静态路径优先于动态版本路径 |
| POST | `/{version_id}/restore` | 请求体仅含 `expected_version_id`，路径指定要复制的历史版本。201 返回追加后的小说详情 |

摘要包含 `project_id`、`novel_id`、`version_id`、`version_number`、`is_current`、`created_at`、`character_count`、`content_hash`、`source_type`、`origin`、`note` 和 `restored_from_number`。说明去除首尾空白后限 1–200 个字符，不允许控制字符。省略或传 null 使用“用户编辑”。恢复时由服务端生成“恢复自 Vn”。正文与 V1 复用同一校验和计数规则。

- **事务**。`NovelRepository` 在同一事务内用项目、小说、当前标志和 `expected_version_id` 条件更新旧版的 `is_current`，通过 SQLite `RETURNING` 取得原编号。没有匹配行时拒绝追加。按原编号加一写入新正文及说明，更新小说和项目的 UTC 时间，在提交前读取本次写入的详情。任一步失败都会回滚，不会留下空档或双当前版本。
- **恢复**。从服务端按项目、小说和版本联合查询历史正文，重新计算字符数及 SHA-256。`valid_restore` 触发器校验被引用的编号更早、属于同一小说且正文相同。历史版本不接收更新或单独删除请求。恢复不更改原文件。
- **错误**。使用统一 `error.code` 和 `error.message`。404 `NOVEL_NOT_FOUND` 表示项目范围内找不到该小说或目标版本。409 `VERSION_CONFLICT` 表示提交依据已过期、与当前版本不符或试图恢复当前版。422 拒绝非法编号、空白正文、无效说明和伪造字段。503 表示数据库不可用。正文和 SQL 不写入错误响应。
- **浏览器**。`api/versions.ts` 校验归属、顺序和响应身份。`VersionHistory` 切换版本时按需取全文。编辑器在内存维护草稿，对每次输入保留未变前后缀中的 CR、CRLF 和 LF。浏览器对新输入的换行使用 LF。若删除文字会让独立 CR 与 LF 相邻，则把前者扩展为 CRLF，防止两处换行合并。提交失败保留草稿，超时或冲突请先核对历史。
- **旧库升级**。停服后备份数据库与同名日志文件，在新目录的副本上启动。`create_all` 仅新增缺少的 `novel_revisions` 和相关对象，旧表不变，不回填旧数据。通过左连接读取元数据，未带说明的 V1 按导入来源提供默认说明，旧版内部追加的 V2 及以上视为用户编辑。核对旧稿后再继续使用。出现异常时保留副本，使用原程序和原备份回退。不要用旧版客户端写入升级后的库。

### 只读对比

`services/version_diff.py` 使用标准库 `difflib.SequenceMatcher` 比较保留行尾的文本。先提取相同的整行前后缀，再按顺序返回 `equal`、`insert`、`delete`、`replace` 块，每块含 `before` 和 `after`。分别拼接两列可逐字符重建两个版本。相同正文返回一个相同块。

为限制重复行匹配和渲染成本，行分隔字符超过 20,000、去除相同前后缀后的行数乘积超过 2,000,000、待比较单行超过 8,192 字符或差异块过多时，转为线性扫描公共字符前后缀。`coarse=true` 表示中间差异已合并，可能包含未变文字。不会截断正文。`VersionDiff` 按方向标明新增、删除、改前和改后，折叠较长的相同段落，换行符标记仅影响显示。读取、对比与取消均不更改数据库。

### TXT 预览和确认

新增两个 POST。客户端上传原始字节，`Content-Type` 固定为 `application/octet-stream`，两次均要求 `X-Project-ID` 与路径 UUID 匹配。`X-File-Name` 是文件基名，用 UTF-8 百分号编码，前端使用 `encodeURIComponent`。文件名、标题和正文均不放入 URL。所有响应禁用缓存。

| 请求 | 请求头补充 | 成功结果 |
| --- | --- | --- |
| `/api/projects/{project_id}/novel/txt/preview` | `X-Text-Encoding` 可省略，默认为 `auto` | 200，返回 `project_id`、`filename`、`size_bytes`、`encoding`、`has_bom`、`character_count`、`content`、`preview_token` |
| `/api/projects/{project_id}/novel/txt/confirm` | `X-Text-Encoding` 填预览返回的编码，`X-Preview-Token` 填预览凭据，`X-Novel-Title` 为 UTF-8 百分号编码的小说名称 | 201，返回标准摘要，`source_type=txt`、`current_version=1`、`origin=original` |

编码枚举为 `utf-8`、`gbk`、`gb18030`、`utf-16-le`、`utf-16-be`。UTF-8 BOM 由 `utf-8` 和 `has_bom=true` 表示。预览后若换编码或更换文件，应重新预览并使用新的结果。标题可以独立修改。

1. `api/txt.py` 校验媒体类型、文件基名、声明长度，按块累计实际字节数，超过 4 MiB 即拒绝。读取中断返回错误。仅在内存处理字节，文件名不参与路径操作，不接收服务器本地路径。同步路由在工作线程内完成解码和数据库访问。
2. `services/txt.py` 独立处理文件名、常见二进制标记、严格解码、空白与控制字符检查。有 BOM 时仅去掉首个标记，禁止冲突或损坏后回退。无 BOM 有零字节时按对齐和换行特征推测 UTF-16 字节序。无零字节时依次尝试 UTF-8、GBK、GB18030。不同编码可能映射相同字节，尤其 GBK 与 GB18030 存在共同子集。没有通用方法保证识别所有短句或检测所有伪装文件。可显式指定编码并核对全文，禁止用丢弃或替换错误的方式解码。
3. `services/txt_import.py` 使用标准库 HMAC-SHA256 将当前项目 UUID、文件名、确定的编码和文件字节摘要绑定到预览凭据。密钥由进程随机生成并只留在内存中。无需在数据库或磁盘暂存文件。确认时客户端再次发送同一文件，服务端核对凭据并重新严格解码。预览凭据只用于一致性校验，允许重复确认，每次成功都会新建来源。应用按本机单进程设计，进程重启后旧凭据失效。
4. `schemas/txt.py` 定义预览响应。`schemas/novel.py` 分开约束粘贴与内部 TXT 输入，共用原有标题和正文校验。`NovelService.create` 与 `NovelRepository.add_first` 在一次事务中更新项目时间、插入来源和首版。持久化的 `content_hash` 是正文 UTF-8 的 SHA-256，与预览的原始字节摘要分开。数据库不新增表、列或迁移，不保存预览凭据、原始文件或编码信息。
5. `TxtImportDialog.tsx` 通过 `api/novels.ts` 发起请求，切换文件或编码时取消旧请求。读取期间不可确认，提交时禁用重复操作。失败后保留预览，成功后刷新项目和小说列表。预览和阅读使用 React 文本节点，不执行文中的 HTML。调用方不得将正文、凭据或请求体写入日志。

| HTTP | 常见原因 |
| --- | --- |
| 400 | 读取中断、长度声明错误或与实际不符 |
| 404 | 项目不存在或路径与当前项目不匹配 |
| 409 | `TXT_PREVIEW_CHANGED`，文件、项目、编码不一致或服务进程已重启 |
| 413、415 | 文件超过 4 MiB 或媒体类型错误 |
| 422 | 缺少请求头、无效文件名、空文件、非文本、编码冲突、无效编码或标题 |
| 503 | 数据库不可用或事务失败，事务回滚 |

### 删除保护

`ConfirmDeleteDialog` 在打开时重新读取小说列表，核对失败时不允许确认。删除请求传入 `X-Project-ID` 和 `X-Confirm-Novel-Count`。兼容旧客户端，缺省数量视为 0，仅能删除空项目。数量为正时必须同时匹配项目 ID。后端以单条带计数条件的 DELETE 执行删除，数量变化返回 409 `PROJECT_CONTENTS_CHANGED`。外键按项目、来源、版本、版本说明逐级级联，失败回滚。确认后无法从应用恢复，请提前备份。

## 章节与原文版本

目录属于一份不可变的 `NovelVersion`。原稿版本号由编辑和恢复推进，目录修订号 `revision` 只反映该稿的结构调整。初次保存粘贴、确认 TXT、编辑和恢复时，`NovelService` 为新稿生成初始目录。正文、版本说明、当前版本标记、时间戳及目录共用一次写事务。任一环节失败，应用整体回滚。手动调整目录只更新结构及其 UTC 更新时间。

| 表 | 数据与约束 |
| --- | --- |
| `novel_outlines` | `version_id` 同时是主键和版本外键，保存修订号、每段上限、识别超限标记和更新时间 |
| `novel_chapters` | UUID 主键、版本外键、显示标题、起止偏移和启用状态。标题限 1–120 个字符 |
| `text_segments` | UUID 主键、偏移和启用状态。复合外键 `(version_id, chapter_id)` 保证片段属于同版本的章节 |

两种区间各自按版本、起点、终点唯一。部分唯一索引禁止同版本中两条启用的同类记录起点重合。SQLite 触发器禁止改写已有 ID、版本及范围，限制新增章节不得超出原稿，并检查新增或移动的段落是否落在所属章节内。项目删除时外键逐级级联。升级 0.6.0 时通过 SQLAlchemy 补建三张表，不在启动时批量扫描或改写旧稿。操作前停服并备份数据库及同名辅助文件，具体步骤见 [README](../README.md)。

### 识别、坐标和引用

- `services/segmentation.py` 逐行匹配中文章回、序章等特殊标题、英文编号以及数字标题。仅清理显示用的章名。保留标题行、前后空白与原换行。无标题时使用“全文”，第一行标题前有正文时保留“卷首”。自动识别超出 5,000 章时回退为“全文”并返回 `limited=true`。编号列表与非标准标题需要人工核查。
- 章节和段落共用原文绝对坐标 `[start, end)`，从 0 起按 Unicode 码点计数。默认每段至多 2,000 字符。先在窗口后半段寻找换行，再试句尾与空白，最后按上限截断。CRLF 占两个码点，切分时保持为一组。该上限不代表模型 token 数，也不保证组合字符不被拆开。服务校验全部范围有序、连续、无重叠，正好覆盖全文。
- `services/chapters.py` 用版本 UUID 作命名空间，分别用 `chapter:start:end` 和 `segment:start:end` 派生 UUIDv5。章名、章序和父章不参与计算。相同版本的相同区间保留原 ID，边界变化则停用旧区间，旧 ID 仍可读取原文。区间重新出现时复用原 ID。不同版本独立编号。引用表仅保存位置，通过 SQLite `substr(content, start + 1, end - start)` 读取内容。
- `repositories/chapters.py` 在同一读取事务中加载版本和目录。修改时先执行 `BEGIN IMMEDIATE`，取得写锁后再检查当前版本与目录修订号。先停用被替代的范围，再写入新增或变动的行。频繁拆分与重新分段会增加保留的区间记录。系统保留文字引用，不保存每次改名的操作历史。

### 章节与分段接口

四个接口共用前缀 `/api/novel/{novel_id}/versions/{version_id}`，均要求 `X-Project-ID`。服务联合校验项目、小说、版本及目标引用。成功时返回 200 和 `Cache-Control: no-store`。

| 方法和相对路径 | 用途 |
| --- | --- |
| `GET /chapters` | 获取版本信息、修订号、上限、超限标记、章名及嵌套段落的 ID 和偏移，不含正文。旧稿若尚无目录则返回 `revision=0` 和空列表 |
| `POST /chapters` | 无需请求体。为缺目录的当前或历史原稿补建一次，重复调用返回已有目录 |
| `PATCH /chapters` | 仅当前稿可修改。必须带上读取时的 `expected_revision`。返回修订号递增后的目录 |
| `GET /references/{ref_id}` | 返回项目、小说及版本 ID、区间 ID、`kind`（`chapter` 或 `segment`）、偏移、`content` 和 `active`。停用范围返回 `active=false` |

例如，读取到修订号 3 后，若所选章从偏移 100 开始，保留前 300 个字符时，拆分请求中的绝对偏移为 400。示例中的 UUID 应替换为实际章 ID。

```json
{
  "action": "split",
  "expected_revision": 3,
  "chapter_id": "1086870d-16d8-41fd-9647-d1f13299f2e5",
  "offset": 400,
  "title": "渡口"
}
```

| action | 除修订号外的参数与行为 |
| --- | --- |
| `split` | `chapter_id`、`offset`、`title`。两侧均需有有效文字，不能切开 CRLF |
| `rename` | `chapter_id`、`title`。只更新显示名称 |
| `merge` | `chapter_id`。合并下一章并保留前章名称，最后一章不能向后合并 |
| `resegment` | `segment_size` 为 200–8,000 的整数，保留现有章名及章界 |
| `detect` | 按版本正文重新识别，保留分段上限，替换手动调整的目录 |

找不到对应记录或范围不匹配返回 404 `REFERENCE_NOT_FOUND`。历史稿写入或修订冲突返回 409 `HISTORICAL_VERSION` 或 `OUTLINE_CONFLICT`。非法参数和无效拆分返回 422。数据库异常或检测到范围不完整返回 503。项目头用于本机数据隔离，不提供多用户鉴权。

`ChapterPanel` 在当前及历史阅读页共用。`ChapterPanel` 中的 `SplitText` 把浏览器光标的 UTF-16 索引与换行规范化结果换算为原文码点偏移。界面确认后才提交合并和重新识别。写入失败保留拆分输入，冲突时提示重新读取。前端经 `src/api/chapters.ts` 请求目录与选中范围。

## Task 011 · 表单编辑与制作导出

延用原有 `studio_runs` 及不可变原文版本，数据库无新表、列或迁移。表单组件只修改阶段已有字段，使用原有 POST studio 的 edit 校验，提交锁定开始编辑时的 expected、revision。冲突或写入失败保留窗口内草稿，不自动覆盖最新结果。服务端仍为最终校验方。阶段快照继续独立保存，旧结果不可当作有效下游输入。

`GET /api/novel/{novel}/versions/{version}/studio/export/{kind}` 共用工作台的项目头。详见 [工作台技术说明](STUDIO.md)。Repository 按项目、小说和版本联合查询，Service 在一个 SQLite 读事务内读取权威阶段状态及元数据，核对当前原稿、最后运行号、目录修订号和阶段状态后生成下载文件。不调用模型，不写数据库。CSV 使用标准库 csv，UTF-8 BOM，公式前缀防护。Markdown 将用户和模型内容按纯文本转义。视频提示词为纯文本，不含特定供应商 API 参数。原文片段由显式查询参数控制。

## Task 012 · 媒体存储
新增 media_assets，关联 project 外键级联，数据 BLOB 延迟读取；列表只返回元数据。SHA-256 按原文件字节计算。每项目 200 项 / 512 MiB，每图片 8 MiB、视频 64 MiB。格式签名检测，固定解复用器、受限协议、资源及超时限制下调用本机 FFmpeg/ffprobe，非完整恶意文件沙箱；只导入可信文件。GET/POST /api/projects/{project_id}/media、GET /.../media/{asset_id}/content、DELETE /.../media/{asset_id} 联合验证 X-Project-ID。删除项目核对 X-Confirm-Media-Count。旧库无需改写，启动新增表。

## Task 013 · 视频任务
新增 video_tasks，关联项目、原文版本、分镜 Run、ref、修订及原始分镜快照。POST /api/novel/{novel_id}/versions/{version_id}/video-tasks 创建 draft，GET 列表；POST /{task_id}/run、/attach、/abandon 控制任务。当前分镜与创建时运行及修订需匹配。启动先提交 running，释放数据库锁再运行 FFmpeg；完成后原子写入媒体与任务关联。故障记录保留，停止本地跟踪不取消任何外部任务。手工任务只能关联同项目 manual 视频。项目有处理中或外部状态未知的任务时禁止删除。

## Task 014 · 云端视频适配
`providers/video.py` 封装固定平台 HTTPS 地址、Bearer 凭证、禁重定向和有界响应。视频任务原表已预留远端状态、模型和任务号；先提交 running，再进行一次网络调用并保存状态。歧义保存 unknown，禁止重复提交。查询时核对任务号与状态更新时间，避免并发覆盖。响应链接仅限允许的供应商/CDN 域，瞬态返回，不服务端抓取。配置、限制与联调说明见 [VIDEO.md](VIDEO.md)。

## Task 015 · 本地合成
POST /api/novel/{novel_id}/versions/{version_id}/video-tasks/assemble 传 run_id、revision、title、按顺序 task_ids（1–20，不重复）。首次事务验证每个任务和素材，复制 BLOB 到短期临时目录；释放锁后固定 FFmpeg 参数统一帧率、画幅和 PCM 声音，最后拼接为 H.264/AAC。输出全量解码校验、时长核验、64 MiB 限制。写入前在新事务再次检查当前分镜、任务和完整来源快照；异常不创建成片。复用 media_assets，kind=film, origin=assembly，details 内含有序任务、引用、素材哈希、Mock 标记。成片不会反写原文或分镜。


## Task 016 · 单端口运行与历史任务
`app.desktop.create_desktop` 复用完整 FastAPI 应用，仅显式首页、项目页、logo 和 /assets 静态资源，不兜底吞掉未知 API 404；TrustedHost 限制本机主机头，同源写入检查，127.0.0.1 单端口，不是多用户认证。launcher.py 检查构建、端口参数和可选 DB 路径，由 Uvicorn 绑定端口，等待健康后打开浏览器（可禁用）。setup.cmd/start.cmd 为 Windows 源码启动脚本。开发仍可使用 Vite。GET /api/projects/{project_id}/video-tasks 按 100 条分页，联合项目与小说外键，返回历史版本任务概览；停止跟踪仍用原项目、小说、版本、任务联合验证。
