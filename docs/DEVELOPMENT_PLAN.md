# 开发与验收记录

## Task 017 · v2.1.0 · 2026-12-22

修复 Windows 模块响应类型，完成桌面窗口、本机服务生命周期、SQLite 备份迁移、FFmpeg 随包自检、PyInstaller 目录构建与 ZIP 校验。已在 Windows 11 上用临时库回归，结果见[验收报告](Windows验收报告.md)。待补充无开发工具的独立 Windows 环境及操作系统重启验收。

## Task 012–016 · v2.0.0 · 2026-12-20

基线为完整 v1.1.0（Task 011），持续保留 Git 分支 main、原 HEAD 和未提交变更；本轮不提交推送。

| 任务 | 实际功能 | 实际测试 |
| --- | --- | --- |
| 012 · v1.2.0 | 素材库、原字节、元数据、项目隔离与删除确认 | 全量 288 pytest；TypeScript/Vite；素材浏览器流程 |
| 013 · v1.3.0 | 分镜绑定视频任务、真实本地 Mock MP4、手工渠道、失败与停止跟踪 | 全量 292 pytest；TypeScript/Vite；浏览器生成、手工关联、刷新 |
| 014 · v1.4.0 | 两种官方文生视频适配，云端默认关闭、逐任务授权、禁止自动重试 | 9 项新增模拟传输测试；前端构建；真实平台未调用 |
| 015 · v1.5.0 | 顺序合成、H.264/AAC、来源清单、成片预览下载 | 4 项新增真实 FFmpeg 测试；构建；最终浏览器验证 |
| 016 · v2.0.0 | 单端口启动、Windows 脚本、全项目历史任务、样例与文档 | 308 项全量 pytest，TS/Vite 构建，六套浏览器测试，旧库升级校验 |

实际环境 Linux、Python 3.12.16、Node 24.24.0、npm 11.21.3、FFmpeg 7.1.6、Playwright 1.62.0。为恢复不可用的浏览器环境，在工程外单独取得 npm 的 Chromium 158.0.8127.0（未增加项目依赖）。五套双端口真实浏览器回归及单端口启动重启浏览器测试均通过；未进行 Windows 原生测试。已发现并修复音频拼接时间戳冲突和启动器即时重启端口误判。用真实 v1.1.0 代码建立独立测试库，v2.0.0 启动后核对原八张表逐行完全一致、新建两表、外键检查无错误。未调用收费 API，云端用模拟传输，实际付费平台及原生 Windows 仍待验收。没有原生 EXE、OCR、长篇分批生成或多轨剪辑。

## Task 011 · v1.1.0 · 2026-12-20

基于原始 Novel2Film-v1.0.0.zip 工作区和历史继续开发。新增三阶段结构化表单编辑、原文只读核对、原有 JSON 模式、分镜总时长及四类制作成果下载。Markdown、CSV、TXT 下载使用可核验的数据库快照，只允许当前有效阶段导出，附带来源及引用。视频提示词仅供手工复制，未接入可灵或 Seedance。无新增依赖与数据库迁移。

实测环境：Linux、Python 3.12.16、Node.js 24.24.0、npm 11.21.3、Playwright 1.62.0、Chromium。测试均用临时 SQLite 与 Mock 或模拟传输。

- v1.0.0 基线 259 项 pytest，通过 TypeScript、Vite 和原有工作台浏览器回归。
- 1.1.0 新增 22 项后端用例，全量 281 项通过。覆盖制作下载、来源范围、中文 CSV/转义、公式安全、哈希保护由原有测试覆盖、作用域、当前版本、运行冲突、目录变更和重启。
- 原项目浏览器回归（项目、TXT、正文版本、章节、刷新和重启）及旧工作台回归（DOCX/PDF、Mock、JSON 编辑、PNG、WebM）通过。新增 production_e2e.py 验证表单、两段数据切换、非法 JSON、数据库失败与重试、草稿冲突、过期下载拒绝、四种导出、原文完整、刷新、390px 窄屏和无页面 JS 异常。
- 真实 v1.0.0 程序创建临时库并运行三阶段，v1.1.0 读取旧库并导出四种文件，八张表结构和逐行内容保持不变。
- 首轮新增测试发现 Markdown 中 UUID 被过度转义，改为代码格式；首次浏览器用例发现嵌套标签名称不稳定，给表单控件补充显式可访问名称。未降低断言标准。
- 示例目录 examples/production 为《潮汐电台》十段本地 Mock 真实生成的 Markdown、CSV、TXT 文件。不含真实模型结果。

复测：在原有安装环境和前端构建完成后，启动三套浏览器测试 `backend/.venv/bin/python frontend/tests/projects_e2e.py`、`studio_e2e.py`、`production_e2e.py`（后三个路径以 frontend/tests 为准）。Windows 使用对应虚拟环境的 python.exe 及 npm.cmd。无原生 Windows 环境，未执行 Windows 命令。真实模型、媒体 API、外部服务参数兼容、用户凭据、长篇生成与 Windows 安装包仍未验收。


## Task 002-07 至 010 · 2026-12-19

从 0.7.0 完整工作区继续。保留各阶段独立快照，在 Task 010 升级应用版本号。完整流程见[使用手册](USER_GUIDE.md)和[技术说明](STUDIO.md)。

| 阶段 | 实现和验证 |
| --- | --- |
| 002-07 | DOCX 标题、表格和预览。首次测试发现预查项目提前开启事务，确认改由原保存事务核对项目 |
| 002-08 | PDF 限时提取，拒绝空白和损坏文件 |
| 002-09 | 预览令牌、超限和项目归属。244 项基线加 3 项文档用例通过 |
| 003 | 文本适配器、云端授权和模拟传输 |
| 004–006 | 各阶段分开运行测试。验证人物地点、对白、分镜风格、无效引用和时长 |
| 007 | SQLite 运行记录及工作台。修正未结束记录的空时间写入异常，测试上游失效、故障和重启重试 |
| 008 | 原文对照、JSON 导出和十段原稿重组。修复快照中文路径转义 |
| 009 | Chromium 下载 PNG 和 WebM，FFmpeg 解码成功 |
| 010 | 分阶段路由、原文字数限制、失败提示、删除级联、手册和示例。259 项后端测试和两套浏览器回归通过 |

在 Linux 下按下文复测命令执行，另运行 `backend/.venv/bin/python frontend/tests/studio_e2e.py`。真实 0.7.0 程序写入临时库，升级后七张旧表记录不变。未在原生 Windows 上执行，未真实调用文本或媒体模型。后续需联调真实模型，核查成本和输出质量。

## Task 002-06 · 2026-12-19

v0.7.0 以 `Novel2Film-Task002-05.zip` 中的完整 0.6.0 工作区为基础。保留原有 Git 历史和未提交内容。应用没有增加运行依赖。

### 交付范围

- 保存原文版本时自动识别常见章节标题，按自然边界分段。支持按章、按段阅读和复制引用。章名、拆分、合并、重新识别和分段上限可在当前版本的“章节目录”中调整。
- 在 SQLite 增加 `novel_outlines`、`novel_chapters`、`text_segments`。正文继续保存在版本表。相同版本、类型及区间的引用保持稳定，已移出目录的范围依旧能定位到原文。历史目录只读，旧稿可补建缺失的目录。
- 新增[四个接口](ARCHITECTURE.md#章节与分段接口)。章节修订冲突返回 409，原文版本与目录修订分开管理。使用及备份步骤见 [README](../README.md)。

### 已执行验收

在 Linux x86_64 使用 Python 3.12.16、SQLite 3.55.0、Node.js 24.24.0、npm 11.21.3、Vite 8.4.4、Playwright 1.62.0 和 Chromium 158。测试均用合成小说与独立临时 SQLite。真实服务通过临时回环端口连接。

| 项目 | 实测结果 |
| --- | --- |
| 原包基线 | 后端原有 174 项通过。依赖检查、TypeScript、前端生产构建、原有浏览器流程通过 |
| 后端及 API | 244 项 pytest 通过，新增 70 项。覆盖识别、连续区间、Unicode、CRLF、旧引用、版本、项目及小说隔离、非法参数、写入冲突和级联删除 |
| 数据完整性 | 写入章节或分段途中注入失败，核对回滚。创建、导入、编辑、恢复的目录写入失败由外层事务回滚。数据库约束和触发器拒绝错误范围 |
| 旧库升级 | 0.6.0 实际程序在临时库导入 TXT 并编辑为 V2。0.7.0 启动后原四张表的结构及数据保持不变。为两版补建目录，恢复 V1 得到 V3，重启后 V1 的目录与引用可读 |
| 长文 | 另测 4 MiB 的 ASCII TXT，预览、确认后分别设 200 和 8,000 的上限。按区间重组、头中尾引用抽查、SHA-256 均通过。开发服务器中实际打开含 35 万汉字的长章并切换到第 100 段 |
| 前端与浏览器 | 类型检查、Vite 生产构建通过。真实 Uvicorn、Vite 预览与 Chromium 完成项目、粘贴、TXT、编辑、对比、恢复及章节回归。检查拆分、合并、改名、重分段、重新识别、加载旧稿、双标签冲突、写入失败后保留输入并重试、刷新、重启和历史引用 |
| Git | main 仍指向 0ea2342。累计 16 个已跟踪文件修改、60 个未跟踪文件。无暂存、提交或推送。完整性与差异空白检查通过 |

### 复现与解压验证

交付包带 Git 历史，不带环境、数据库或构建产物。将其解压到独立目录，核对归档 CRC、源码与 Git 文件，再从解压的 `novel2film` 目录创建新环境并执行下列命令。浏览器测试使用已安装的 Playwright Chromium，或用环境变量 `CHROMIUM_EXECUTABLE` 指向本机 Chromium。脚本自行启动和关闭前后端。

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[test]" playwright==1.62.0
.venv/bin/python -m pip check
.venv/bin/python -m pytest -q
cd ../frontend
npm ci --no-fund --no-audit
./node_modules/.bin/tsc --noEmit
npm run build
cd ..
backend/.venv/bin/python frontend/tests/projects_e2e.py
git fsck --full
git diff --check
git diff --cached --check
git status --short --branch -uall
```

### 修正和剩余限制

- 首次解压复测暴露旧浏览器用例的选择器歧义。“小说原文”会同时命中栏标题和“还没有小说原文”。现在分别验证二级标题的准确名称及数量 0、三级空状态标题，保留浏览器严格匹配。
- 部分浏览器按方向键会在只读正文中滚动。拆分时可改用数字输入，并根据“新章开头”核对位置。升级版本号时发现锁文件中依赖的 Node 版本范围被误改，已还原并核对依赖未变。
- 识别依赖标题行规则，编号清单可能被误判，超出 5,000 章会提示并回退为全文。分段按 Unicode 码点计数。编辑或恢复生成的新稿不自动迁移手动目录，也不自动做跨版本文字对齐。数据库仍为本机明文。
- 本次没有 Windows 命令解释器，未执行 Windows PowerShell、`npm.cmd run build` 或 `verify.cmd`。Linux 的 npm 报告环境 http-proxy 配置警告，构建退出码为 0。未接入 AI 或增加其他文件格式。

### 本轮文件清单

按 0.6.0 工程包逐文件比较，新增 13 个、修改 18 个，无删除。以下数字和 Git 相对于最初提交的累计状态使用不同基准。

**新增**

- `backend/app/api/chapters.py`
- `backend/app/domain/chapters.py`
- `backend/app/repositories/chapters.py`
- `backend/app/schemas/chapters.py`
- `backend/app/services/chapters.py`
- `backend/app/services/segmentation.py`
- `backend/tests/test_chapters.py`
- `backend/tests/test_segmentation.py`
- `frontend/src/api/chapters.ts`
- `frontend/src/components/ChapterForm.tsx`
- `frontend/src/components/ChapterPanel.tsx`
- `frontend/src/components/chapters.css`
- `frontend/tests/chapters_e2e.py`

**修改**

- `AGENTS.md`
- `README.md`
- `backend/app/api/errors.py`
- `backend/app/domain/__init__.py`
- `backend/app/main.py`
- `backend/app/repositories/novels.py`
- `backend/app/services/novels.py`
- `backend/pyproject.toml`
- `docs/ARCHITECTURE.md`
- `docs/DEVELOPMENT_PLAN.md`
- `docs/PRD.md`
- `frontend/package-lock.json`
- `frontend/package.json`
- `frontend/src/App.tsx`
- `frontend/src/components/NovelReader.tsx`
- `frontend/src/components/VersionHistory.tsx`
- `frontend/src/types.ts`
- `frontend/tests/projects_e2e.py`

## Task 002-05 · 2026-12-19

v0.6.0 从 Task 002-04 的完整工作区继续。用户在小说详情中修改原文、填写可选说明、查看各版正文、切换对比方向或确认恢复。应用运行依赖没有增加。每份修订保存完整快照，磁盘用量随各稿正文总量增长。

### 版本与接口

- 保留 `NovelSource` 和 `NovelVersion`。新增可选的一对一 `NovelRevision` 表记录说明与恢复来源，旧版原稿无需改动。写入用同一事务切换当前版本、追加正文、写说明、更新小说和项目时间。禁止直接改写历史正文。
- 增加五个[版本接口](ARCHITECTURE.md#版本接口)，支持历史列表、版本详情、编辑、只读对比、恢复。所有请求按项目和小说限定范围。编辑和恢复都要求核对原先打开的版本 UUID。
- 采用 Python 标准库逐行对比，过长或重复行过多时合并展示中间差异。对比结果保留完整的改前、改后文本。升级、冲突处理和 Windows 操作见 [README](../README.md)。

### 已执行验收

Linux x86_64，Python 3.12.16，SQLite 3.55.0，Node.js 24.24.0，npm 11.21.3，Playwright 1.62.0，Chromium 158。使用合成稿件、独立临时数据库和临时本机端口。

| 项目 | 实测结果 |
| --- | --- |
| 旧版基线 | 0.5.0 的 132 项后端测试、TypeScript、Vite 构建、原浏览器流程全部通过 |
| 后端 | `pip check` 正常。174 项 pytest 通过，较基线新增 42 项。覆盖 TXT 和粘贴、UTC、字符数、SHA-256、只读操作、版本归属、无效参数、完整性约束和持久化 |
| 并发与回滚 | 编辑与恢复争用同一版本时一方 201、一方 409，额外复测 3 次通过。分别在写入正文、版本说明、更新时间时注入失败，回滚后四张表数据不变 |
| 旧库兼容 | 使用 0.5.0 程序在临时库中导入 TXT，用 0.6.0 启动后核对原三张表定义及记录未变。编辑、恢复、重新打开通过。另有含早期内部 V2 的自动化测试 |
| 页面 | TypeScript 与生产构建成功。Uvicorn、Vite 预览和 Chromium 实测编辑、取消、空稿拒绝、写入失败保留说明与正文、重试、双标签冲突、逐版读取、差异分类、交换、取消和确认恢复。刷新和进程重启后保留四版，V4 与 V1 完全一致 |
| 长文与适配 | 在 320、390、768、1024、1440 像素下检查弹窗无横向溢出。开发服务器另测 35 万汉字稿件，插入两字后对比显示准确，首尾长段落折叠 |
| Git | main 保留原提交 0ea2342。累计 16 个已跟踪文件修改、47 个未跟踪文件。无暂存、提交或推送。`git fsck --full` 和差异空白检查通过 |

### 回归修复与边界

- 首轮新测试发现恢复请求携带额外正文时错误码不准确，改为 422 `INVALID_REQUEST`。超长行和多种 Unicode 行分隔符纳入对比工作量限制，加入长文本无损重组断言。
- 浏览器测试切换到共享上下文以测试两个标签页。补充删除 CR 与 LF 之间文字的用例，保证可见空行数不变。
- 运行环境没有 Windows 命令解释器，未执行 Windows PowerShell、`npm.cmd run build` 和 `verify.cmd`。Linux 的 npm 提示环境 http-proxy 配置警告，退出码为 0。
- 暂无跨会话草稿、自动合并、其他格式导入或 AI 调用。数据库为单机明文，旧客户端不识别恢复元数据。升级时先停服备份，再使用副本。

### 测试和解压复测

从仓库根目录执行。浏览器测试需安装 Playwright Chromium 或设置 `CHROMIUM_EXECUTABLE` 指向已有的 Chromium。交付验收在新的含中文和空格目录解压，逐文件比对源码和 Git 内容，再重新安装依赖、执行相同检查并核对 Git 状态。所有用例均不使用日常数据库。

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[test]" playwright==1.62.0
.venv/bin/python -m pip check
.venv/bin/python -m pytest -q
cd ../frontend
npm ci --no-fund --no-audit
./node_modules/.bin/tsc --noEmit
npm run build
cd ..
backend/.venv/bin/python frontend/tests/projects_e2e.py
git fsck --full
git diff --check
git diff --cached --check
git status --short --branch -uall
```

### 本轮文件清单

以下按 0.5.0 压缩包逐文件比较，区别于 Git 相对 Task 001 的累计工作区状态。本轮没有移除文件。

**新增 10 个文件**

- `backend/app/api/versions.py`
- `backend/app/schemas/versions.py`
- `backend/app/services/version_diff.py`
- `backend/tests/test_versions.py`
- `frontend/src/api/versions.ts`
- `frontend/src/components/NovelReader.tsx`
- `frontend/src/components/VersionDiff.tsx`
- `frontend/src/components/VersionHistory.tsx`
- `frontend/src/components/versions.css`
- `frontend/tests/versions_e2e.py`

**修改 22 个文件**

- `AGENTS.md`
- `README.md`
- `backend/app/api/errors.py`
- `backend/app/domain/__init__.py`
- `backend/app/domain/novel.py`
- `backend/app/main.py`
- `backend/app/repositories/novels.py`
- `backend/app/schemas/novel.py`
- `backend/app/services/novels.py`
- `backend/pyproject.toml`
- `docs/ARCHITECTURE.md`
- `docs/DEVELOPMENT_PLAN.md`
- `docs/PRD.md`
- `frontend/package-lock.json`
- `frontend/package.json`
- `frontend/src/App.tsx`
- `frontend/src/api/novels.ts`
- `frontend/src/components/Icon.tsx`
- `frontend/src/components/NovelDialogs.tsx`
- `frontend/src/components/NovelLibrary.tsx`
- `frontend/src/types.ts`
- `frontend/tests/projects_e2e.py`

## Task 002-04 · 2026-12-19

v0.5.0 在 0.4.0 的完整未提交工作区上增加单文件 TXT 导入、可切换编码的全文预览及确认保存。没有新增应用依赖，没有重建仓库或迁移数据库。保留旧版的粘贴、编辑与删除确认。两个新接口、单文件 4 MiB 限制和原文保护规则见[架构说明](ARCHITECTURE.md#txt-预览和确认)。

### 验收记录

Linux x86_64，Python 3.12.16，SQLite 3.55.0，Node.js 24.24.0，npm 11.21.3，Playwright 1.62.0，Chromium 158。验收使用合成文本、独立临时库和本机回环端口。未使用实际运行数据库。

| 实测项目 | 结果 |
| --- | --- |
| 开发前 | 旧包与工作区源码逐文件一致。原 70 项 pytest、生产构建和浏览器用例通过 |
| 后端 | 132 项 pytest 通过，包括 62 项新增用例。验证编码、BOM、手动选择、混合换行、特殊字符、空白、损坏字节、伪装文件、上传中断和 4 MiB 边界 |
| 隔离与回滚 | 升级前后没有更改原有表结构。在 0.4.0 创建旧稿，0.5.0 追加同名 TXT 后旧稿所有字段未变。跨项目、过期预览和文件替换均被拒绝。临时触发器令版本写入失败，项目时间与两张小说表无变化 |
| 端到端 | 实际启动 Uvicorn 与 Vite，Chromium 选择文件、读取状态、编码与预览、取消、重新选择、保存失败保留预览、重试、重复导入、刷新、打开详情全部通过。重启后验证已存原文和哈希，并验证未保存预览失效 |
| 页面与构建 | tsc 和 Vite 生产构建通过。浏览器复查宽度 320、390、768、1024 和 1440 像素，弹窗无横向溢出。开发服务器单独验证 35 万个中文字的预览及取消 |
| Git | main 保留 Task 001 的 0ea2342，未暂存、提交或推送。累计修改 16 个已跟踪文件，另有 37 个未跟踪文件。Git 完整性及差异空白检查通过 |

### 问题与边界

- 复现无 BOM 的 UTF-16 短句“春天”可按 UTF-8 读成符号。把“推测结果，请核对”放在检测编码旁，支持手动切换和再次核对。修复以 RIFF 起头的一般文字被误判为媒体文件的情况，加入回归测试。
- 前后端测试均通过。运行环境没有 Windows 命令解释器，未实测 `npm.cmd run build`、`verify.cmd` 或 PowerShell。Linux 使用 `npm run build`，npm 提示环境中的 http-proxy 配置警告，构建退出码为 0。
- 仅限本地单用户。未实现 DOCX、PDF、OCR、历史版本恢复、公开编辑接口或 AI 调用。编码自动推测不能保证唯一解。文本为明文存储，需保留原文件和数据库备份。

### 复现命令

下列命令从仓库根目录开始，Windows 操作见 [README](../README.md)。浏览器测试使用已配置的 Playwright Chromium，或通过 `CHROMIUM_EXECUTABLE` 指向临时 Chromium 可执行文件。

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[test]" playwright==1.62.0
.venv/bin/python -m pip check
.venv/bin/python -m pytest -q
cd ../frontend
npm ci --no-fund --no-audit
./node_modules/.bin/tsc --noEmit
npm run build
cd ..
backend/.venv/bin/python frontend/tests/projects_e2e.py
git status --short --branch -uall
git diff --check
git diff --cached --check
git fsck --full
```

### 本轮文件清单

相对 0.4.0 压缩包新增 7 个、修改 21 个文件。累计 Git 状态还包括以往任务的工作区修改。以下清单按交付包逐文件比较。

- 新增 `backend/app/api/txt.py`
- 新增 `backend/app/schemas/txt.py`
- 新增 `backend/app/services/txt.py`
- 新增 `backend/app/services/txt_import.py`
- 新增 `backend/tests/test_txt.py`
- 新增 `frontend/src/components/TxtImportDialog.tsx`
- 新增 `frontend/tests/txt_e2e.py`
- 修改 `AGENTS.md`
- 修改 `README.md`
- 修改 `backend/app/api/errors.py`
- 修改 `backend/app/main.py`
- 修改 `backend/app/schemas/novel.py`
- 修改 `backend/app/services/novels.py`
- 修改 `backend/pyproject.toml`
- 修改 `docs/ARCHITECTURE.md`
- 修改 `docs/DEVELOPMENT_PLAN.md`
- 修改 `docs/PRD.md`
- 修改 `frontend/package-lock.json`
- 修改 `frontend/package.json`
- 修改 `frontend/src/App.tsx`
- 修改 `frontend/src/api/http.ts`
- 修改 `frontend/src/api/novels.ts`
- 修改 `frontend/src/components/Icon.tsx`
- 修改 `frontend/src/components/NovelDialogs.tsx`
- 修改 `frontend/src/components/NovelLibrary.tsx`
- 修改 `frontend/src/styles.css`
- 修改 `frontend/src/types.ts`
- 修改 `frontend/tests/projects_e2e.py`

## Task 002-03 · 2026-12-19

交付 v0.4.0。以 Task 002-02 完整工作区为起点，保留 Task 001 的 Git 历史与前两轮未提交修改。已完成本地小说原文持久化、四个 API、详情页粘贴和阅读。按本次任务书将 TXT 导入移至下一阶段。运行依赖和 npm 锁定的依赖版本保持不变。

### 执行记录

在 Linux x86_64 环境执行，Python 3.12.16，SQLite 3.55.0，Node.js 24.24.0，npm 11.21.3，Playwright 1.62.0 与 Chromium 158。所有写入和故障注入均在独立临时库中完成。

| 检查 | 结果 |
| --- | --- |
| 原版 Task 002-02 | npm ci、TypeScript、Vite 构建和浏览器端到端测试通过。后端首次执行 39 项通过，1 项失败 |
| 修复原有日期用例 | 测试混用了真实创建时间和固定的 2026-12-19 零点更新时间。改为同时固定两次时间，保留严格递增断言并新增两项精确值断言。修复后原有 40 项全部通过 |
| 后端依赖和 pytest | 依赖一致，70 项通过，含 30 项新增用例。覆盖完整性、哈希、隔离、外键、约束、级联、异常回滚和旧库升级 |
| 版本冲突 | 两个独立 Session 同时提交修订，仅一个成功，原文未变。该用例额外连续复测 3 次通过 |
| Uvicorn 与真实 HTTP | 健康检查、保存、列表、详情、正文、错误响应、修改 URL 后的隔离均通过 |
| 升级 | 用原版 0.3.0 在临时库创建和编辑项目，0.4.0 读到全部原字段并成功追加小说 |
| 前端生产与开发 | 类型检查和生产构建通过。在 Vite 预览及开发服务器验证列表、弹窗、保存、只读正文、保存失败与恢复、过期确认保护。浏览器测试启动后端新进程，再次逐字比较正文 |
| 屏幕宽度 | 320、390、768、1024、1440 像素下项目和小说列表未出现整页横向溢出 |

### 复现命令

在仓库根目录执行。下列为 Linux 命令。验收使用环境变量 `CHROMIUM_EXECUTABLE` 指向工作区临时 Chromium 可执行文件。已用 Playwright 安装配套浏览器时可省略该变量。Windows 命令见 [README](../README.md)。

```bash
cd backend
python3.12 -m venv .venv
.venv/bin/python -m pip install -e ".[test]" playwright==1.62.0
.venv/bin/python -m pip check
.venv/bin/python -m pytest -q
cd ../frontend
npm ci --no-fund --no-audit
./node_modules/.bin/tsc --noEmit
npm run build
cd ..
backend/.venv/bin/python frontend/tests/projects_e2e.py
git status --short --branch -uall
git diff --check
git fsck --full
```

未在 Windows 原生执行 PowerShell、`npm.cmd run build` 和 `verify.cmd`。应用为本机单用户工具，项目头不承担多用户身份认证。原文以明文保存，不要将数据库放入交付包。尚未实现文件导入、公开编辑或恢复、历史版本界面、AI 生成。

### 本轮文件清单

相对 Task 002-02 交付包，新增 11 个、修改 25 个文件。以源码和文档为准，忽略测试缓存。

- 新增 `backend/app/api/novels.py`
- 新增 `backend/app/api/session.py`
- 新增 `backend/app/domain/novel.py`
- 新增 `backend/app/repositories/novels.py`
- 新增 `backend/app/schemas/novel.py`
- 新增 `backend/app/services/novels.py`
- 新增 `backend/tests/test_novels.py`
- 新增 `frontend/src/api/http.ts`
- 新增 `frontend/src/api/novels.ts`
- 新增 `frontend/src/components/NovelDialogs.tsx`
- 新增 `frontend/src/components/NovelLibrary.tsx`
- 修改 `AGENTS.md`
- 修改 `README.md`
- 修改 `backend/app/api/errors.py`
- 修改 `backend/app/api/projects.py`
- 修改 `backend/app/core/database.py`
- 修改 `backend/app/domain/__init__.py`
- 修改 `backend/app/main.py`
- 修改 `backend/app/repositories/projects.py`
- 修改 `backend/app/services/projects.py`
- 修改 `backend/pyproject.toml`
- 修改 `backend/tests/test_projects.py`
- 修改 `docs/ARCHITECTURE.md`
- 修改 `docs/DEVELOPMENT_PLAN.md`
- 修改 `docs/PRD.md`
- 修改 `frontend/package-lock.json`
- 修改 `frontend/package.json`
- 修改 `frontend/src/App.tsx`
- 修改 `frontend/src/api/projects.ts`
- 修改 `frontend/src/components/ConfirmDeleteDialog.tsx`
- 修改 `frontend/src/components/Icon.tsx`
- 修改 `frontend/src/components/ProjectInfo.tsx`
- 修改 `frontend/src/pages/ProjectDetail.tsx`
- 修改 `frontend/src/styles.css`
- 修改 `frontend/src/types.ts`
- 修改 `frontend/tests/projects_e2e.py`

## Task 002-02 · 2026-12-18

在 Task 002-01 基础上增加项目元数据编辑和删除。PATCH 支持名称、描述部分更新，允许清空描述，更新时间由服务端刷新；DELETE 永久删除项目元数据，前端必须通过确认窗口后才提交。当前没有关联原文或生成产物，因此采用硬删除；未来增加关联数据前必须重新评估删除策略。

### 实际验证

Linux，当前容器 Python 3.13.5（项目目标为 Python 3.12）。后端新增更新、清空描述、输入校验、无效/不存在 ID、删除隔离、重启持久化及数据库写入失败回滚测试。前端源码和 E2E 脚本已更新，但当前环境访问 npm registry 时 DNS 返回 `EAI_AGAIN`，依赖安装超时，尚未运行 TypeScript 类型检查、Vite 构建或浏览器 E2E。

| 操作 | 实际结果 |
| --- | --- |
| `cd backend && python -m pytest -q` | 40 passed，使用测试临时 SQLite 文件 |
| `python -m py_compile frontend/tests/projects_e2e.py` | 通过 |
| 使用全局 TypeScript `transpileModule` 解析 `frontend/src` | 14 个 TS/TSX 文件语法解析通过；不等同于完整类型检查 |
| `cd frontend && npm ci` | 未完成；npm registry DNS `EAI_AGAIN`，未能获取 Vite 依赖 |
| `cd frontend && npm run build` | 未能执行完整构建；依赖缺失导致 `@types/node` 和 `vite/client` 类型定义不可用，不代表构建代码已验证 |
| `python -m pip check`（当前全局 Python） | 报告预装的 MoviePy 与 Pillow 版本冲突；属于共享容器全局环境，不是项目依赖锁定环境的验证结果 |

### 实现边界与风险

- 删除是不可恢复的硬删除，仅涉及当前项目元数据表。未来增加小说原文、阶段运行和生成产物后，必须增加级联保护或回收站/备份策略，不能直接沿用当前行为。
- 原生 Windows 的 PowerShell、`npm.cmd` 和 `verify.cmd` 仍待实机验证。

## Task 002-01 · 2026-12-18

基于 Task 001 提交 `0ea2342` 的本地工程，完成项目创建、列表、详情与持久化。保留 SQLite 健康检测和原有 4 项自动化测试。未增加运行时依赖。Windows 安装及复测命令见 [README](../README.md)，字段和返回值见 [技术架构](ARCHITECTURE.md)。

### 实际验证

Linux，Python 3.12.16，Node.js 24.21.0，npm 11.19.0，Chromium 156。浏览器测试使用 Playwright 1.62.0。所有项目数据都写入临时目录，未用日常数据库试建项目。

| 操作 | 实际结果 |
| --- | --- |
| 后端目录执行 `.venv/bin/python -m pip check` 和 `.venv/bin/python -m pytest -q` | 依赖一致，26 项通过。包含 4 项原有测试和 22 项项目管理测试 |
| 前端目录执行 `npm run build` | TypeScript 检查与 Vite 生产构建通过 |
| 前端目录执行 `python tests/projects_e2e.py` | 独立端口真实 Uvicorn 和 Vite 预览。空状态、名称校验、两次成功创建、写入失败及重试、详情、刷新、后端重启、404、422 均通过 |
| 使用浏览器分别访问 Vite 开发与生产预览 | 创建 3 个项目，按名称查找、打开详情并返回，刷新页面后仍能看到 3 个项目。后端进程重启后，比较 API 返回的全部字段，3 个项目完全一致 |
| 停止后端并提交，另用不存在的数据库父目录提交 | 连接断开及数据库 503 均显示原因，表单保留输入。恢复后同一份表单重试成功，列表增至 4 项 |
| 320、390、768、1024、1440 像素宽度 | 列表没有横向溢出 |

### 发现与修复

- 在实现创建接口前，新测试收到 HTTP 404。加入项目路由、服务和仓储后创建返回 201，重启后能读回同一项目。
- 首次浏览器验收时弹窗焦点落在关闭按钮。改为弹窗打开后聚焦名称框，并加入焦点断言，复测通过。
- 在临时数据库中用 SQLite 触发器让插入后报错。接口返回 503，未留下失败记录，既有项目可读，解除故障后重试成功。
- 工作区为 Linux，未在原生 Windows 验证 PowerShell、`npm.cmd` 及 `verify.cmd`。未接入任何模型。

## Task 001 · 2026-12-18

本轮只初始化本地工程。首次安装、启动、停止和复测命令见 [README](../README.md)。仓库协作约定见 [AGENTS.md](../AGENTS.md)。

### 实际验证

在 Linux 工作区执行，Python 3.12.16，SQLite 3.55.0，Node.js 24.21.0，npm 11.19.0。前端分别验证开发服务器与构建预览，浏览器使用 Chromium。所有生成接口均未接入。

| 编号 | 操作 | 预期 | 实际结果 |
| --- | --- | --- | --- |
| 01 | 启动 Uvicorn，直接请求健康接口 | HTTP 200，服务及数据库正常 | 通过，返回 ok 和 ok |
| 02 | 启动开发服务器与构建预览，分别打开首页 | 正确加载页面和代理接口 | 通过，5173、4173 均显示后端已连接 |
| 03 | 停止后端后点击重新检测 | 无法连接后端 | 通过，页面给出端口提示 |
| 04 | 在临时配置中指定不存在的数据库父目录 | HTTP 503，数据库不可用 | 通过，响应中无文件路径 |
| 05 | 恢复正常后端，点击重新检测 | 后端已连接 | 通过 |
| 06 | 测试浏览器拦截请求，模拟缺少字段的 200 响应 | 接口响应异常 | 通过 |
| 07 | 测试浏览器暂挂请求，超时后解除拦截 | 超时提示，下一轮自动恢复 | 通过 |
| 08 | 依次检查 320、390、768、1024、1440 像素宽度 | 无水平滚动条 | 通过 |

- `python -m pip check` 通过，`python -m pytest -q` 共 4 项通过。测试使用临时数据库。
- 在隔离副本故意把正常响应的 `database` 改名为 `db`，得到 `1 failed, 3 passed`。恢复字段后 `4 passed`。这是人为制造的契约错误，未修改仓库测试。
- 与目标机同版本的 Linux npm 执行 `npm ci` 及 `npm run build` 通过，包含 TypeScript 类型检查和 Vite 生产构建。另用 npm 的 Windows x64 依赖选项验证了锁文件解析与包下载。
- Windows 验证仍待完成。当前环境无法启动 Windows 命令解释器，未在 Windows 原生执行 `npm.cmd run build`、`verify.cmd` 或 PowerShell 首次安装。Windows x64 依赖检查未执行安装脚本。
- 第 06、07 条只在浏览器测试中模拟，应用本身始终调用真实健康接口。

## 后续计划

| 顺序 | 任务 | 后续验收重点 |
| --- | --- | --- |
| 1 | 三阶段数据契约 | 明确各阶段的输入、输出、来源、状态和错误，后续阶段引用上一阶段产物 |
| 2 | 模型调用与编排 | 经授权再连接模型，验证渠道不可用、手动指定、按规则分配、整条运行与单步重试 |
| 3 | 对照与修订 | 用完整样例核对事实，建立至少 10 条原文、剧本和分镜对应记录 |
| 4 | 扩展评估 | 根据课程进度再决定视频生成、导出和桌面打包范围 |

## 课程过程记录

依据《报告要求.zip》内第 1 至 6 次说明，后续保留每次实际改动、验证结果与未完成项。前两次关注范围、职责和可复现的操作，第三次关注业务接口、字段约束和持久化，第四次关注通检、排错和 AIGC 事实对照，第五次关注红绿测试、工具权限和项目上下文，第六次关注规则、提交钩子与质量检查。

当前已验证健康检查、项目接口、TXT 预览与确认、小说原文和项目元数据持久化。生成结果对照、模型工具授权与越权拒绝、Git 钩子和完整质量门禁均没有完成。历史报告不作为已开发功能的证据。

## Task 014 · 云端视频适配 v1.4.0
完成显式授权、可灵和 Seedance 提交/查询协议适配及失败状态，实际运行 9 项新增模拟传输测试通过。无真实密钥、无收费调用，平台联调待办。下一阶段为片段合成。

## Task 015 · 本地合成 v1.5.0
实现片段选取、排序、统一画幅和音频、合成确认、预览下载、持久化来源清单。4 项新增后端测试通过，TypeScript/Vite 构建通过。最初音频 AAC 拼接产生 DTS 冲突，修正为 PCM 中间格式并复测通过。最终浏览器回归见 Task 016。
