# Windows 桌面版构建与回归

使用应用时，请先看 [桌面手册](../desktop/使用手册.md)。本页供维护者使用。

## 从源码构建

1. 使用 Windows x64、Python 3.12 x64 和 Python Launcher、Node.js 24、npm 11。建议在较短的新目录中解压源码。构建前退出该目录中正在运行的程序，确保构建目录中没有需要保留的个人文件。
2. 在工程根目录运行 **build-desktop.cmd**。脚本使用 backend/.venv，校验依赖，按前端锁文件安装并生产构建，以 Novel2Film.spec 生成目录版，最后执行 desktop/media.py 和 desktop/release.py。重新构建会替换 dist/Novel2Film。首次构建需要联网获取依赖。
3. 若网络无法直接获取 FFmpeg，可把 [固定发行包](https://www.gyan.dev/ffmpeg/builds/packages/ffmpeg-9.1-essentials_build.zip) 原样放入 build/ffmpeg-9.1-essentials_build.zip。构建脚本会校验完整 SHA-256，再从中提取可执行文件和许可。详见 [组件说明](../desktop/licenses/说明.md)。
4. 本地运行 dist/Novel2Film/Novel2Film.exe。分发使用 dist/Novel2Film-v2.1.0-Windows-Desktop.zip，附带 .zip.sha256。压缩包内以 Novel2Film-v2.1.0 为根目录。保留完整 runtime 目录。

## 运行回归

在测试机安装 WebView2 Evergreen x64，进入工程根目录，在 PowerShell 中执行下列命令。PATH 的临时设置仅用于让源码测试找到与桌面版相同的媒体组件。

~~~powershell
$python = (Resolve-Path .\backend\.venv\Scripts\python.exe).Path
& $python -m pip install -e "./backend[desktop,desktop-test,test]"
$oldPath = $env:Path
try {
    $env:Path = (Resolve-Path .\dist\Novel2Film\runtime\ffmpeg).Path + ";" + $env:Path
    Push-Location backend
    try { & $python -m pytest -q } finally { Pop-Location }
} finally { $env:Path = $oldPath }
& $python desktop\verify_windows.py
~~~

验证脚本创建临时用户目录。仅在这次测试中给 WebView2 开启回环调试端口，用 Playwright 驱动真实窗口。EXE 进程仅可从系统目录搜索命令，脚本会核实运行库位置、API 端口、页面及 Mock 成片。测试会强制结束自建的第一个实例，自动重启。看到 “Close the test window” 后关闭第二个测试窗口，确认脚本报告监听释放和验证通过。也可以将解压后的 EXE 路径传给脚本。

## 发行复核

- 在新 Windows x64 设备上，确认 Python 和 Node.js 均未安装，检查 WebView2。复制 ZIP，校验 SHA-256，解压至带中文和空格的目录。用资源管理器双击程序，检查中文工作台、连接状态、导入和成片。
- 备份后退出，重启 Windows，再次双击，核查项目、历史版本与媒体。验证应用关闭后监听端口已释放。
- 桌面程序仅收集应用代码和运行依赖。源码另带自动化用例所引用的两份仓库自拟测试样例（《潮汐电台》和 Mock.png）。其余演示输出、私有 .env、用户原文和数据库均不随包提供。

已执行的项目和限制见 [Windows 验收报告](Windows验收报告.md)。
