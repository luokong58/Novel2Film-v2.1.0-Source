# 视频制作技术与边界

Task 014：可灵 4.0 Flash（新加坡官方接口），Seedance（火山方舟中国区，模型或接入点由用户填写）。云端默认关闭。仅文生视频，720p、16:9、整数秒，可灵 3–15 秒、Seedance 本地限制 4–15 秒；具体模型权限、支持时长、地区、计费以供应商为准。若模型不支持参数，会明确失败或提交结果未知。无自动重试、轮询、购买、下载或上传参考图。每次显式确认才发送任务提示词，提交结果不确定时需在平台核查，避免重复计费。可灵可按本地任务 UUID 查询；Seedance 若未获得任务号则需手工核查。停止本地跟踪不会取消远端任务。平台返回链接仅暂存在本次响应和界面，用户自行打开、下载、导入和关联；不核验手工上传的来源或版权。

配置（仅在本地 .env，默认关闭）：
- N2F_ALLOW_VIDEO_CLOUD=1
- KLING_VIDEO_API_KEY：可灵新加坡官方 API Key
- SEEDANCE_VIDEO_API_KEY：火山方舟 API Key
- SEEDANCE_VIDEO_MODEL：具体有权限的模型 ID 或接入点

控制接口：GET /api/settings/video-providers 返回渠道是否可用，不返回凭证。视频任务 /{task_id}/run 明确传 consent=true，/{task_id}/poll 手动查询、/{task_id}/attach 手工关联、/{task_id}/abandon 停止本地跟踪。真实供应商响应兼容性未经付费联调，自动化使用替换传输的测试。

官方文档（2026-12-20 开发时参考）：
- https://kling.ai/document-api/api/video/4-0-flash/text-to-video
- https://docs.volcengine.com/docs/ark/create-video-generation-task-api?lang=zh
- https://docs.volcengine.com/docs/ark/get-video-generation-task-api?lang=zh

密钥只从环境变量或项目根目录 .env 读取，请勿写入项目数据、截图、共享仓库或交付包。按供应商页面核实价格及使用权限后再启用。

## 本地成片
影视制作窗口选择已完成片段加入成片，调整顺序并填写名称。合成任务在本机运行，生成 960×540 / 24 fps H.264 + AAC MP4。音频保留，无声补静音；片段原字节不修改。超过 180 秒、20 段、256 MiB 输入或 64 MiB 输出会拒绝。分镜在处理中变化时不会保存结果。包含 Mock 的成片被标记并保留原有可见水印。选择列表为临时草稿，已保存的成片及有序清单可在项目素材库再次查看、下载。没有剪切、字幕、转场、配乐混音或自动下载外部视频。
