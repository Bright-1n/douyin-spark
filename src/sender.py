# -*- coding: utf-8 -*-
"""抖音续火花 - 发送引擎

对外接口：
    load_config() / save_config(cfg)
    has_login() / check_alive(mode) / login(on_log, timeout_s)
    fetch_conversations(on_log, mode) / is_group(nick, cfg)
    send_batch(targets, message, cfg, on_log, on_progress, mode)
    check_today(names, on_log, mode)
    playwright_selftest()
    alert(title, text, timeout_ms)
    runlog(msg)
命令行：
    --list       列出会话
    --now        立即发送（用 config.json 的 target 和 message）
    --scheduled  定时任务入口
"""
import os
import sys
import re
import json
import time
import random
import sqlite3
import shutil
import tempfile
import threading
from datetime import date, datetime

if os.environ.get("DY_HOME"):
    # 调试用：从源码跑脚本时，用 DY_HOME 指向真正的程序目录（config/日志/profile 都在那儿）
    HERE = os.path.abspath(os.environ["DY_HOME"])
elif getattr(sys, "frozen", False):
    HERE = os.path.dirname(os.path.abspath(sys.executable))
else:
    HERE = os.path.dirname(os.path.abspath(__file__))

PROFILE = os.path.join(HERE, "dy_profile")
SHOT_DIR = os.path.join(HERE, "dy_shots")
CONFIG_PATH = os.path.join(HERE, "config.json")
LOCK_PATH = os.path.join(HERE, "_running.lock")
RUNLOG_PATH = os.path.join(HERE, "_run.log")

CHAT_URL = "https://www.douyin.com/chat"
HOME_URL = "https://www.douyin.com/"

SEL_CONV = '[class*="ConversationItemwrapper"]'
SEL_INPUT = 'div[contenteditable="true"][data-slate-editor="true"]'
SEL_SEND = "svg.e2e-send-msg-btn"

BASE_ARGS = [
    "--disable-blink-features=AutomationControlled",
    "--disable-features=IsolateOrigins,site-per-process,TranslateUI,OptimizationHints",
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-extensions",
    "--disable-component-update",
    "--disable-domain-reliability",
    "--disable-client-side-phishing-detection",
    "--disk-cache-size=52428800",
    "--media-cache-size=52428800",
    "--aggressive-cache-discard",
    "--disable-background-networking",
    "--disable-background-timer-throttling",
    "--disable-backgrounding-occluded-windows",
    "--disable-renderer-backgrounding",
    "--disable-popup-blocking",
    "--no-service-autorun",
    "--metrics-recording-only",
]

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0")

DEFAULT_CONFIG = {
    "targets": [],
    "message": "在吗",
    "auto": False,
    "time": "09:30",
    "freq_days": 1,
    "last_run": "",
    "last_sched": "",
    "last_manual": "",
    "last_progress": "",
    "sent_today": [],
    "sent_today_date": "",
    "self_name": "",
    "group_words": ["群", "聊天室", "家族", "公会", "粉丝团"],
    "skip_after_manual": True,   # 点过「立即续一次」之后，当天定时/补跑不再发
    "verify_mode": "off",        # 到点前核对什么：off / program / you / both（后两项可叠加）
    "send_log": [],              # 每发送成功一条记一笔 {d,n,id,t,ts}，核对「程序是否留过言」靠它
    "msg_spread": True,    # 每人各挑一句（False = 名单里所有人发同一句）
    "msg_hourly": False,   # 到点按当时钟点自动挑一句（勾上后不看文案池）
    "hour_msgs": {},       # 每个时段的文案，空就用内置那套
    "save_shot": False,
    "gap_min": 1,          # 两个人之间最少隔几秒
    "gap_max": 2,          # 最多隔几秒
    "retry_max": 6,        # 当天最多自动重试几次（之后每 30 分钟再试一次）
    "msg_pool": [],        # 文案池（每行一条）
    "msg_pool_on": False,  # 从文案池里随机挑一条
    "bg_enabled": False,   # 用户是否允许「开机自启 + 后台常驻」——默认不允许
}

# 聊天记录扫描：每条消息的 {时间, 是不是我发的, 正文}
JS_CONV_ITEM_ROWS = """
() => Array.from(document.querySelectorAll('[class*="ConversationItemwrapper"]')).map(el => {
  const lines = (el.innerText || "").split("\\n").map(s => s.trim()).filter(Boolean);
  if (!lines.length) return null;
  const nick = lines[0];
  let spark = "";
  for (let i = 1; i < lines.length; i++) {
    const v = lines[i].replace(/\\s/g, "");
    if (/^\\d{1,4}$/.test(v) || v.indexOf("重燃") >= 0) { spark = v; break; }
  }
  let tt = "";
  for (let i = lines.length - 1; i >= 1; i--) {
    const v = lines[i];
    if (/^\\d{1,2}:\\d{2}$/.test(v) || /^(刚刚|昨天|前天|星期[一二三四五六日天])/.test(v) ||
        /^\\d+\\s*(分钟|小时)前$/.test(v) || /^\\d{1,2}[\\/月]\\d{1,2}日?$/.test(v)) { tt = v; break; }
  }
  const rest = lines.filter(x => x !== nick && x !== spark && x !== tt).join(" ");
  return [nick, spark || "-", tt || "-", rest.slice(0, 80)].join("|");
}).filter(Boolean)
"""

JS_MSG_SCAN = """
(limit) => {
  const out = [];
  const all = Array.from(document.querySelectorAll('[data-message-server-id]'));
  // limit>0 只解析最近 limit 条；limit=0 全量（兜底复核用）
  const list = limit && limit > 0 ? all.slice(-limit) : all;
  list.forEach(el => {
    const tEl = el.querySelector('[class*="MessageBoxTimetimeLayout"]');
    const mine = !!el.querySelector('[class*="isFromMe"]');
    let body = "";
    const c = el.querySelector('[class*="MessageBoxContent"]');
    if (c) body = (c.innerText || "").replace(/\\n/g, " ").slice(0, 80);
    const id = el.getAttribute("data-message-server-id") || "";
    out.push({id: id, time: tEl ? tEl.innerText.trim() : "", mine: mine, text: body});
  });
  return out;
}
"""

# 会话列表：滚动容器 + 单个会话条目
JS_SCROLL_STEP = """
(step) => {
  let box = null;
  document.querySelectorAll('[class*="onversation"]').forEach(el => {
    if (el.scrollHeight > el.clientHeight + 40 && el.clientHeight > 200) {
      if (!box || el.clientHeight > box.clientHeight) box = el;
    }
  });
  if (!box) return -1;
  box.scrollTop = box.scrollTop + step;
  return box.scrollTop;
}
"""

JS_SCROLL_TOP = """
() => {
  let box = null;
  document.querySelectorAll('[class*="onversation"]').forEach(el => {
    if (el.scrollHeight > el.clientHeight + 40 && el.clientHeight > 200) {
      if (!box || el.clientHeight > box.clientHeight) box = el;
    }
  });
  if (!box) return -1;
  box.scrollTop = 0;
  return 0;
}
"""

JS_SCROLL_BOTTOM = """
() => {
  const boxes = [];
  document.querySelectorAll('div').forEach(el => {
    if (el.scrollHeight > el.clientHeight + 40 && el.clientHeight > 150) {
      const r = el.getBoundingClientRect();
      if (r.width > 380) boxes.push(el);
    }
  });
  boxes.forEach(el => { el.scrollTop = el.scrollHeight; });
  return boxes.length;
}
"""

JS_CONV_INDEX = """
() => Array.from(document.querySelectorAll('[class*="ConversationItemwrapper"]')).map((el, i) => {
  const t = (el.innerText || "").trim();
  return t ? {i: i, t: t} : null;
}).filter(Boolean)
"""

JS_MSG_SIG = """
() => {
  const box = document.querySelector('[class*="messageMessageList"]') || document.body;
  const n = box.querySelectorAll('[class*="messageContent"], [class*="messageBox"]').length;
  const last = box.lastElementChild ? (box.lastElementChild.innerText || "").slice(0, 60) : "";
  return n + "|" + last;
}
"""

JS_CONV_ROWS = """
() => {
  const out = [];
  const pickText = (el, sels) => {
    for (const s of sels) {
      let n = null;
      try { n = el.querySelector(s); } catch (e) { n = null; }
      if (n && n.innerText && n.innerText.trim()) return n.innerText.trim();
    }
    return "";
  };
  document.querySelectorAll('[class*="conversation"]').forEach(el => {
    const lines = (el.innerText || "").split("\\n").map(s => s.trim()).filter(Boolean);
    if (!lines.length) return;
    let nick = pickText(el, ['[class*="conversationName"]', '[class*="conversationTitle"]', '[class*="nickname"]']);
    if (!nick) nick = lines[0];
    // 火花天数：先找专门的角标元素，再退化到「单独一行的数字」
    let spark = pickText(el, ['[class*="spark" i]', '[class*="Spark"]', '[class*="fire" i]', '[class*="huohua" i]']);
    spark = (spark || "").replace(/\\s/g, "");
    if (!/^(\\d{1,4}|重燃中?)$/.test(spark)) {
      spark = "";
      for (let i = 1; i < lines.length; i++) {
        const v = lines[i].replace(/\\s/g, "");
        if (/^\\d{1,4}$/.test(v)) { spark = v; break; }
        if (v.indexOf("重燃") >= 0) { spark = "重燃中"; break; }
      }
    }
    let t = "";
    for (let i = lines.length - 1; i >= 1; i--) {
      const v = lines[i];
      if (/^\\d{1,2}:\\d{2}$/.test(v) || /^(刚刚|昨天|前天|星期[一二三四五六日天])/.test(v) ||
          /^\\d+\\s*(分钟|小时)前$/.test(v) || /^\\d{1,2}[\\/月]\\d{1,2}日?$/.test(v)) { t = v; break; }
    }
    const rest = lines.filter(x => x !== nick && x !== spark && x !== t).join(" ");
    out.push([nick, spark || "-", t || "-", rest.slice(0, 60)].join("|"));
  });
  return out;
}
"""


# ---------------------------------------------------------------- 版本信息
# 版本号与变更记录只有这一份，app.py 直接引用，避免两处不一致
VERSION = "2.7.4"
BUILD_DATE = "2026-12-20"
_BUILTIN_CHANGELOG = [
    ("2.6.3", "2026-12-11", "刷新会话列表不再为读不全的火花反复慢扫：101 个会话 22.5 秒 → 11 秒，读到的会话数不变"),
    ("2.6.2", "2026-12-11", "修发送后误判「输入框没清空」：抖音空输入框返回零宽空格，原判断恒为 False，每人白等 3 秒还会多按回车；CLI 补 --version"),
    ("2.6.1", "2026-12-11", "内嵌 node 驱动用 UPX 压缩（95MB→25MB），exe 57MB→44MB"),
    ("2.6.0", "2026-12-11", "加 --diag 自检；发送等待改条件轮询，逐人提速"),
    ("2.5.6", "2026-12-10", "会话列表最左加勾选列：点框就打勾，不用按 Ctrl；全选/清空一键"),
    ("2.5.5", "2026-12-10", "锁加心跳：卡死 4 分钟自动作废；「在忙」弹窗写明 pid/占用时长，可一键强制解锁"),
    ("2.5.4", "2026-12-10", "核对加兜底：老数据没有发送记录时，按「今天那句文案」在聊天里认，不再误报没发过"),
    ("2.5.3", "2026-12-10", "核对/发送不再弹结果窗：结论和清单直接写在过程窗最后，彩色分行"),
    ("2.5.2", "2026-12-10", "火花列区分「无火花 -」和「没读到」：以前把 - 当成读不到，满屏红字"),
    ("2.5.1", "2026-12-10", "火花再退一步解析：置顶群等把数字渲染到后面几段的，也能读到"),
    ("2.5.0", "2026-12-10", "会话列表改两列（昵称/火花分列，状态在最右）；刷新、核对、发送都有过程弹窗；状态条按 进行中/成功/失败 变色"),
    ("2.4.2", "2026-12-10", "「看程序是否留过言」「看你今天是否发过」改成可同时勾选（both），仍与「都不看」互斥"),
    ("2.4.1", "2026-12-10", "定时任务不再经 .bat（中文 exe 名在某些代码页下必然失败），改由 PowerShell 直接建任务指向 exe；开机补跑同步改 vbs"),
    ("2.4.0", "2026-12-10", "修火花状态不一致（读不到不再显示成没有）；定时任务放开「用电池不跑/错过不补」；设置→维护加「定时没发？点这里自查」"),
    ("2.1.5", "2026-12-10", "版本历史改成可滚动列表，全部版本都能翻；加「完整记录」按钮"),
    ("2.1.4", "2026-12-10", "设置里补上关于信息与底栏版本号"),
    ("2.1.3", "2026-12-10", "修「读到 99 个会话但列表空白」：会话行是字符串，旧代码按字典取值"),
    ("2.1.2", "2026-12-10", "设置窗口不再切字；窗口变大时页面跟着铺满，不再留大白边"),
    ("2.1.1", "2026-12-10", "主界面重组；设置窗口四页（发送/文案/稳定性/维护）；文案池；发送间隔可调；重试上限；日志轮转；版本号可见"),
    ("1.3.1", "2026-12-10", "日志加日期时间；设置里加「看日志」；程序内建立版本号体系"),
    ("1.2.1", "2026-12-09", "修「假成功」：只认新消息；失败阶梯重试；15 分钟看门狗；查今天发过没"),
    ("1.1.2", "2026-12-08", "后台守护进程；开机自启；开机补跑"),
    ("1.1.1", "2026-12-07", "初版：扫码登录、会话列表、名单管理、定时群发"),
]


def _read_changelog_md():
    """把 CHANGELOG.md 解析成 [(版本, 日期, 说明)]，两种写法都认：
       1) 表格行：| 2.2.4 | 2026-12-10 | 说明 |
       2) 小节标题：## 1.3.1 — 2026-12-10   （取该节第一条 - 开头的说明）
    以前设置里的历史是代码里写死的列表，发版忘了加一行就永远是旧的（2026-12-10 被用户抓到）。
    """
    cands = [os.path.join(HERE, "CHANGELOG.md"),
             os.path.join(os.path.dirname(HERE), "CHANGELOG.md")]
    # 打包成 exe 后 md 也在压缩包里（PyInstaller --add-data），优先读包内那份
    _mp = getattr(sys, "_MEIPASS", "")
    if _mp:
        cands.insert(0, os.path.join(_mp, "CHANGELOG.md"))
    raw = []
    for path in cands:
        try:
            with open(path, encoding="utf-8") as f:
                cur = None
                for line in f:
                    t = line.strip()
                    m = re.match(r"^##\s+(\d+\.\d+\.\d+)\s*[—\-–]\s*(\d{4}-\d{2}-\d{2})", t)
                    if m:
                        if cur:
                            raw.append(tuple(cur))
                        cur = [m.group(1), m.group(2), ""]
                        continue
                    if cur is not None and not cur[2] and t.startswith("- "):
                        cur[2] = t[2:].strip()
                        continue
                    if t.startswith("|"):
                        parts = [q.strip() for q in t.strip("|").split("|")]
                        if len(parts) >= 3 and re.match(r"^\d+\.\d+\.\d+$", parts[0]) \
                                and re.match(r"^\d{4}-\d{2}-\d{2}$", parts[1]):
                            raw.append((parts[0], parts[1], parts[2]))
                if cur:
                    raw.append(tuple(cur))
            if raw:
                break
        except Exception:
            raw = []
            continue
    seen, rows = set(), []
    for ver, day, text in raw:
        if ver in seen:
            continue
        seen.add(ver)
        rows.append((ver, day, text or ""))
    def _key(r):
        try:
            v = tuple(int(x) for x in r[0].split("."))
        except Exception:
            v = (0, 0, 0)
        return (r[1], v)
    rows.sort(key=_key, reverse=True)
    return rows


_md_rows = _read_changelog_md()
_merged = list(_md_rows)
_have = {r[0] for r in _merged}
for _r in _BUILTIN_CHANGELOG:      # md 里没写的旧版本用内置的兜底，避免历史断档
    if _r[0] not in _have:
        _merged.append(_r)


def _ver_key(r):
    try:
        v = tuple(int(x) for x in r[0].split("."))
    except Exception:
        v = (0, 0, 0)
    return (r[1], v)


_merged.sort(key=_ver_key, reverse=True)
CHANGELOG = _merged                # 界面直接用这个列表，最新在最上面

# ---------------------------------------------------------------- 基础工具

def runlog(msg):
    try:
        # 超过 3 MB 就把当前日志留一份成 _run.1.log，避免越滚越大
        try:
            if os.path.getsize(RUNLOG_PATH) > 3 * 1024 * 1024:
                old_log = os.path.join(os.path.dirname(RUNLOG_PATH), "_run.1.log")
                if os.path.exists(old_log):
                    os.remove(old_log)
                os.replace(RUNLOG_PATH, old_log)
        except Exception:
            pass
        # 每行都带日期，跨天也能分清
        with open(RUNLOG_PATH, "a", encoding="utf-8") as f:
            f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except Exception:
        pass


def log_banner(where=""):
    """每个进程启动都往日志里留一行版本信息——日志要能回答「当时跑的是哪个版本」"""
    try:
        runlog("==== 抖音续火花 v%s（%s）%s pid=%d ===="
               % (VERSION, BUILD_DATE, (" · " + where) if where else "", os.getpid()))
    except Exception:
        pass


def today_str():
    return date.today().isoformat()


def load_config():
    """读配置。主文件坏了（断电写了半截）就回退到 .tmp / .bak，别把 26 个名单当成空的"""
    cfg = dict(DEFAULT_CONFIG)
    for path in (CONFIG_PATH, CONFIG_PATH + ".tmp", CONFIG_PATH + ".bak"):
        try:
            with open(path, encoding="utf-8") as f:
                raw = json.load(f)
            if isinstance(raw, dict):
                if "skip_after_manual" not in raw and "skip_if_manual" in raw:
                    raw["skip_after_manual"] = bool(raw.get("skip_if_manual"))
                if "verify_mode" not in raw:      # 老版本只有 precheck 开关
                    raw["verify_mode"] = "you" if raw.get("precheck") else "off"
                cfg.update(raw)
            if path != CONFIG_PATH:
                runlog("config: %s 读不了，已从 %s 恢复" % (os.path.basename(CONFIG_PATH),
                                                          os.path.basename(path)))
            return cfg
        except Exception:
            continue
    return cfg


def save_config(cfg):
    """先写临时文件再原子替换：写到一半断电也不会把 config.json 弄坏
    （以前是直接覆盖写，断电/被杀可能留下半截 JSON，26 个名单全丢）"""
    tmp = CONFIG_PATH + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        # .bak 保存「最新一份好配置」：这样主文件哪天被写坏，回退拿到的就是最新名单，
        # 而不是上一次保存前的旧名单
        try:
            shutil.copyfile(tmp, CONFIG_PATH + ".bak")
        except Exception:
            pass
        os.replace(tmp, CONFIG_PATH)
        return True
    except Exception as e:
        runlog("save_config FAIL " + repr(e))
        try:
            os.remove(tmp)
        except Exception:
            pass
        return False


def _pid_alive(pid):
    """这个 pid 还活着吗（判断锁文件是不是崩溃遗留）"""
    try:
        import ctypes
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
        if h:
            ctypes.windll.kernel32.CloseHandle(h)
            return True
        return False
    except Exception:
        return True          # 查不出来就当它还活着，宁可多等也不抢


_HB = {"evt": None, "th": None}


def _hb_start():
    """拿到锁之后每 20 秒碰一下文件时间：卡死的任务 4 分钟没心跳就自动作废"""
    _hb_stop()
    evt = threading.Event()

    def _loop():
        while not evt.wait(20):
            try:
                os.utime(LOCK_PATH, None)
            except Exception:
                return
    th = threading.Thread(target=_loop, daemon=True)
    th.start()
    _HB["evt"], _HB["th"] = evt, th


def _hb_stop():
    try:
        if _HB.get("evt"):
            _HB["evt"].set()
    except Exception:
        pass
    _HB["evt"] = _HB["th"] = None


def lock_info():
    """现在谁占着锁：pid / 开始时间 / 已占用秒数 / 进程还在不在"""
    try:
        if not os.path.exists(LOCK_PATH):
            return None
        parts = (open(LOCK_PATH, encoding="utf-8").read().strip() or "").split()
        pid = int(parts[0]) if parts and parts[0].isdigit() else 0
        since = " ".join(parts[1:]) if len(parts) >= 3 else ""
        return {"pid": pid, "since": since,
                "age": int(time.time() - os.path.getmtime(LOCK_PATH)),
                "alive": bool(pid) and _pid_alive(pid)}
    except Exception:
        return None


def force_unlock():
    _hb_stop()
    release_lock()
    runlog("lock: 手动强制清除")


def acquire_lock(ttl_s=240):
    """4 分钟没有心跳就视为失效（持锁方每 20 秒 touch 一次）。O_EXCL 原子创建，只有一个能拿到"""
    me = "%d %s" % (os.getpid(), time.strftime("%Y-%m-%d %H:%M:%S"))
    for attempt in (0, 1):
        try:
            fd = os.open(LOCK_PATH, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            try:
                os.write(fd, me.encode("utf-8"))
            finally:
                os.close(fd)
            _hb_start()
            return True
        except FileExistsError:
            pass
        except Exception as e:
            runlog("lock: 创建失败 " + repr(e))
            return False
        # 已存在：过期或持有者已死就清掉再抢一次
        try:
            fresh = time.time() - os.path.getmtime(LOCK_PATH) < ttl_s
        except Exception:
            fresh = False
        _pid = None
        try:
            _pid = int(open(LOCK_PATH, encoding="utf-8").read().split()[0])
        except Exception:
            _pid = None
        if fresh and _pid and _pid_alive(_pid):
            return False
        runlog("lock: 旧锁无效（pid=%s fresh=%s），清理后重抢" % (_pid, fresh))
        try:
            os.remove(LOCK_PATH)
        except Exception:
            pass
    return False


def lock_held(ttl_s=240):
    """现在有没有别的进程在发送/核对（只读判断，不抢锁）"""
    try:
        if not os.path.exists(LOCK_PATH):
            return False
        if time.time() - os.path.getmtime(LOCK_PATH) >= ttl_s:
            return False
        try:
            _pid = int(open(LOCK_PATH, encoding="utf-8").read().split()[0])
        except Exception:
            return True
        return _pid_alive(_pid)
    except Exception:
        return False


def _lock_mine():
    """锁是不是本进程持有的（用于可重入：daemon 里 _do_scheduled 被 run_scheduled 包着时别重复抢）"""
    try:
        if not os.path.exists(LOCK_PATH):
            return False
        return int(open(LOCK_PATH, encoding="utf-8").read().split()[0]) == os.getpid()
    except Exception:
        return False


def release_lock():
    _hb_stop()
    try:
        os.remove(LOCK_PATH)
    except Exception:
        pass


MSG_HEAD = [
    "大肥鱼路过", "路过", "冒个泡", "打个卡", "来啦", "今日份的", "悄悄路过",
    "巡山路过", "探个头", "报个到", "闪现", "上线了", "打卡下班", "午休时间",
    "摸鱼中", "路过一下", "打扰一下", "嗨", "嘿", "哟", "滴", "叮", "冒头",
    "现身", "溜达过来", "串个门", "到访", "例行公事", "按时打卡", "如约而至",
    "准时出现", "又来了", "查岗", "巡视", "探班", "凑个热闹", "刷个存在",
    "露个脸", "来看看", "飘过", "蹲一下", "转一圈", "走一个", "晃一下",
]
MSG_MID = [
    "续个火花", "续一下火花", "把火苗续上", "火花别灭", "保持点亮", "续个小火苗",
    "火花续一续", "把火花接着点", "火苗续上", "点亮一下", "加个火", "续上续上",
    "别让火灭了", "火花补一下", "续个火苗", "火花加把火", "火苗不灭", "保个火",
    "续一下火", "火花续航", "火花电量补充", "给火花加柴", "火苗保温", "火花不断",
    "把火续住", "火苗别熄", "续个火", "火光别暗",
]
MSG_TAIL = [
    "～", "！", "。", "", "🔥", "✌️", "😄", "🙂", "✨", "😉", "~", "…", "哈", "呀",
]
MSG_WHOLE = [
    "在吗，火花续一下", "今天的火花还没续", "火苗要灭了，续一下", "路过，顺便续个火花",
    "火花不能断，来续一下", "续火花时间到", "打卡：火花续上", "今日火花已续",
    "来续个火花，别断了", "火花还有一口气，续上", "特意来续火花", "例行续火花",
    "顺便问一句，火花还在吗", "火苗快熄了，救一下", "一天一次，火花续上",
    "续火花，走过路过不要错过", "火花续上了，安心了", "别忘了火花",
    "火花：我还能抢救一下", "来，续个火花", "火花降温了，加点柴",
    "日常续火花", "火花打卡", "今天也没让火花灭", "火花续一下，不打扰",
    "续个火花，继续潜水", "火花值班中", "火花别熄灭，我来了",
    "顺手续个火花", "火花在吗？我在", "来续火了", "火花补给", "火花：续",
    "火花急救", "续火小分队", "火花保养", "火花续命", "今天也要亮着",
    "火苗续上，溜了", "续完就跑", "火花续完，收工", "火花不断，友谊不散",
    "又来续火了，别嫌烦", "火花有点凉，我给它加点温", "火花还在，人也在",
    "续火花这事我熟",
]
# 按时段挑一句，比纯随机更像真人（同一个人不会天天早上说同一句）
MSG_BY_HOUR = {
    "早": [
        "早上好，火花续一下", "早，火苗还在吧", "清晨打卡，火花续上",
        "早安，顺便续个火花", "起床第一件事，续火花", "刚醒，先来续个火花",
        "早起的鸟儿续火花", "刷牙前先把火花续了", "早上这口热气，给火花",
        "天刚亮，火花先续上", "早饭还没吃，火花先续", "新的一天，从续火花开始",
    ],
    "上午": [
        "上午好，火花续一下", "上午的功夫，火花补个亮", "开电脑第一件事，续火花",
        "上午打卡，火苗续上", "忙里偷闲，续个火花", "上午过一半，火花还在吗",
        "上午茶时间，续个火花", "上午风大，火花别灭", "上午溜达一圈，顺手续火花",
        "上午的班，火花陪着", "上午冒个泡，火花续住", "上午也得看一眼火花",
    ],
    "午": [
        "中午好，火花续一下", "午饭时间，顺手续个火花", "午休打卡，火苗续上",
        "中午冒个泡，火花别灭", "吃完接着续火花", "午饭后一口水，续个火花",
        "中午太阳好，火花也晒晒", "中午歇会儿，火花续上", "饭点了，火花先续",
        "中午正好路过，续个火花", "午休前，把火花办了", "中午的困，火花的火",
    ],
    "下午": [
        "下午好，火花续一下", "下午的班，火花也续上", "下午茶时间，续个火花",
        "下午了，火花还亮着吗", "下午打卡，火苗补一下", "下午犯困，续个火花提神",
        "下午三点的火花", "下午溜达，顺手续个火花", "下午的光，分给火花一点",
        "下午过半，火花别断", "下午续火花，安静如常", "下午这杯茶，敬火花",
    ],
    "晚": [
        "晚上好，火花续一下", "下班了，火花续上", "晚上打卡，火苗续住",
        "晚饭后例行续火花", "天黑了，火花别灭", "晚上闲着，续个火花",
        "晚上溜一圈，火花续上", "晚上这盏灯，给火花", "吃完饭想起火花",
        "晚上好，火苗今天还行吧", "夜深之前，先把火花续了", "晚上续火花，一天收尾",
    ],
    "深夜": [
        "这么晚还没睡，火花续一下", "深夜打卡，火花续上", "夜猫子来续火花了",
        "半夜了，顺手续个火花", "睡不着，来续个火花", "零点前后，火花别断",
        "深夜续火花，安静点", "这么晚还亮着，火花也是", "夜里路过，续个火花",
        "深夜的火花，看着挺暖", "夜班续火花", "熬夜的人，火花也熬",
    ],
}


def _hour_key(ts=None):
    _h = time.localtime(ts).tm_hour
    if 5 <= _h < 8:
        return "早"
    if 8 <= _h < 11:
        return "上午"
    if 11 <= _h < 14:
        return "午"
    if 14 <= _h < 18:
        return "下午"
    if 18 <= _h < 23:
        return "晚"
    return "深夜"


def msg_variety():
    """文案库能拼出多少种（界面上显示这个数，比说"很多"直观）"""
    return (len(MSG_HEAD) * len(MSG_MID) * len(MSG_TAIL)
            + len(MSG_WHOLE) + sum(len(v) for v in MSG_BY_HOUR.values()))


def random_message(rng=None):
    """随机文案：只从整句库和三段拼里出，跟钟点无关（分时段走 hourly_message）"""
    r = rng or random
    if r.random() < 0.6:
        return r.choice(MSG_WHOLE)
    # 分隔一律用逗号：空格拼出来像命令（「查岗 续个火」），逗号读着顺
    return r.choice(MSG_HEAD) + "，" + r.choice(MSG_MID) + r.choice(MSG_TAIL)


HOUR_KEYS = ["早", "上午", "午", "下午", "晚", "深夜"]


_RECENT_MSG = []          # 最近用过的句子，避免连着两个人收到同一句
_RECENT_CAP = 6


def _pick_no_repeat(pool, cap=None):
    """从池子里挑一条，尽量避开最近用过的；池子比 cap 小就整池轮"""
    pool = [str(x).strip() for x in (pool or []) if str(x).strip()]
    if not pool:
        return ""
    cap = cap or _RECENT_CAP
    used = _RECENT_MSG[-cap:]
    left = [x for x in pool if x not in used] or pool
    m = random.choice(left)
    _RECENT_MSG.append(m)
    if len(_RECENT_MSG) > 200:
        del _RECENT_MSG[:100]
    return m


def hour_pool(cfg, key):
    """某个时段的文案池：优先用用户编辑过的，没配就用内置那 12 句"""
    m = (cfg.get("hour_msgs") or {}).get(key) or []
    m = [str(x).strip() for x in m if str(x).strip()]
    return m or MSG_BY_HOUR.get(key) or []


def hourly_message(ts=None, cfg=None, rng=None):
    """分时段文案：按当前钟点从那一段里抽一句，和随机文案互不干扰"""
    if rng is not None:
        return rng.choice(hour_pool(cfg or {}, _hour_key(ts)))
    return _pick_no_repeat(hour_pool(cfg or {}, _hour_key(ts)))


def pick_message(cfg):
    """定时发送用哪句话：分时段开关优先，其次文案池，最后主文案"""
    if cfg.get("msg_hourly"):
        return hourly_message(cfg=cfg)
    pool = [str(m).strip() for m in (cfg.get("msg_pool") or []) if str(m).strip()]
    if cfg.get("msg_pool_on") and pool:
        return _pick_no_repeat(pool)
    return (cfg.get("message") or "在吗").strip() or "在吗"


def is_group(nick, cfg=None):
    cfg = cfg or load_config()
    for w in cfg.get("group_words", []):
        if w and w in nick:
            return True
    return False


# ---------------------------------------------------------------- 浏览器

def _block_heavy(ctx):
    """拦掉图片/媒体/字体。文字、布局、接口全都保留，判定逻辑不受影响。"""
    try:
        ctx.route(
            "**/*",
            lambda r: r.abort()
            if r.request.resource_type in ("image", "media", "font")
            else r.continue_(),
        )
    except Exception:
        pass


def _make_context(p, mode="hidden"):
    """mode: hidden=新无头 / visible=可见 / offscreen=屏幕外可见"""
    args = list(BASE_ARGS)
    if mode == "hidden":
        args.append("--headless=new")
    elif mode == "offscreen":
        args.append("--window-position=-2400,-2400")
    os.makedirs(PROFILE, exist_ok=True)
    # Edge 用 --user-data-dir 时同一个 profile 只能被一个实例占用，
    # 上一个浏览器还没退干净就开新的，Chromium 会直接 exitCode=21 退出。
    # 这不是死局：等一两秒就腾出来了，所以要重试，而不是一次失败就报错。
    last_err = None
    ctx = None
    for _attempt in range(4):
        try:
            ctx = p.chromium.launch_persistent_context(
                PROFILE,
                channel="msedge",
                headless=False,
                args=args,
                ignore_default_args=["--enable-automation"],
                user_agent=UA,
                locale="zh-CN",
                viewport={"width": 1400, "height": 900},
                accept_downloads=False,
            )
            break
        except Exception as e:
            last_err = e
            _m = str(e)
            if ("exitCode=21" in _m or "ProcessSingleton" in _m
                    or "already in use" in _m or "Target page, context or browser has been closed" in _m):
                runlog("context busy（第 %d 次），等 2 秒再开" % (_attempt + 1))
                time.sleep(2)
                continue
            raise
    if ctx is None:
        raise RuntimeError("浏览器打不开：抖音的浏览器数据正被另一个窗口占着。"
                           "先关掉正在运行的抖音续火花窗口（右下角托盘/任务管理器），等 3 秒再试。原始错误：%r"
                           % (last_err,))
    _block_heavy(ctx)
    try:
        ctx.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
            Object.defineProperty(navigator, 'languages', {get: () => ['zh-CN','zh']});
            Object.defineProperty(navigator, 'plugins', {get: () => [1,2,3,4,5]});
            window.chrome = {runtime: {}};
        """)
    except Exception:
        pass
    return ctx


def _wait_conv_list(page, timeout_s=25):
    try:
        page.wait_for_selector(SEL_CONV, timeout=min(timeout_s, 20) * 1000 // 2)
    except Exception:
        pass
    end = time.time() + timeout_s
    while time.time() < end:
        try:
            if len(page.query_selector_all(SEL_CONV)) >= 1:
                # 列表在懒加载：只等到「连续两次行数一致」，不在固定时长上耗
                prev_n = -1
                for _ in range(6):
                    n_rows = len(page.query_selector_all(SEL_CONV))
                    if n_rows == prev_n and n_rows >= 1:
                        break
                    prev_n = n_rows
                    page.wait_for_timeout(120)
                return True
        except Exception:
            pass
        page.wait_for_timeout(800)
    return False


def _scan_visible(page, seen, out):
    try:
        rows = page.evaluate(JS_CONV_ROWS) or []
    except Exception:
        return
    for raw in rows:
        nick = _clean_nick(raw)
        if not nick or nick in seen:
            continue
        seen.add(nick)
        out.append(raw)


def _clean_nick(raw):
    """从 "某某 | 141 | 25分钟前 | [内容]" 里取昵称"""
    if not raw:
        return ""
    first = re.split(r"[|\n]", raw)[0].strip()
    if not first:
        return ""
    if re.match(r"^\d{1,2}[/月]\d{1,2}日?$", first):
        return ""
    if re.match(r"^\d{1,2}:\d{2}$", first):
        return ""
    for bad in ("陌生人消息", "请输入文本", "暂不支持该消息类型"):
        if first == bad:
            return ""
    return first


def _row_has_spark(raw):
    p = [x.strip() for x in (raw or "").split("|")]
    return len(p) > 1 and (bool(re.match(r"^\d{1,4}$", p[1])) or "重燃" in p[1])


def _merge_by_nick(base, extra):
    """同名行取火花信息更全的那份，顺序按 base → extra"""
    best = {}
    for r in base:
        n = _clean_nick(r)
        if n:
            best[n] = r
    for r in extra:
        n = _clean_nick(r)
        if not n:
            continue
        if (n not in best) or (not _row_has_spark(best[n]) and _row_has_spark(r)):
            best[n] = r
    seen, out = set(), []
    for r in base + extra:
        n = _clean_nick(r)
        if n and n not in seen:
            seen.add(n)
            out.append(best.get(n, r))
    return out


def _list_pass(page, max_steps=400, wait=210):
    seen, out = set(), []
    try:
        page.evaluate(JS_SCROLL_TOP)
    except Exception:
        pass
    page.wait_for_timeout(int(wait * 0.7))
    _scan_visible(page, seen, out)
    prev, same = -1, 0
    for _ in range(max_steps):
        try:
            pos = page.evaluate(JS_SCROLL_STEP, 700)
        except Exception:
            break
        page.wait_for_timeout(wait)
        _scan_visible(page, seen, out)
        if pos == prev:
            same += 1
            if same >= 2:
                break
            page.wait_for_timeout(int(wait * 0.8))
            _scan_visible(page, seen, out)
        else:
            same = 0
        prev = pos
    try:
        page.evaluate(JS_SCROLL_TOP)
        page.wait_for_timeout(int(wait * 0.6))
        _scan_visible(page, seen, out)
    except Exception:
        pass
    return out


def _list_conversations(page, max_steps=400, precise=False):
    """扫一遍会话列表。

    以前不管什么情况都按 210ms/屏 扫完、发现火花读不全再按 450ms/屏 重扫一遍，
    101 个会话要 22 秒。刷新列表时火花只是装饰，慢在这上面不值：
    默认只扫一遍（170ms/屏），只有「会话数明显不对」（<30 个）才重扫；
    要精确火花时传 precise=True（核对/发送前的场景）。
    """
    out = _list_pass(page, max_steps, wait=210)
    bad = [r for r in out if not _row_has_spark(r)]
    # 数量明显不对 = 扫漏了（页面还没渲染完就滚过去了），必须补扫；
    # 火花读不全只是显示问题，默认不值得为它多花 10 秒
    tries = 0
    while out and len(out) < 60 and tries < 2:
        tries += 1
        runlog("会话列表只扫到 %d 个，补扫第 %d 次" % (len(out), tries))
        try:
            page.wait_for_timeout(700)
            out2 = _list_pass(page, max_steps, wait=380)
            out = _merge_by_nick(out, out2)
            runlog("补扫后：%d 个会话" % len(out))
        except Exception as e:
            runlog("补扫失败：%r" % (e,))
            break
    bad = [r for r in out if not _row_has_spark(r)]
    if precise and out and bad:
        try:
            out2 = _list_pass(page, max_steps, wait=380)
            out = _merge_by_nick(out, out2)
        except Exception as e:
            runlog("精确重扫失败：%r" % (e,))
    return out


def _find_conv_in_view(page, name):
    """在当前渲染出来的行里找目标，返回 (locator, len) 或 (None, 0)。不滚动。"""
    try:
        rows = page.evaluate(JS_CONV_INDEX) or []
        loc = page.locator(SEL_CONV)
    except Exception:
        return None, 0
    best, best_len = None, 10 ** 6
    for r in rows:
        txt = (r.get("t") or "").strip()
        if txt and _clean_nick(txt) == name and len(txt) < best_len:
            best, best_len = loc.nth(r.get("i", 0)), len(txt)
    return best, best_len


def _click_conv(page, best):
    """点开一个会话；返回 True 表示右侧确实切过去了。"""
    try:
        before_sig = _msg_sig(page)
        best.click()
        page.wait_for_selector(SEL_INPUT, timeout=8000)
        moved = _wait_until(page, lambda: _msg_sig(page) != before_sig, 900, 100)
        if not moved:
            try:
                best.click()
            except Exception:
                pass
            moved = _wait_until(page, lambda: _msg_sig(page) != before_sig, 1400, 100)
        return bool(moved)
    except Exception:
        return False


def _pick_conversation(page, name, rewind=True):
    """找并点开一个会话。

    顺序：先看当前视口（便宜，命中就省掉回顶+逐屏滚）→ 再回顶逐屏找。
    每屏只用一次 evaluate 批量取行文本；点开后只比签名，变了立刻走。
    """
    best, _ = _find_conv_in_view(page, name)
    if best is not None and _click_conv(page, best):
        return True

    try:
        page.evaluate(JS_SCROLL_TOP)
        page.wait_for_timeout(90)
    except Exception:
        pass
    for _ in range(400):          # 滚到底就 break，400 只是安全上限
        best, _ = _find_conv_in_view(page, name)
        if best is not None and _click_conv(page, best):
            return True
        try:
            page.evaluate(JS_SCROLL_STEP, 700)
        except Exception:
            break
        page.wait_for_timeout(190)
    return False


def _type(page, text):
    """逐字输入，模拟真人"""
    for ch in text:
        page.keyboard.type(ch)
        d = random.randint(22, 65)
        if random.random() < 0.08:
            d += random.randint(60, 150)
        page.wait_for_timeout(d)


def _msg_scan(page, limit=60):
    """读当前会话的消息列表 [{id,time,mine,text}]
    limit>0 只读最近 limit 条（快）；limit=0 全量（慢，复核用）。"""
    try:
        return page.evaluate(JS_MSG_SCAN, limit) or []
    except Exception:
        try:
            return page.evaluate(JS_MSG_SCAN, 0) or []
        except Exception:
            return []


def _msg_sig(page):
    """只判断「对话区变没变」，比解析全部消息便宜得多"""
    try:
        return page.evaluate(JS_MSG_SIG) or ""
    except Exception:
        return ""


def _msg_ids(page):
    return [m.get("id") for m in _msg_scan(page) if m.get("id")]


def _scroll_chat_bottom(page, wait_ms=800):
    """把右侧聊天面板滚到底，让「最新的消息」真的渲染出来再读"""
    try:
        page.evaluate(JS_SCROLL_BOTTOM)
        page.wait_for_timeout(wait_ms)
        return True
    except Exception:
        return False


def _wait_until(page, fn, timeout_ms=1500, interval=120):
    """条件轮询：条件一满足就走，比固定 sleep 快，且不会少等。
    用 page.wait_for_timeout 而不是 time.sleep，避免打断 Playwright 的事件处理。"""
    end = time.time() + timeout_ms / 1000.0
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:
            pass
        try:
            page.wait_for_timeout(interval)
        except Exception:
            break
    try:
        return bool(fn())
    except Exception:
        return False


def _editor_empty(page):
    """编辑器空的时候 inner_text() 返回的是零宽空格 '\u200b'，不是空串。
    之前用 .strip() 判断，永远为 False —— 导致每次发送都白等 3 秒并多按一次 Enter。"""
    try:
        t = page.locator(SEL_INPUT).last.inner_text() or ""
        return not re.sub(r"[\u200b\u200c\u200d\ufeff]", "", t).strip()
    except Exception:
        return False


def _time_is_recent(t, minutes=3):
    """发送校验专用：只认「刚刚 / N分钟前(N<=minutes) / HH:MM 在几分钟内」"""
    t = (t or "").strip()
    if not t:
        return False
    if t in ("刚刚", "刚才") or "秒前" in t:
        return True
    m = re.match(r"^(\d+)\s*分钟前$", t)
    if m:
        return int(m.group(1)) <= minutes
    m = re.match(r"^(\d{1,2}):(\d{2})$", t)
    if m:
        now = datetime.now()
        cur = now.hour * 60 + now.minute
        val = int(m.group(1)) * 60 + int(m.group(2))
        diff = cur - val
        if diff < 0:
            diff += 1440
        return 0 <= diff <= minutes
    return False


def _send_one(page, text):
    """输入并发送。返回 True 只代表输入框被清空，真正的确认交给 _verify_sent"""
    try:
        page.locator(SEL_INPUT).last.click()
        page.wait_for_timeout(random.randint(120, 260))
        page.keyboard.press("Control+A")
        page.keyboard.press("Backspace")
        page.wait_for_timeout(90)
    except Exception:
        pass
    _type(page, text)
    page.wait_for_timeout(random.randint(180, 380))
    btn = page.locator(SEL_SEND)
    if btn.count() > 0:
        try:
            btn.last.click()
        except Exception:
            page.keyboard.press("Enter")
    else:
        page.keyboard.press("Enter")
    if _wait_until(page, lambda: _editor_empty(page), 1500, 100):
        return True
    try:
        page.keyboard.press("Enter")
    except Exception:
        pass
    return _wait_until(page, lambda: _editor_empty(page), 1500, 100)


def _verify_sent(page, text, before_ids=None, tries=12):
    """只认「发送之后新出现的、我自己发的、内容对得上」的那条消息。

    旧实现是「今天有一条我发的同文案就算成功」—— 可这条文案天天发，
    于是上一个人/昨天那条被当成这一次，日志写「已发送」，对方其实没收到。
    """
    want = (text or "").strip()
    if not want:
        return False
    before = set(before_ids or [])
    for _ in range(tries):
        msgs = _msg_scan(page)
        if any(m.get("id") for m in msgs):
            for m in reversed(msgs):
                mid = m.get("id") or ""
                if not mid or mid in before:
                    continue
                if not m.get("mine"):
                    continue
                body = (m.get("text") or "").strip()
                if want in body or body in want:
                    # before 为空（进去时没读到历史）时，必须同时是刚刚发的，否则不算
                    if before or _time_is_recent(m.get("time")):
                        return True
        else:
            for m in reversed(msgs):
                if not m.get("mine"):
                    continue
                body = (m.get("text") or "").strip()
                if body == want and _time_is_recent(m.get("time")):
                    return True
        page.wait_for_timeout(300)
    return False


def time_is_today(t):
    """今天：刚刚 / N分钟前 / N小时前 / HH:MM；昨天：昨天 HH:MM；更早：MM/DD"""
    t = (t or "").strip()
    if not t:
        return False
    if "昨天" in t or "前天" in t or "/" in t or "年" in t:
        return False
    if t == "刚刚" or "分钟前" in t or "小时前" in t or "秒前" in t:
        return True
    return bool(re.match(r"^\d{1,2}:\d{2}$", t))


# ---------------------------------------------------------------- 对外功能

def fetch_conversations(on_log=None, mode="hidden", precise=False):
    """返回 ["昵称 | 火花 | 时间 | 摘要", ...]，已剔除自己和群里的系统行"""
    say = on_log or (lambda m: None)
    from playwright.sync_api import sync_playwright
    cfg = load_config()
    me = cfg.get("self_name") or ""
    with sync_playwright() as p:
        ctx = _make_context(p, mode)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.goto(CHAT_URL, wait_until="commit", timeout=45000)
            if not _wait_conv_list(page):
                raise RuntimeError("会话列表没加载出来，登录态可能失效")
            rows = _list_conversations(page, precise=precise)
            out = []
            for r in rows:
                nick = _clean_nick(r)
                if not nick:
                    continue
                if me and nick == me:
                    continue
                out.append(r)
            say("读到 %d 个会话" % len(out))
            return out
        finally:
            try:
                ctx.close()
            except Exception:
                pass


def send_batch(targets, message, cfg=None,
               on_log=None, on_progress=None, mode="hidden",
               msg_picker=None):
    """逐个发送。返回 [(昵称, 成功?, 说明)]"""
    from playwright.sync_api import sync_playwright
    cfg = cfg or load_config()
    say = on_log or (lambda m: None)
    prog = on_progress or (lambda d, t, n: None)
    results = []
    try:
        gap_min = max(1, int(cfg.get("gap_min") or 1))
    except Exception:
        gap_min = 1
    try:
        gap_max = max(gap_min, int(cfg.get("gap_max") or 2))
    except Exception:
        gap_max = max(gap_min, 2)
    if not targets:
        say("没有目标，跳过")
        return results

    with sync_playwright() as p:
        ctx = _make_context(p, mode)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.goto(CHAT_URL, wait_until="commit", timeout=45000)
            if not _wait_conv_list(page):
                raise RuntimeError("会话列表没加载出来，登录态可能失效")

            total = len(targets)
            for idx, name in enumerate(targets, 1):
                try:
                    if not _pick_conversation(page, name):
                        say("[%d/%d] 找不到会话: %s" % (idx, total, name))
                        results.append((name, False, "找不到会话"))
                        prog(idx, total, name)
                        continue
                    _m = (msg_picker() if msg_picker else message) or message
                    before_ids = set(_msg_ids(page))
                    _send_one(page, _m)
                    ok = _verify_sent(page, _m, before_ids=before_ids)
                    new_ids = []
                    if ok:
                        try:
                            new_ids = [i for i in _msg_ids(page) if i and i not in before_ids]
                        except Exception:
                            new_ids = []
                    say("[%d/%d] %s -> %s" % (idx, total,
                                              "已发送" if ok else "没发出去", name))
                    if not ok:
                        runlog("send FAIL %d/%d %s 聊天记录里没有这次的新消息"
                               % (idx, total, name))
                    results.append((name, ok, "" if ok else "未确认发出"))
                    if ok:
                        try:
                            _c = load_config()
                            _t = today_str()
                            if _c.get("sent_today_date") != _t:
                                _c["sent_today"] = []
                                _c["sent_today_date"] = _t
                            if name not in _c["sent_today"]:
                                _c["sent_today"].append(name)
                            _c["last_sched"] = _t
                            _c["last_run"] = _t
                            _c["last_progress"] = "%s %d/%d %s" % (
                                time.strftime("%Y-%m-%d %H:%M"), idx, total, name)
                            _log_send(_c, name, (new_ids[-1] if new_ids else ""), _m)
                            _c["last_msg_today"] = _m
                            _c["last_msg_date"] = today_str()
                            save_config(_c)
                            runlog("progress %d/%d %s" % (idx, total, name))
                        except Exception as _e:
                            runlog("progress save FAIL " + repr(_e))
                except Exception as e:
                    say("[%d/%d] 出错 %s: %r" % (idx, total, name, e)[:160])
                    results.append((name, False, repr(e)[:80]))
                prog(idx, total, name)
                if idx < total:
                    page.wait_for_timeout(random.randint(gap_min * 1000, gap_max * 1000))

            # 只在「有人没发出去」时才截图（留证据给排查用）；全成功就不截，
            # 免得聊天内容被无意义地存到磁盘上。想每次都留图就把 config 的 save_shot 设 true。
            bad = [r for r in results if not r[1]]
            if bad or bool(cfg.get("save_shot")):
                try:
                    os.makedirs(SHOT_DIR, exist_ok=True)
                    page.screenshot(path=os.path.join(SHOT_DIR, "last_run.png"))
                    if bad:
                        runlog("出错截图已存 dy_shots\\last_run.png（%d 人没发出去）" % len(bad))
                except Exception:
                    pass
        finally:
            try:
                ctx.close()
            except Exception:
                pass
    return results


def check_today(names, on_log=None, mode="hidden"):
    """逐个打开会话，数今天自己发了几条。返回 {昵称: 条数}"""
    say = on_log or (lambda m: None)
    from playwright.sync_api import sync_playwright
    got = {}
    if not names:
        return got
    with sync_playwright() as p:
        ctx = _make_context(p, mode)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.goto(CHAT_URL, wait_until="commit", timeout=45000)
            if not _wait_conv_list(page):
                raise RuntimeError("会话列表没加载出来，登录态可能失效")
            total = len(names)
            for i, name in enumerate(names, 1):
                cnt = -1          # -1 = 没打开这个会话，状态未知（绝不当成「没发过」或「已发」）
                try:
                    if _pick_conversation(page, name):
                        _prev = _msg_sig(page)
                        _wait_until(page, lambda: _msg_sig(page) != _prev, 800, 100)
                        msgs = _msg_scan(page, 60)
                        # 60 条里最旧的那条如果还是「今天」，说明今天的话被截掉了，全量重读
                        if msgs and time_is_today(msgs[0].get("time")):
                            msgs = _msg_scan(page, 0)
                        cnt = sum(1 for m in msgs
                                  if m.get("mine") and time_is_today(m.get("time")))
                        say("%s：今天已发 %d 条" % (name, cnt))
                    else:
                        say("%s：没找到这个会话，状态未知" % name)
                except Exception as e:
                    say("%s：读不到（%s）" % (name, str(e)[:80]))
                    runlog("check_today ERR %s %r" % (name, e))
                got[name] = cnt
                runlog("check_today %d/%d %s=%d" % (i, total, name, cnt))
        finally:
            try:
                ctx.close()
            except Exception:
                pass
    return got


def has_login():
    """快速判断：dy_profile 里有没有抖音的登录 cookie"""
    cands = [
        os.path.join(PROFILE, "Default", "Network", "Cookies"),
        os.path.join(PROFILE, "Default", "Cookies"),
        os.path.join(PROFILE, "Network", "Cookies"),
    ]
    src = next((c for c in cands if os.path.exists(c)), None)
    if not src:
        return False
    tmp = None
    try:
        fd, tmp = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        shutil.copy2(src, tmp)
        con = sqlite3.connect(tmp)
        cur = con.execute(
            "select count(*) from cookies where host_key like '%douyin%' "
            "and name in ('sessionid','sessionid_ss','sid_tt')")
        n = cur.fetchone()[0]
        con.close()
        return n > 0
    except Exception:
        return False
    finally:
        if tmp:
            try:
                os.remove(tmp)
            except Exception:
                pass


def check_alive(mode="hidden"):
    """真开一次聊天页，确认登录还有效。返回 (bool, 说明)"""
    from playwright.sync_api import sync_playwright
    try:
        with sync_playwright() as p:
            ctx = _make_context(p, mode)
            try:
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
                page.goto(CHAT_URL, wait_until="commit", timeout=45000)
                url = (page.url or "").lower()
                if "login" in url or "passport" in url:
                    return False, "被跳到登录页"
                if not _wait_conv_list(page, timeout_s=25):
                    n = len(page.query_selector_all(SEL_CONV))
                    return False, "会话列表没加载出来（%d 个）" % n
                n = len(page.query_selector_all(SEL_CONV))
                return True, "登录有效（%d 个会话可见）" % n
            finally:
                try:
                    ctx.close()
                except Exception:
                    pass
    except Exception as e:
        runlog("check_alive FAIL " + repr(e))
        _m = str(e)
        if "exitCode=21" in _m or "ProcessSingleton" in _m or "浏览器打不开" in _m:
            return None, "浏览器被另一个窗口占着，这次没检测（不影响后台发送）"
        return False, "检测失败：%s" % e


def login(on_log=None, timeout_s=300):
    """弹出可见窗口扫码登录，成功后自动关闭"""
    say = on_log or (lambda m: None)
    runlog("login() called")
    if not acquire_lock():
        runlog("login aborted: lock held")
        say("后台正在跑发送任务（一般 3-4 分钟），等它跑完再扫码")
        return False
    try:
        from playwright.sync_api import sync_playwright
        runlog("playwright import ok")
        with sync_playwright() as p:
            runlog("start ok")
            try:
                ctx = _make_context(p, "visible")
            except Exception as e:
                runlog("context FAIL " + repr(e))
                say("打不开浏览器窗口：%s" % e)
                return False
            runlog("context ok")
            try:
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
                page.goto(HOME_URL, wait_until="domcontentloaded", timeout=45000)
                runlog("goto ok")
                say("窗口已打开，请扫码登录")
                deadline = time.time() + timeout_s
                while time.time() < deadline:
                    page.wait_for_timeout(1500)
                    try:
                        names = {c["name"] for c in ctx.cookies()}
                        if names & {"sessionid", "sessionid_ss", "sid_tt"}:
                            page.wait_for_timeout(2000)
                            runlog("login success")
                            say("登录成功")
                            return True
                    except Exception:
                        pass
                say("超时，没检测到登录")
                return False
            finally:
                try:
                    ctx.close()
                except Exception:
                    pass
    except Exception as e:
        import traceback
        runlog("login FAIL " + repr(e))
        runlog(traceback.format_exc())
        say("打不开浏览器窗口：%s" % e)
        return False
    finally:
        release_lock()


def playwright_selftest():
    """打包环境自检：能不能 import / 起浏览器 / 打开页面"""
    runlog("selftest frozen=%s" % getattr(sys, "frozen", False))
    runlog("selftest HERE=%s" % HERE)
    try:
        from playwright.sync_api import sync_playwright
        runlog("playwright import ok")
    except Exception as e:
        runlog("playwright import FAIL " + repr(e))
        return False
    try:
        with sync_playwright() as p:
            runlog("start ok")
            b = p.chromium.launch(channel="msedge", headless=True, args=BASE_ARGS)
            runlog("launch ok")
            pg = b.new_page()
            pg.goto(HOME_URL, timeout=30000)
            runlog("goto ok title=%s" % (pg.title() or "")[:40])
            b.close()
        runlog("done ok=True")
        return True
    except Exception as e:
        import traceback
        runlog("selftest FAIL " + repr(e))
        runlog(traceback.format_exc())
        return False


def alert(title, text, timeout_ms=0):
    """置顶提醒窗口，等人点「知道了」才关"""
    try:
        import tkinter as tk
        from tkinter import ttk
    except Exception:
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, str(text), str(title), 0x40 | 0x40000)
            return True
        except Exception:
            return False

    def run():
        root = tk.Tk()
        root.title(title)
        root.attributes("-topmost", True)
        try:
            root.after(8000, lambda: root.attributes("-topmost", False))
        except Exception:
            pass
        root.resizable(False, False)
        try:
            root.geometry("500x310+%d+%d" % (
                max(0, (root.winfo_screenwidth() - 500) // 2),
                max(0, (root.winfo_screenheight() - 310) // 3)))
        except Exception:
            pass
        frm = tk.Frame(root, padx=18, pady=16)
        frm.pack(fill="both", expand=True)
        tk.Label(frm, text="⚠ " + "抖音续火花",
                 font=("Microsoft YaHei UI", 13, "bold"),
                 fg="#c0392b").pack(anchor="w")
        tk.Label(frm, text=text, justify="left", wraplength=450,
                 font=("Microsoft YaHei UI", 10)).pack(anchor="w", pady=(10, 0))
        ttk.Button(frm, text="知道了，关掉",
                   command=root.destroy).pack(side="bottom", pady=(16, 0))
        root.mainloop()

    try:
        run()
        return True
    except Exception:
        return False


# ---------------------------------------------------------------- 定时

def due_today(cfg):
    """返回 (该不该发, 原因)"""
    today = today_str()
    if cfg.get("skip_after_manual") and (cfg.get("last_manual") or "")[:10] == today:
        return False, "今天已经手动发过，「立即续一次后不再发」开着，整轮跳过（所有人）"
    if cfg.get("sent_today_date") == today:
        _all = cfg.get("targets") or []
        _sent = set(cfg.get("sent_today") or [])
        _left = [n for n in _all if n not in _sent]
        if not _left and _sent:
            return False, "今天已经全部发过（%d 人）" % len(_sent)
        return True, "今天发过 %d 人，还剩 %d 人" % (len(_sent), len(_left))
    last = (cfg.get("last_sched") or "")[:10]
    if not last:
        return True, "从没发过"
    try:
        freq = int(cfg.get("freq_days") or 1)
    except Exception:
        freq = 1
    if last == today:
        return False, "今天已经发过"
    try:
        d0 = date.fromisoformat(last)
        gap = (date.today() - d0).days
    except Exception:
        return True, "上次日期读不出，按该发处理"
    if gap >= max(1, freq):
        return True, "距上次 %d 天" % gap
    return False, "未到间隔（%d天），跳过" % freq


def _send_time(cfg):
    """读出定时时间，返回 (时, 分)"""
    hh, mm = 8, 30
    try:
        _t = str(cfg.get("time") or "08:30").replace("：", ":").strip()
        if ":" in _t:
            hh, mm = int(_t.split(":")[0]), int(_t.split(":")[1])
        elif _t.isdigit():
            hh, mm = (int(_t[:2]), int(_t[2:])) if len(_t) == 4 else (int(_t), 0)
    except Exception:
        pass
    return hh, mm


DPID_PATH = os.path.join(HERE, "_daemon.pid")


def _daemon_alive():
    try:
        pid = int(open(DPID_PATH, encoding="utf-8").read().strip())
        import ctypes
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
        if h:
            ctypes.windll.kernel32.CloseHandle(h)
            return True
    except Exception:
        pass
    return False


TASK_NAME = "抖音续火花"
WATCHDOG_TASK = "抖音续火花看门狗"


def watchdog_exists():
    try:
        import subprocess
        r = subprocess.run(["schtasks", "/Query", "/TN", WATCHDOG_TASK],
                           capture_output=True, text=True, timeout=20,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return r.returncode == 0
    except Exception:
        return False


def remove_watchdog():
    try:
        import subprocess
        r = subprocess.run(["schtasks", "/Delete", "/TN", WATCHDOG_TASK, "/F"],
                           capture_output=True, text=True, timeout=20,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        runlog("watchdog remove rc=%s" % r.returncode)
        return r.returncode == 0
    except Exception as e:
        runlog("watchdog remove FAIL " + repr(e))
        return False


def relax_task_power(task_name=TASK_NAME):
    """把计划任务的两个坑关掉：
       · 「用电池时就不跑」——笔记本拔了电源到点直接不发（朋友机器上最常见的原因）
       · 「错过了不补」——睡眠/关机错过时间点，醒来也不补
       再顺手把并行实例改成忽略、超时设成 30 分钟。"""
    import subprocess
    ps = (
        "$ErrorActionPreference='Stop';"
        "$s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries "
        "-DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew "
        "-ExecutionTimeLimit (New-TimeSpan -Minutes 30);"
        "Set-ScheduledTask -TaskName '%s' -Settings $s | Out-Null; 'OK'"
    ) % task_name
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                            "-Command", ps],
                           capture_output=True, text=True, timeout=90,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        ok = (r.returncode == 0) and ("OK" in (r.stdout or ""))
        runlog("power: 电池/错过补跑设置 %s %s"
               % ("成功" if ok else "失败", ((r.stdout or r.stderr or "").strip())[:160]))
        return ok
    except Exception as e:
        runlog("power: 电池/错过补跑设置异常 " + repr(e))
        return False


def ensure_watchdog():
    """装一个每 15 分钟跑一次 --scheduled 的计划任务当看门狗：
    daemon 万一挂了/被杀了，最晚 15 分钟后还有人替它把当天的活干完。
    （和以前被弃用的「主任务」不冲突：这里只做兜底，重复发送由锁 + sent_today 挡住）"""
    if not getattr(sys, "frozen", False):
        return
    try:
        import subprocess
        exe = os.path.abspath(sys.executable)
        cmd = '"%s" --scheduled' % exe
        r = subprocess.run(
            ["schtasks", "/Create", "/F", "/TN", WATCHDOG_TASK,
             "/SC", "MINUTE", "/MO", "15", "/TR", cmd],
            capture_output=True, text=True, timeout=30,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        runlog("watchdog: schtasks rc=%s %s" % (r.returncode,
                                                (r.stdout or r.stderr or "").strip()[:120]))
        relax_task_power(WATCHDOG_TASK)
    except Exception as e:
        runlog("watchdog FAIL " + repr(e))


SETTLE_S = 45          # 开机/启动后先等一会儿，让网络和登录态稳定
RETRY_LADDER = [60, 180, 300, 600, 900]


def _login_still_ok(cfg, today):
    """守护进程发送前的登录体检：失效就弹一次专用弹窗（每天一次），返回 False 表示这轮别发了"""
    try:
        ok, why = check_alive("hidden")
    except Exception as e:
        runlog("daemon: 登录检查出错，按可用继续 " + repr(e))
        return True
    if ok:
        return True
    runlog("daemon: 登录失效 " + str(why))
    if cfg.get("login_alert_date") != today:
        try:
            _c = load_config()
            _c["login_alert_date"] = today
            save_config(_c)
        except Exception as e:
            runlog("daemon: 记录弹窗日期失败 " + repr(e))
        try:
            alert("抖音续火花 · 登录失效",
                  "续火花发不出去，登录已经失效了。\n\n"
                  "原因：%s\n\n"
                  "打开桌面「抖音续火花」→ 点「扫码登录」，扫完就恢复。\n"
                  "（这个框不会自己关，处理完点「知道了，关掉」；今天只弹这一次，"
                  "没恢复的话程序每 30 分钟自己再试。）" % why)
        except Exception as e:
            runlog("daemon: 弹窗失败 " + repr(e))
    return False


def _claim_daemon_slot():
    """原子占坑：两个守护进程同时启动也只有一个能占住（以前两个都能写 pid 文件，双双跑起来）"""
    for _ in (0, 1):
        try:
            fd = os.open(DPID_PATH, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            try:
                os.write(fd, str(os.getpid()).encode())
            finally:
                os.close(fd)
            return True
        except FileExistsError:
            try:
                pid = int(open(DPID_PATH, encoding="utf-8").read().strip())
            except Exception:
                pid = None
            if pid and _pid_alive(pid):
                return False
            try:
                os.remove(DPID_PATH)
            except Exception:
                pass
        except Exception:
            return False
    return False


def run_daemon():
    """常驻进程：开机自启，每分钟看一次；没发成功就按阶梯重试，绝不半途放弃当天

    前提是用户明确允许过（config["bg_enabled"]）。没允许过就直接退出，
    绝不偷偷占内存——只想点「立即续一次」的人不该被挂一个常驻进程。
    """
    if _daemon_alive():
        runlog("daemon: 已有实例在跑，退出")
        return
    try:
        if not load_config().get("bg_enabled"):
            runlog("daemon: 用户没允许后台常驻（设置→稳定性），不启动")
            return
    except Exception as e:
        runlog("daemon: 读配置失败，不启动 " + repr(e))
        return
    if not _claim_daemon_slot():
        runlog("daemon: 已有实例在跑，退出")
        return
    log_banner("后台守护")
    runlog("daemon: 启动 pid=%d（约 1 分钟后首次判断今天要不要补发）" % os.getpid())
    try:
        ensure_watchdog()
    except Exception as e:
        runlog("watchdog setup err " + repr(e))
    day = ""
    tries = 0
    next_try = time.time() + SETTLE_S
    while True:
        try:
            cfg = load_config()
            if not cfg.get("bg_enabled"):
                runlog("daemon: 后台常驻已被关闭，退出")
                return
            if cfg.get("auto"):
                hh, mm = _send_time(cfg)
                now = datetime.now()
                today = today_str()
                if day != today:
                    day, tries = today, 0
                if (now.hour * 60 + now.minute) >= (hh * 60 + mm) and time.time() >= next_try:
                    ok, why = due_today(cfg)
                    if not ok:
                        runlog("daemon: " + why)
                        next_try = time.time() + 900
                    elif not acquire_lock():
                        runlog("daemon: 有任务正在跑，60 秒后再看")
                        next_try = time.time() + 60
                    elif not _login_still_ok(cfg, today):
                        # 体检也开浏览器，必须在锁里面做，否则会和别的发送抢同一个 profile
                        release_lock()
                        next_try = time.time() + 1800
                    else:
                        tries += 1
                        runlog("daemon: 到点(" + why + ")，开始发送（第 %d 次尝试）" % tries)
                        _err, rc = None, 1
                        try:
                            rc = _do_scheduled(cfg)
                        except Exception as e:
                            _err = e
                            runlog("daemon send ERR " + repr(e))
                        finally:
                            release_lock()
                        if _err is None and rc == 0:
                            runlog("daemon: 本轮结束，名单内全部发出")
                            next_try = time.time() + 1800
                        else:
                            if tries == 3:
                                try:
                                    alert("抖音续火花 · 自动发送失败",
                                          "今天到点后连试 3 次都没发成功。\n\n"
                                          "常见原因：没联网、Edge 起不来、抖音登录失效。\n"
                                          "打开桌面「抖音续火花」→ 点「查今天发过没」，"
                                          "或点「立即发送」手动补一次。\n\n"
                                          "程序自己还会继续重试，不用一直盯着。")
                                except Exception:
                                    pass
                            try:
                                _cap = max(1, int(cfg.get("retry_max") or 6))
                            except Exception:
                                _cap = 6
                            if tries <= min(_cap, len(RETRY_LADDER)):
                                wait_s = RETRY_LADDER[tries - 1]
                            else:
                                wait_s = 1800
                            runlog("daemon: 这轮没发全，%d 秒后重试（已试 %d 次）"
                                   % (wait_s, tries))
                            next_try = time.time() + wait_s
        except Exception as e:
            runlog("daemon err " + repr(e))
        time.sleep(60)


def _log_send(cfg, name, mid, text):
    """记一笔「程序给谁发了什么、消息 id 是多少」。核对「程序是否留过言」靠这条记录。"""
    today = today_str()
    log = [x for x in (cfg.get("send_log") or []) if isinstance(x, dict)]
    log.append({"d": today, "n": name, "id": mid or "",
                "t": (text or "")[:80], "ts": time.time()})
    alive = time.time() - 7 * 86400
    try:
        log = [x for x in log if float(x.get("ts") or 0) >= alive][-300:]
    except Exception:
        log = log[-300:]
    cfg["send_log"] = log


def sent_items_today(cfg, name):
    """程序今天给它发过的记录（本地账，不联网）"""
    today = today_str()
    return [x for x in (cfg.get("send_log") or [])
            if x.get("d") == today and x.get("n") == name]


def _time_close_to(tstr, ts):
    """聊天里显示的时间（刚刚/N分钟前/HH:MM）和记录时间戳对不对得上"""
    t = (tstr or "").strip()
    if not t:
        return False
    gap = max(0.0, time.time() - float(ts or 0))
    if t == "刚刚" or "秒前" in t:
        return gap < 900
    m = re.match(r"^(\d+)\s*分钟前$", t)
    if m:
        return abs(gap / 60.0 - int(m.group(1))) <= 12
    m = re.match(r"^(\d+)\s*小时前$", t)
    if m:
        return abs(gap / 3600.0 - int(m.group(1))) <= 1.2
    m = re.match(r"^(\d{1,2}):(\d{2})$", t)
    if m:
        cur = time.time()
        lt = time.localtime(cur)
        same_day = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday,
                                int(m.group(1)), int(m.group(2)), 0, 0, 0, -1))
        return abs(cur - same_day) <= 25 * 60
    return False


def _scan_sessions(names, on_log=None, mode="hidden"):
    """逐人打开会话，读两件事：
       1) you：你今天在这个会话里发过几条（手动发的也算）
       2) state：程序今天发的那条还在不在
          said=在（给了时间文案） / none=程序今天没给它发过 /
          missing=记录说发过但聊天里找不到（被删了/发错人/假成功） / unknown=读不到
    """
    say = on_log or (lambda m: None)
    from playwright.sync_api import sync_playwright
    out = {}
    if not names:
        return out
    cfg = load_config()
    with sync_playwright() as p:
        ctx = _make_context(p, mode)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.goto(CHAT_URL, wait_until="commit", timeout=45000)
            if not _wait_conv_list(page):
                raise RuntimeError("会话列表没加载出来，登录态可能失效")
            total = len(names)
            for i, name in enumerate(names, 1):
                rec = {"you": -1, "state": "unknown", "time": "", "text": ""}
                items = sent_items_today(cfg, name)
                try:
                    if not _pick_conversation(page, name):
                        rec["state"] = "unknown"
                        say("%s：没找到这个会话，读不到" % name)
                    else:
                        page.wait_for_timeout(900)
                        msgs = _msg_scan(page, 60)
                        # 今天聊得多的会话：60 条可能只覆盖到今天下午，
                        # 更早那条「程序发的」会被漏掉 → 全量重读一次再判
                        if msgs and time_is_today(msgs[0].get("time")):
                            full = _msg_scan(page, 0)
                            if len(full) > len(msgs):
                                msgs = full
                        mine = [m for m in msgs if m.get("mine")]
                        rec["you"] = sum(1 for m in mine if time_is_today(m.get("time")))
                        if items:
                            ids = {x.get("id") for x in items if x.get("id")}
                            hit = None
                            for m in reversed(msgs):
                                if m.get("id") and m.get("id") in ids:
                                    hit = m
                                    break
                            if hit is None:      # 按 id 没命中，用文案+时间兜底
                                for x in items:
                                    want = (x.get("t") or "").strip()
                                    if not want:
                                        continue
                                    for m in reversed(mine):
                                        body = (m.get("text") or "").strip()
                                        if (want in body or body in want) and \
                                                _time_close_to(m.get("time"), x.get("ts")):
                                            hit = m
                                            break
                                    if hit:
                                        break
                            if hit is not None:
                                rec.update(state="said", time=hit.get("time") or "",
                                           text=(hit.get("text") or "")[:60])
                                say("%s：程序今天留过言（%s）" % (name, rec["time"]))
                            else:
                                rec["state"] = "missing"
                                say("%s：记录说发过，聊天里找不到" % name)
                        else:
                            # 兜底：老版本没写 send_log，就用「今天用过的那句文案」在聊天里对
                            _msg = ""
                            if (cfg.get("last_msg_date") or "") == today_str():
                                _msg = (cfg.get("last_msg_today") or "").strip()
                            _cands = [x for x in ([_msg] if _msg else []) +
                                      [(y or "").strip() for y in (cfg.get("msg_pool") or [])
                                       if (y or "").strip()] +
                                      [(cfg.get("message") or "").strip()]]
                            _hit = None
                            for m in reversed(mine):
                                body = (m.get("text") or "").strip()
                                if not body or not time_is_today(m.get("time")):
                                    continue
                                if any(c in body or body in c for c in _cands):
                                    _hit = m
                                    break
                            if _hit is not None:
                                rec.update(state="said", time=_hit.get("time") or "",
                                           text=(_hit.get("text") or "")[:60])
                                say("%s：聊天里有那句文案（%s，老记录缺失，按文案算）"
                                    % (name, rec["time"]))
                            else:
                                rec["state"] = "none"
                                say("%s：程序今天没给它发过" % name)
                except Exception as e:
                    rec["state"] = "unknown"
                    say("%s：读不到（%s）" % (name, str(e)[:60]))
                    runlog("scan ERR %s %r" % (name, e))
                out[name] = rec
                runlog("scan %d/%d %s you=%s state=%s"
                       % (i, total, name, rec["you"], rec["state"]))
        finally:
            try:
                ctx.close()
            except Exception:
                pass
    return out


def _list_scan(names, on_log=None, mode="hidden"):
    """只滚会话列表，用每行「摘要」判断今天自己发没发（比逐人点开快一个数量级）。
    返回 {name: {you, state, time, text, src}}
      said=列表摘要就是自己今天发的 / need=摘要不是自己的，要点开确认 / unknown=列表没这行
    """
    say = on_log or (lambda m: None)
    out = {}
    if not names:
        return out
    cfg = load_config()
    me = (cfg.get("self_name") or "").strip()
    want = set(names)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        ctx = _make_context(p, mode)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.goto(CHAT_URL, wait_until="commit", timeout=45000)
            if not _wait_conv_list(page):
                raise RuntimeError("会话列表没加载出来，登录态可能失效")
            try:
                page.evaluate(JS_SCROLL_TOP)
                page.wait_for_timeout(110)
            except Exception:
                pass
            seen = {}
            for _ in range(400):
                for row in (page.evaluate(JS_CONV_ITEM_ROWS) or []):
                    parts = [x.strip() for x in (row or "").split("|")]
                    if len(parts) < 4 or not parts[0]:
                        continue
                    nick = parts[0]
                    old_row = seen.get(nick)
                    if old_row is None or len(parts[3]) > len(old_row[3]):
                        seen[nick] = parts
                if want.issubset(seen.keys()):
                    break
                try:
                    page.evaluate(JS_SCROLL_STEP, 700)
                except Exception:
                    break
                page.wait_for_timeout(190)
            for name in names:
                row = seen.get(name)
                if not row:
                    out[name] = {"you": -1, "state": "unknown", "time": "", "text": "", "src": "list"}
                    say("%s：列表里没这行，读不到" % name)
                    continue
                tstr = "" if row[2] == "-" else row[2]
                last = "" if row[3] == "-" else row[3]
                body = last.split("：", 1)[-1] if "：" in last else (
                    last.split(":", 1)[-1] if ":" in last else last)
                mine = bool(me) and (last.startswith(me + "：") or last.startswith(me + ":"))
                if mine and time_is_today(tstr):
                    out[name] = {"you": 1, "state": "said", "time": tstr,
                                 "text": body[:60], "src": "list"}
                    say("%s：列表摘要就是你今天说的那句（%s）" % (name, tstr))
                else:
                    out[name] = {"you": -1, "state": "need", "time": tstr,
                                 "text": last[:60], "src": "list"}
                    say("%s：列表摘要不是自己发的，待点开确认" % name)
        finally:
            try:
                ctx.close()
            except Exception:
                pass
    return out


def check_program_today(names, on_log=None, mode="hidden"):
    """「查看今天程序是否留过言」：先滚列表按摘要判（27 人几秒），判不出的个别会话再点开深扫"""
    say = on_log or (lambda m: None)
    names = list(names or [])
    if not names:
        return {}
    res = _list_scan(names, on_log=say, mode=mode)
    need = [n for n in names if (res.get(n) or {}).get("state") == "need"]
    if need:
        say("有 %d 个要看聊天记录才能确定，逐个点开…" % len(need))
        deep = _scan_sessions(need, on_log=say, mode=mode)
        for n, rec in (deep or {}).items():
            if rec.get("state") in ("said", "missing", "none"):
                res[n] = rec
    for n in need:
        if (res.get(n) or {}).get("state") == "need":
            res[n]["state"] = "unknown"
            say("%s：点开也没认出来，算读不到" % n)
    return res


def _filter_by_source(targets, cfg):
    """到点前按设置核对该不该跳过某个人。读不到一律按「没发过」处理——宁可多发一次，也别漏续一天。"""
    mode = (cfg.get("verify_mode") or "off").strip()
    want_p = mode in ("program", "both")
    want_y = mode in ("you", "both")
    if not (want_p or want_y) or not targets:
        return list(targets)
    try:
        res = _scan_sessions(targets, on_log=runlog)
    except Exception as e:
        runlog("核对失败，按未发处理照常发送：%r" % (e,))
        return list(targets)
    keep = []
    for n in targets:
        r = res.get(n) or {}
        st, you = r.get("state"), r.get("you", -1)
        if want_p and st == "said":
            runlog("跳过 %s：程序今天已经留过言（%s）" % (n, r.get("time") or ""))
            continue
        if want_y and you and you > 0:
            runlog("跳过 %s：你今天在这个会话发过 %d 条" % (n, you))
            continue
        keep.append(n)
    runlog("核对完成（%s）：该发 %d 人，跳过 %d 人"
           % (mode, len(keep), len(targets) - len(keep)))
    return keep


def _read_pid():
    try:
        return int(open(DPID_PATH, encoding="utf-8").read().strip())
    except Exception:
        return 0


def diagnose():
    """「定时为什么没发」自查：把计划任务、开关、名单、锁、最近日志一次列清楚"""
    import subprocess
    cfg = load_config()
    today = today_str()
    L = []
    L.append("程序：v%s（%s）" % (VERSION, BUILD_DATE))
    L.append("程序位置：%s" % (os.path.abspath(sys.executable if getattr(sys, "frozen", False)
                                                 else __file__)))
    L.append("配置文件：%s" % CONFIG_PATH)
    L.append("")
    L.append("【开关】自动发送=%s，定时=%s，每 %s 天，后台常驻=%s"
             % ("开" if cfg.get("auto") else "关（计划的活不会跑！）",
                cfg.get("time") or "没设", cfg.get("freq_days") or 1,
                "开" if cfg.get("bg_enabled") else "关"))
    L.append("【名单】%d 人" % len(cfg.get("targets") or []))
    sent = cfg.get("sent_today") or [] if cfg.get("sent_today_date") == today else []
    pend = _pending_targets(cfg)
    L.append("【今天】已发 %d 人，还剩 %d 人%s"
             % (len(sent), len(pend), ("：" + "、".join(pend[:8]) + ("…" if len(pend) > 8 else "")) if pend else ""))
    L.append("【后台】daemon %s，看门狗任务 %s"
             % ("在跑(pid %s)" % (_read_pid() or "?") if _daemon_alive() else "没在跑",
                "已装" if watchdog_exists() else "没装"))
    L.append("")
    r = subprocess.run(["schtasks", "/Query", "/TN", TASK_NAME, "/V", "/FO", "LIST"],
                       capture_output=True, text=True, encoding="gbk",
                       errors="ignore", timeout=30)
    if r.returncode != 0:
        L.append("【系统计划任务】没装 —— 关掉窗口后到点不会自己跑；打开程序点「应用定时」补上")
    else:
        kv = {}
        for line in (r.stdout or "").splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                kv[k.strip().lower()] = v.strip()
        L.append("【系统计划任务】已装")
        _pairs = [("状态", ("状态", "status")),
                  ("下次运行时间", ("下次运行时间", "next run time")),
                  ("上次运行时间", ("上次运行时间", "last run time")),
                  ("上次结果", ("上次结果", "last result")),
                  ("要运行的任务", ("要运行的任务", "task to run")),
                  ("登录方式", ("登录模式", "logon mode"))]
        for label, keys in _pairs:
            for k in keys:
                if kv.get(k):
                    L.append("   %s：%s" % (label, kv[k]))
                    break
        lr = ""
        for k in ("上次结果", "last result"):
            if kv.get(k):
                lr = kv[k]
                break
        if lr and lr.strip() not in ("0", "267011", "267009"):
            L.append("   ⚠ 上次结果是 %s（不是 0 就说明上次没跑成，把这段日志留着排查）" % lr.strip())
    L.append("")
    try:
        tail = open(RUNLOG_PATH, encoding="utf-8", errors="ignore").read().splitlines()[-6:]
        L.append("【最近日志】")
        L.extend("   " + x for x in tail)
    except Exception:
        pass
    return "\n".join(L)


def _pending_targets(cfg):
    """今天还没发过的人（sent_today 是今天的话就剔除掉）"""
    today = today_str()
    targets = cfg.get("targets") or []
    if cfg.get("sent_today_date") != today:
        return list(targets)
    sent = set(cfg.get("sent_today") or [])
    return [n for n in targets if n not in sent]


def _do_scheduled(cfg):
    _mine = _lock_mine()
    if not _mine:
        if not acquire_lock():
            runlog("scheduled: 另一个任务在跑（发送或扫码），本轮跳过")
            return 0
    try:
        return _do_scheduled_locked(cfg)
    finally:
        if not _mine:
            release_lock()


def _do_scheduled_locked(cfg):
    cfg = load_config()          # 抢到锁之后必须重读：别拿几秒前的旧 sent_today 再发一遍
    _all = cfg.get("targets") or []
    _done = set(cfg.get("sent_today") or []) if (cfg.get("sent_today_date") or "") == today_str() else set()
    targets = _filter_by_source(_pending_targets(cfg), cfg)
    if not targets:
        runlog("scheduled: 今天都发过了（%d 人已发），或名单为空" % len(_done))
        return 0
    msg = pick_message(cfg)
    _pick = None
    if (cfg.get("msg_hourly") or cfg.get("msg_pool_on")) and cfg.get("msg_spread", True):
        _pick = lambda: pick_message(cfg)
    # 把「为什么只发这几个人」写清楚：今天已发 26、本轮只补 1 —— 否则用户会以为程序卡住了
    runlog("scheduled 本次文案：" + msg[:40]
           + ("（逐人从时段/文案池里挑，每人可能不同）" if _pick else ""))
    runlog("scheduled 名单 %d 人，今天已发 %d 人，本轮待发 %d 人：%s"
           % (len(_all), len(_done), len(targets), "、".join(targets[:8]) + ("…" if len(targets) > 8 else "")))

    left = targets

    res = send_batch(left, msg, cfg, on_log=runlog, mode="hidden",
                     msg_picker=_pick)
    ok = sum(1 for _, o, _ in res if o)
    runlog("scheduled 完成：成功 %d / %d（今天累计已发 %d / 名单 %d）"
           % (ok, len(res), len(_done) + ok, len(_all) or len(_done) + ok))
    return 0 if ok == len(res) else 1


def run_scheduled():
    log_banner("定时任务")
    cfg = load_config()
    if not cfg.get("auto"):
        runlog("scheduled: auto=False，跳过")
        return 0
    if not acquire_lock():
        runlog("scheduled: 另一个任务在跑，跳过")
        return 0
    try:
        # 到点之前不发：0 点一过日期就是「新的一天」，「距上次 1 天」会被判成该发，
        # 看门狗每 15 分钟跑一次，就会在半夜把当天的活干完（2026-12-10 00:19 就是这么发出去的）。
        # 注意：这里只比较「配置里的时间」，不设任何固定免打扰窗口——用户把时间定在 23:30 就 23:30 发。
        hh, mm = _send_time(cfg)
        now = datetime.now()
        if now.hour * 60 + now.minute < hh * 60 + mm:
            runlog("scheduled: 还没到点(%02d:%02d)，先不发" % (hh, mm))
            return 0
        # 再判断「今天该不该发」，不该发连浏览器都不开（看门狗每 15 分钟跑一次，别浪费）
        _ok, _why = due_today(cfg)
        if not _ok:
            runlog("scheduled: " + _why)
            return 0
        ok, why = check_alive("hidden")
        if not ok:
            runlog("scheduled: 登录失效 " + why)
            alert("抖音续火花 · 登录失效",
                  "续火花发不出去，登录已经失效了。\n\n"
                  "原因：%s\n\n"
                  "打开桌面「抖音续火花」→ 点「扫码登录」，扫完就恢复。"
                  "（这个框不会自己关，处理完点「知道了，关掉」。）" % why)
            return 2
        return _do_scheduled(cfg)
    finally:
        release_lock()


# ---------------------------------------------------------------- CLI

def _cli():
    # Windows 控制台默认 GBK，好友昵称里有 emoji/生僻字时会 UnicodeEncodeError 直接崩，
    # 这里把输出改成 UTF-8 + 出错也不中断
    for _st in (getattr(sys, "stdout", None), getattr(sys, "stderr", None)):
        try:
            _st.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    argv = sys.argv[1:]
    if "--scheduled" in argv:
        return run_scheduled()
    if "--list" in argv:
        rows = fetch_conversations(on_log=lambda m: runlog("[list] " + m))
        for r in rows:
            print(r)
        return 0
    if "--now" in argv:
        cfg = load_config()
        _p = (lambda: pick_message(cfg)) if ((cfg.get("msg_hourly")
                                              or cfg.get("msg_pool_on"))
                                             and cfg.get("msg_spread", True)) else None
        res = send_batch(cfg.get("targets", []), pick_message(cfg),
                         cfg, on_log=lambda m: runlog("[now] " + m),
                         msg_picker=_p)
        print("完成 %d 个" % len(res))
        return 0
    if "--version" in argv or "-v" in argv:
        print("抖音续火花 v%s（%s）" % (VERSION, BUILD_DATE))
        return 0
    if "--versions" in argv:
        print("v%s（%s），历史 %d 条" % (VERSION, BUILD_DATE, len(CHANGELOG)))
        for _v, _d, _t in CHANGELOG:
            print("  %-7s %s  %s" % (_v, _d, _t[:60]))
        return 0
    if "--diag" in argv:
        print(diagnose())
        return 0
    if "--selftest" in argv:
        return 0 if playwright_selftest() else 1
    print(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
