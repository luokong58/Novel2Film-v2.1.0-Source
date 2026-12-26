# 2.1.0 工作台技术说明

桌面版通过“帮助 → 服务状态”查看本次本机地址。源码开发模式的接口文档地址为 http://127.0.0.1:8000/docs 。本目录含离线 OpenAPI.json。

## 导入

POST `/api/projects/{project_id}/documents/preview` 与 `/confirm` 共用二进制请求体，带 X-Project-ID 和 URL 编码的 X-File-Name。确认时再传 URL 编码的 X-Title 及 X-Preview-Token。预览返回 content、characters、chapters 和 token。确认重新解析，验证绑定项目、格式和完整文件字节的进程级令牌，然后复用 NovelService.create。令牌允许重复使用，重启失效。再次确认会创建新来源。文件不落盘。

DOCX 用 defusedxml 读取 ZIP 中的 word/document.xml，禁用 DTD，不加载外部链接。最多 1,000 项，声明解压总量最多 24 MiB，拒绝重复项和 VBA 项。按文档顺序取正文段落，表格也按段落展开，Heading1–3 和对应中文样式辅助划章。PDF 用 pypdf 子进程提取，最多 300 页，超时 6 秒，Linux 另限进程地址空间 512 MiB。两类输入均限 4 MiB，提取后不超过 4,194,304 码点。解析器并非完整的恶意文件沙箱。

## 创作接口

GET `/api/settings/providers` 仅列出渠道、模型和配置状态。GET 和 POST `/api/novel/{novel}/versions/{version}/studio` 要求 X-Project-ID。GET 返回当前版本、目录修订号 revision、最后一次运行编号 expected、按原文段 UUID 索引的 sources、三个阶段的最新结果和最近 50 条运行摘要。POST 每次只执行一个阶段。浏览器按顺序等待前一阶段结束，失败即停止。例子假设首次运行且目录修订号为 1。

```json
{"stage":"analysis","provider":"mock","style":"自然光","consent":false,"expected":0,"revision":1}
```

- 继续时用上次响应中的 expected 和 revision，依次提交 script、shots。provider 可选 mock、local、auto、openai、gemini、claude。云端还要求服务器允许、凭据和请求 consent 为 true。自动模式以阶段偏好、可用配置、原稿长度及零云端预算为依据。没有自动跨渠道付费重试。
- 用 edit 传完整结果数组可保存人工修订。每段一条，保留 ref 和顺序。Pydantic 校验类型、长度、引用与镜头秒数。输入分析包含全文各段，剧本读取分析，分镜读取剧本。各阶段均有原文依据。模型请求含架构和上下文，限 60,000 字符，HTTP 超时参数 60 秒。无法保证模型上下文足够。
- 项目或版本不匹配返回 404，冲突及阶段次序错误返回 409，非法输入返回 422，数据库异常返回 503。模型请求失败时返回 HTTP 200 的运行状态，必须检查 stages 中的 status。失败记录含脱敏原因，允许手动重试。

## 数据与运行

SQLite 启动补建 studio_runs。每条记录保存自增 ID、原稿外键、章节修订、阶段、上游运行 ID、渠道信息、风格、状态、输出及 UTC 起止时间。项目删除逐级级联。BEGIN IMMEDIATE 内先核对版本、修订和最后运行号，再记 running。模型调用不占用数据库写锁。完成时重新核对，写 success、failed 或 stale。新结果或人工编辑使下游的 parent 不匹配，读取时显示需重跑。新稿独立运行，旧稿数据保留。历史摘要不支持回滚产物。进程异常中断不会自动续跑。

原文 UUID 在分析、剧本、分镜间保持一致。展示时按 ref 连接三个数组和 sources。输出 JSON 是含原文的快照，不含密钥。浏览器 Canvas 根据画面关键词、景别、时长和运镜生成示意帧，MediaRecorder 录制无声 WebM。当前没有调用可灵、Seedance 或图像服务。

## 验证边界

Mock 使用规则摘录，无真实推理。对 OpenAI Chat Completions、Gemini generateContent、Claude Messages、本地兼容服务只模拟传输返回。尚无真实账号、实际成本、可用模型、质量或延迟结论。真实模型评估要另行授权。无跨用户身份验证、OCR、Windows 安装包或后台作业队列。

## Task 011 · 制作成果下载

`GET /api/novel/{novel}/versions/{version}/studio/export/{kind}?expected=3&revision=1&include_source=false`

必须传 X-Project-ID；expected 和 revision 来自本次 GET studio 响应。以一个读取事务核对当前稿件、运行号、修订号及目标阶段的 success 状态。成功 200，返回 attachment、no-store、nosniff；错误按现有 JSON 错误契约返回。不存在或项目不匹配 404，状态或快照变化 409，非法参数 422，数据库异常 503。

| kind | 对应阶段 | 下载文件 |
| --- | --- | --- |
| analysis-md | analysis | analysis.md（UTF-8） |
| script-md | script | screenplay.md（UTF-8） |
| storyboard-csv | shots | storyboard.csv（UTF-8 BOM、CRLF，便于中文表格软件读取） |
| video-prompts | shots | video-prompts.txt（UTF-8，人工提示词草稿） |

每份产物包含原稿版号和 UUID、目录修订、阶段运行 ID、渠道、模型、Mock 或生成说明、用户修订标识和每段原文引用。CSV/提示词起止秒数从 0 起累加分镜时长，不代表真实媒体长度。CSV 对常见公式前缀加单引号，Markdown 对自由文本转义。下载不创建运行记录。不额外附带原文（默认），include_source=true 仅对 Markdown/CSV 生效。生成字段可能含原文摘录。旧 JSON 快照仍可用于核查，包含原文、过期结果及状态，不属于本接口的制作成果。

前端表单只编辑现有数据结构，字符数按码点检查，人物最多 40 项，时长 1–15 整数秒；后端 Pydantic 保持最终判定。JSON 高级编辑不得把 null 等非数组当成生成请求。保存失败保留草稿，支持切换 JSON 复制后人工处理冲突。尚无跨会话草稿、自动合并、一场多镜或真实媒体上传/生成。
