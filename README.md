# 抖音续火花

[![release](https://img.shields.io/github/v/release/Bright-1n/douyin-spark?label=release&color=2f6feb)](https://github.com/Bright-1n/douyin-spark/releases/latest)
[![license](https://img.shields.io/badge/license-MIT-3da639)](LICENSE)
[![platform](https://img.shields.io/badge/platform-Windows%2010%20%2F%2011-0078d4)](#环境要求)
[![python](https://img.shields.io/badge/python-3.10%2B-3776ab)](requirements.txt)

Windows 桌面小工具：每天到点，用本机浏览器自动给抖音里的好友发一句话，把「火花」续上。
不用第三方接口，全部动作都在你自己的浏览器里完成——扫码登录一次，之后它自己跑。

![界面](docs/screenshot.png)

## 下载

不想装 Python 的话，直接下打包好的单文件 exe：

**[→ 下载最新版](https://github.com/Bright-1n/douyin-spark/releases/latest)**

| 文件 | 说明 |
|---|---|
| `douyin-spark-v2.6.3-win64.exe` | 单文件，约 42 MB，双击即用；不写注册表、不装服务（下载后可改名成 `抖音续火花.exe`） |
| `SHA256SUMS.txt` | SHA-256 校验值，下完可对一下 |

> 直链：https://github.com/Bright-1n/douyin-spark/releases/download/v2.6.3/douyin-spark-v2.6.3-win64.exe

第一次运行 Windows 可能弹 SmartScreen（无数字签名的常规提醒）：点「更多信息」→「仍要运行」。
杀软也可能对 PyInstaller 单文件报毒，属于误报；介意就直接跑源码。

## 好用就给个 Star

这个工具没有广告、没有收费、没有后台服务器，代码全部在这。如果它帮你保住了几个火花，
点右上角的 **Star** 就是最实在的支持——也能让更多被「火花要断了」折磨的人搜到它。

## 它做什么

- **定时发**：设好时间（比如 12:00），到点自动给名单里的人各发一条消息
- **只补没发过的**：同一个人一天最多发一次；错过时间、开机晚了都会补，但不会重复打扰
- **名单管理**：读出全部会话，按火花数排序，勾选加入名单；也能按「有火花 / 没有火花」过滤
- **核对模式**：可查「今天程序留过言没有」，也可查「你今天自己聊过没有」，两者可叠加
- **文案池**：多条文案随机取一条，避免每天都发同一句
- **随机间隔 + 失败重试**：两人之间随机隔几秒，失败自动退避重试
- **登录失效提醒**：会话掉线会弹窗告诉你，一天只弹一次，之后每 30 分钟自己再试
- **后台守护 + 开机补跑**：关掉窗口也在跑；开机后会自动检查今天有没有漏发

## 环境要求

| 项目 | 要求 |
|---|---|
| 系统 | Windows 10 / 11 |
| 浏览器 | 本机装有 Microsoft Edge（或 Chrome），程序调用它 |
| Python（仅源码运行/自行打包） | 3.10 以上，开发使用 3.14 |
| 网络 | 能正常打开 douyin.com |

## 用打包好的 exe

1. 把 `抖音续火花` 整个文件夹放在**桌面或文档**里（别放 `C:\Program Files`，那里普通程序不能写文件）
2. 双击 `抖音续火花.exe`
3. 点「扫码登录」，用抖音 App 扫一下
4. 点「刷新会话列表」，勾选要续火花的人 → 「加入」
5. 写好文案，设好时间  「应用定时」

## 从源码运行

```bash
pip install -r requirements.txt
python -m playwright install msedge   # 首次需要下载浏览器内核
python src/app.py
```

源码运行时，`config.json`、`_run.log`、`dy_profile\` 都生成在**仓库根目录**，不会弄脏 `src\`。

命令行小工具：

```bash
python src/app.py --list        # 打印当前配置的名单
python src/app.py --now         # 立刻跑一次发送
python src/app.py --selftest    # 自检（不登录、不发送）
python src/app.py --help
```

## 自己打包

```powershell
.\build.ps1
```

产物在 `dist\抖音续火花.exe`（单文件，约 60 MB，含 Python 运行时与浏览器驱动）。

打包脚本会自动找 Python、装 PyInstaller、带上 Tk 的 tcl/tk 资源与图标，不需要手工改路径。

## 目录结构

```
.
├─ src\
│  ├─ app.py            # 界面、设置窗口、定时任务管理
│  ├─ sender.py         # 核心：驱动浏览器、扫会话、发送与校验
│  ├─ version_info.txt  # exe 的版本信息
│  └─ app.ico
├─ build.ps1            # 一键打包
├─ run.bat              # 源码直跑
└─ requirements.txt
```

运行时才会生成、不进仓库的文件：`config.json`、`_run.log`、`_running.lock`、`dy_profile\`、`dy_shots\`。

## 工作原理

1. 用 Playwright 以持久化上下文启动 Edge，`dy_profile\` 保存登录态
2. 打开 `https://www.douyin.com/chat`，等会话列表渲染
3. 依次点击目标会话 → 在 `contenteditable` 编辑器里输入 → 点发送按钮
4. 发送后回读消息列表，确认出现了这条新消息（拿 id 比对，而不是"看起来像成功了"）
5. 每人之间随机间隔；失败按 60s→180s→300s→…→900s 退避重试

选择器集中在 `src/sender.py` 顶部（`SEL_CONV` / `SEL_INPUT` / `SEL_SEND`）。抖音改版时，通常只需要改这几行。

## 常见问题

**双击没反应 / 一闪而过**
换个可写目录（桌面）。放在 `Program Files` 或只读的 OneDrive 目录会写不了配置。

**提示"会话列表没加载出来"**
登录态过期了。点「扫码登录」重新扫一次。

**杀软报毒**
PyInstaller 单文件打包的常见误报，加信任即可；也可以直接跑源码。

**抖音改版后失效**
选择器变了。改 `src/sender.py` 顶部的三个 `SEL_*` 常量。

**能不能多开 / 多账号**
不建议。程序有单实例锁，`dy_profile\` 也是按机器一份登录态。

**提示「没读到会话」/ 名单是空的**
点「刷新会话列表」重试；还不行说明页面没渲染完或登录态掉了，扫码重登。

**提示「已有另一个任务在跑」**
同一台机器只允许一个实例：检查任务管理器里是否还有 `抖音续火花.exe` 没退干净，关掉再开。

## 版本历史

见 [CHANGELOG.md](CHANGELOG.md)。当前版本 **2.5.23**。

## 许可证

[MIT](LICENSE)：可自由使用、修改、再分发，保留版权声明即可。

## English

**Douyin Spark Keeper** — a small Windows desktop tool that sends one message a day to a list of Douyin friends, keeping the daily "spark" streak alive.

- Drives your own Edge/Chrome through Playwright with a persistent profile — no third-party API, no server, no credential upload.
- Features: daily schedule, friend picker built from your chat list, message pool, once-per-person-per-day guarantee, retry with backoff, login-expiry alert, catch-up when the machine was off.
- A send only counts as successful after the new message id is re-read from the DOM.
- UI is Tkinter (Chinese). Build a single-file exe with `powershell -ExecutionPolicy Bypass -File .\build.ps1`.
- MIT licensed. Use it on your own account; keep the send interval humane.

## 声明

个人自用的小工具，只在你自己的电脑、你自己的账号上操作，不涉及任何第三方服务端。
请遵守抖音的用户协议；自动发送频率不要设得太激进。