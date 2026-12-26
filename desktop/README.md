# Novel2Film 2.1.0 · Windows 桌面版

将整个 ZIP 解压到一个新文件夹。打开 `Novel2Film-v2.1.0`，双击 **Novel2Film.exe**。请把旁边的 `runtime` 文件夹和 EXE 放在一起。

**有 v2.0.0 项目时，请先迁移。** 关闭旧版，在原工程的 `backend` 下找到 `novel2film.sqlite3`。如果以前指定了其他数据库，请选择实际使用的文件。先备份原库和同名日志，再将停服后的数据库副本拖到 EXE 图标上，确认导入。软件会再制作一份经过校验的备份。若已经启动过桌面版，请先阅读 [使用手册](使用手册.md) 的恢复步骤。

## 运行条件

- 64 位 Windows 10 或 11，Microsoft Edge WebView2 Evergreen Runtime x64，.NET Framework 4.8 或更高版本。已在 Windows 11 家庭中文版上测试。
- 已携带 Python 运行库、前端生产文件、FFmpeg 和 ffprobe。双击启动即可，首次打开会初始化本机数据。
- 主窗口右上角显示“后端已连接”时即可使用。默认采用 Mock，适合离线演示。

## 数据与退出

“应用 → 打开数据目录”会打开 `%LOCALAPPDATA%\Novel2Film`。“应用 → 备份数据库”保存项目、所有原文版本、工作台、媒体和成片。升级前请把备份另存到安全位置。

待当前保存或合成完成后，关闭窗口或选择“应用 → 安全退出”。下次直接双击同一程序。

- [使用手册](使用手册.md)
- [故障排查](故障排查.md)
- [Windows 验收报告](docs/Windows验收报告.md)
- [第三方组件与许可](LICENSES/说明.md)
