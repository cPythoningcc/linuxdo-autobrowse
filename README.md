# Linux.do Auto Browse

一个本地运行、可见浏览器的 Linux.do 个人阅读辅助工具。它会打开独立的 Chrome/Edge 窗口，等待你手动登录 Linux.do，然后以指定节奏浏览当前账号还没有读过的话题。

> 适合中文用户的个人阅读助手。请温和使用，遵守 Linux.do 规则和相关服务条款。

## 功能特点

- 只使用 Python 标准库，无需安装第三方 Python 包。
- 打开真实可见的 Chrome 或 Microsoft Edge 窗口。
- 首次运行时等待你在浏览器里手动登录 Linux.do。
- 按账号维护独立的 SQLite 已读话题数据库。
- 自动迁移旧版 `.visited_topics.json` 记录到首次识别到的账号数据库。
- 逐步滚动帖子，直到页面底部内容稳定。
- 支持无限浏览：`--visits 0`。
- 支持固定浏览数量：`--visits N`。
- Windows 提供一键启动脚本，可选择快速 / 中速 / 慢速三种阅读节奏。

## 负责任使用

请把它当作个人阅读辅助工具使用。不要用它刷数据、规避站点限制、绕过验证、抓取私密内容，或制造过高访问压力。你需要自行确保使用方式符合 Linux.do 规则和适用条款。

本工具有意使用可见浏览器，不隐藏自动化行为，不解验证码，不读取密码，也不收集登录凭据。

## 环境要求

- Windows、macOS 或 Linux
- Python 3.10+
- Google Chrome 或 Microsoft Edge

无需安装第三方 Python 依赖。

如果 Python 不在 `PATH` 中，可以在运行前设置 `PYTHON` 环境变量，指向你的 Python 可执行文件。

## 快速开始

### Windows 一键启动

双击项目目录里的：

```text
启动自动浏览.cmd
```

然后选择阅读节奏：

```text
1 = 快速
2 = 中速
3 = 慢速
直接回车 = 默认中速
```

三种模式只影响阅读节奏，包括停顿时间、滚动距离、底部稳定检查次数和单个话题最长停留时间。

### Windows PowerShell 启动

```powershell
cd path\to\linuxdo-autobrowse

# 快速
.\run_python_autobrowse.ps1 -Mode fast

# 中速，推荐默认节奏
.\run_python_autobrowse.ps1 -Mode medium

# 慢速，更温和
.\run_python_autobrowse.ps1 -Mode slow
```

### macOS / Linux 启动

```sh
cd path/to/linuxdo-autobrowse

# 快速
sh ./run.sh fast

# 中速
sh ./run.sh medium

# 慢速
sh ./run.sh slow
```

### 直接运行 Python

```powershell
python .\linuxdo_autobrowse.py --visits 0 --min-pause 0.9 --max-pause 2.2 --min-scroll 800 --max-scroll 1600 --end-stable-checks 2 --max-topic-seconds 420
```

首次运行时，浏览器可能会打开 `https://linux.do/login`。请在这个窗口里手动登录。检测到登录后，程序会自动开始浏览。

默认情况下，脚本会启动自己的可见 Chrome/Edge 实例，使用项目目录里的 `.chrome-profile/` 作为独立浏览器数据目录，并从 `--port` 指定的端口开始选择一个空闲 DevTools 端口。它不会默认复用你已经打开的其他 Chrome 调试会话。

如果你想连接自己手动启动的远程调试浏览器，请显式使用：

```powershell
python .\linuxdo_autobrowse.py --attach --port 9222
```

## 三种启动模式

| 模式 | 适用场景 | 参数概览 |
| --- | --- | --- |
| `fast` 快速 | 想更快浏览时使用 | 停顿 `0.9-2.2s`，滚动 `800-1600px`，单话题最长 `420s` |
| `medium` 中速 | 推荐日常使用 | 停顿 `1.8-4.0s`，滚动 `600-1200px`，单话题最长 `600s` |
| `slow` 慢速 | 更温和、更接近默认阅读节奏 | 停顿 `2.4-6.5s`，滚动 `420-900px`，单话题最长 `900s` |

## 常用参数

```powershell
# 无限浏览
python .\linuxdo_autobrowse.py --visits 0

# 浏览 100 个话题后停止
python .\linuxdo_autobrowse.py --visits 100

# 更慢、更温和的滚动
python .\linuxdo_autobrowse.py --min-pause 2.5 --max-pause 6.5 --min-scroll 420 --max-scroll 900

# 指定 Chrome 路径
python .\linuxdo_autobrowse.py --chrome-path "C:\Program Files\Google\Chrome\Application\chrome.exe"

# 连接你手动启动的 Chrome DevTools 端口
python .\linuxdo_autobrowse.py --attach --port 9222
```

## 可选：安装 Tampermonkey 用户脚本

项目还提供一个可选的 Tampermonkey 用户脚本。可以通过本地安装页安装：

```powershell
node .\serve-userscript.js
```

然后打开：

```text
http://127.0.0.1:8765/
```

点击 **Install / Update userscript**。

## 本地数据说明

以下运行时文件只保存在本地，并已通过 `.gitignore` 忽略，不应提交到 GitHub：

- `.chrome-profile/`：独立 Chrome/Edge 用户数据目录，包含登录状态、Cookie、缓存等。
- `account_databases/*.sqlite3`：按账号保存的已读话题数据库。
- `.visited_topics.json`：旧版历史文件，首次识别账号后会迁移。
- `*.log`：运行日志。

如果你想让某个账号重新浏览旧话题，可以删除 `account_databases/` 里对应账号的 SQLite 文件。

## 停止运行

在运行脚本的终端里按：

```text
Ctrl+C
```

如果是在后台启动的，可以停止 Python 进程：

```powershell
Get-Process python
Stop-Process -Id <PID>
```

## 许可证

MIT
