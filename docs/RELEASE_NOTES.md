# Novel2Film v2.1.0 · Windows 桌面版

2026-12-22 · 新增独立窗口、动态本地端口、服务状态和安全退出。修复 Windows 返回错误 JavaScript 类型导致的启动黑屏。随包提供运行库、生产页面、FFmpeg 与 ffprobe。

首次使用旧项目请先关闭旧版并备份，按[使用手册](../desktop/使用手册.md)导入数据库副本。验收范围见[Windows 验收报告](Windows验收报告.md)。

## Novel2Film v2.0.0 · 本地交付

版本日：2026-12-20。基于 v1.1.0 持续开发，不修改原文或旧项目数据库。主功能为小说导入 → 理解 → 剧本 → 分镜 → 素材库 → 视频任务 → 本地成片。真实模型需要自行授权配置，本轮全部离线或模拟传输。

## 发布检查
- 308 项后端自动测试通过；前端 TypeScript 和生产构建通过。
- 6 套 Chromium 浏览器端到端测试：项目和原文/章节/重启、工作台导入和分镜、编辑及制作导出、媒体素材、视频任务和成片、单端口重启。MP4 下载后实际 FFmpeg 完整解码，重启后比对 SHA-256。
- v1.1.0 实际程序生成的临时 SQLite 经 v2.0.0 启动后八张原表逐行相等，新建 media_assets、video_tasks，外键检查通过。
- 示例 examples/film 含本机生成的 2 秒 Mock MP4 及来源清单，不是真实 AI 生成。
- Git 未提交、未推送、保留原历史和工作区。
- Windows 使用 setup.cmd/start.cmd；当前仅 Linux 执行相同 Python/Node 服务。未验证 Windows 命令、原生安装或商业云端收费生成。
- FFmpeg 是可选本机依赖，媒体导入和视频合成必须可用。未安装 Ollama，不使用 Docker，不修改系统配置。

启动及配置见 README、USER_GUIDE、VIDEO；接口清单见 OpenAPI.json，数据库与服务边界见 ARCHITECTURE。文档记录早期版本的历史验收；当前版本以本记录为准。
