# -*- coding: utf-8 -*-
"""
续火花 · 图形界面
双击「启动.bat」运行本文件。
"""
import os
import sys
import re
import threading
import subprocess
import time
from datetime import date, datetime
import tkinter as tk
from tkinter import ttk, messagebox

if getattr(sys, "frozen", False):
    HERE = os.path.dirname(os.path.abspath(sys.executable))
else:
    # 源码运行时 HERE 是 _src；计划任务/启动项必须指向 _src 的**上一级**（真正放 exe 的地方），
    # 否则从源码里点「应用定时」会把任务写成 _src\_scheduled.bat，换个环境就找不到文件了。
    HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

import sender  # noqa: E402

TASK_NAME = "抖音续火花"
CATCHUP_NAME = "抖音续火花补跑"
FONT = ("Microsoft YaHei UI", 10)
FONT_T = ("Microsoft YaHei UI", 15, "bold")
FONT_S = ("Microsoft YaHei UI", 9)
FONT_B = ("Microsoft YaHei UI", 10, "bold")

APP_VERSION = sender.VERSION
BUILD_DATE = sender.BUILD_DATE
CHANGELOG = sender.CHANGELOG
VER_TEXT = "v%s（%s）" % (APP_VERSION, BUILD_DATE)

# 主题色（主界面）
C_BG = "#eef1f5"
C_CARD = "#ffffff"
C_BORDER = "#d9dfe8"
C_TITLE = "#22303f"
C_TXT = "#1f2733"
C_SUB = "#6b7684"
C_OK = "#1e8449"
C_BAD = "#c0392b"
C_HEAD = "#232b38"
C_HEAD_BTN = "#2f3a4a"
C_HEAD_SUB = "#93a0b2"
C_STRIP = "#e3e8ef"
C_STRIP_TXT = "#2b3644"
C_ACCENT = "#2f6feb"
C_ACCENT_HI = "#3d7bf5"

# 齿轮图标（22x22 PNG，base64；没图也能跑，会自动退回文字按钮）
GEAR_B64 = "iVBORw0KGgoAAAANSUhEUgAAABYAAAAWCAYAAADEtGw7AAAEAklEQVR4nLVVXWhcRRQ+Z+beu/feTTaJSiSrQaqWSAMiiC9SzJvYErFWV2iM+Wkl1rQofbcsKz74okWwKw1G0xA26j4oRcQnf5BiEQvRh4DalwabaBAK3d37M3dmjszdbbNJWuNLD+ze2bNzvvvNd34G4DYZ3sxXKBRYtVrV5rm+vgfzu/7a5XD/AeAAsYpW1y71Lvf2LtP1PeYJALQT8DY7NDH9VdbP7iMCCILGD4tny0/ADoZb1mQWYy+/fujyH0vVfH6g28pmxrSiN4Cok8zfiLHF+TuxoPkuN16JtPf8/IfvLW7FuAFcLBbZxbU1Nyes932/Y7IR1JYA8G7P9friOAIydFvmuh6EYVhDpBXP7xgMg8bH1xx5/NG+vqhUKhlZgJmvoaGiZRxdET/o+9nJoFETtmU/whnrC8NAUjsqABgfY9jJuT0YBnXhef5kR8QPGgyDtU2K4eEpL3eX/RPnfFDKRJoXIyIjIo0AKRNq+VpHVoxxSym1IoPMQ9XqqXCTxoVCgff09LBaDbrQtZcY4j1aaxOIhi3nHC3bTrcrKUHKRLeBE2M8Jh3vffC+vl+/A4DvSyW5qSpGxqZPuFnv3SgIJCBaBtSybSSl/lRazyJAgIy9yC3r4UQIQkQEIpnxPCuKwrnFuQ8m2xnj6OGjg5xnnpFSvoKI92qlDJWUKQBd0UB7Kx+VL5uA0dHRLNld3zDOH1NSGnmMNCa5Vy3HPi2i5NNP5svL6XGUgn0Z13uLNPVrrRFSKqAt20GV0IwBHRovuuPj4+7CwkJDKfk2Y9ygpeSIyKy7vYx3ElE/ncqTJoT4b1ppw39T9tMohPr19d+5HJmyJGCNFNS8fsO0JgKjj/lhSgMRk9+FiCuI+CQA3Gmqy2RfyYSA4+Hh4akzX54tBSbga5OL8WPH0x0bRsAwFnF8jmk83+TTnryJV990Xf9kFN5InrYdh0kpL2hFpxjpAC1+hFvWgUSIZmWY5LmuFcfxF5W58rPbym19fQ/291/pJ9u9CEDdrZ5Iy8227bbqQhAiblZEU0fNLUcpIfYn0T/fmrKdmZlJNjVIoXDCtf34F27x3Uop0yC8BW7YtZ/d+I0pxhhXSq3KAAeq1XK9pXwzea02JMeLnvOy2d1KSsE5T/UnItlixzc+pJqNwbjWSnh+Ns89OmCwXih8xm45hLx0XtQvAcD9rusxIeJNQ8jJZEAmCWilVl0/mw/DcK7mJMfah9BNx+ZLR14bia7xz91OMQjIjiqtC0DgGXDGkBjDc4nUsyE0LmStjv2V2dOVrRj/a9CPTEyf6czlprTW0KjXf6zMlR/fKeY/r6ahoSI3V5DTcccA485TZsoqEf6chFfPt7Ivb3U13Tb7F9/4GNshtvJPAAAAAElFTkSuQmCC"


def norm_time(s):
    """把 11：30 / 1130 / 930 / 11点30 / 11.30 / 9 都变成 HH:MM，认不出返回 None"""
    if s is None:
        return None
    t = str(s).strip()
    if not t:
        return None
    for a, b in (("：", ":"), ("．", "."), ("。", "."), ("－", "-"), ("—", "-"),
                 ("时", ":"), ("点", ":"), ("分", ""), (" ", ""), ("\t", "")):
        t = t.replace(a, b)
    t = t.translate(str.maketrans("０１２３４５６７８９", "0123456789"))
    t = re.sub(r"[^0-9:.\-]", "", t)
    if not t:
        return None
    if ":" in t or "." in t or "-" in t:
        parts = re.split(r"[:.\-]", t)
        parts = [p for p in parts if p != ""]
        if not parts:
            return None
        h = parts[0]
        m = parts[1] if len(parts) > 1 else "0"
    else:
        if len(t) <= 2:
            h, m = t, "0"
        elif len(t) == 3:
            h, m = t[:1], t[1:]
        elif len(t) == 4:
            h, m = t[:2], t[2:]
        else:
            return None
    if not h.isdigit() or not m.isdigit():
        return None
    hh, mm = int(h), int(m)
    if not (0 <= hh <= 23 and 0 <= mm <= 59):
        return None
    return "%02d:%02d" % (hh, mm)


def spark_state(raw):
    """返回 (状态, 标记)：on=亮着，off=已熄灭/重燃中，unknown=这一行没读到火花信息

    以前「读不到」和「没有火花」混成一个 None，界面就显示成一片空白，
    用户看到的就是「明明都是同样的状态，有的人显示有、有的人没有」。
    """
    parts = [p.strip() for p in (raw or "").split("|")]
    if len(parts) < 2:
        return "unknown", ""
    p1 = parts[1]
    if p1.isdigit():
        return "on", "🔥" + p1
    if "重燃" in p1:
        return "off", "重燃中"
    if p1 in ("-", "—", "–"):
        return "none", "无火花"        # 抖音这一行本来就没有火花数字，不是「读不到」
    m = re.match(r"^(\d{1,4})(?:天|火花)?$", p1)
    if m:
        return "on", "🔥" + m.group(1)
    for _p in parts[2:4]:
        if re.match(r"^(\d{1,4})$", _p):
            return "on", "🔥" + _p
        if _p in ("-", "—"):
            return "none", "无火花"
    return "unknown", ""


def spark_days(raw):
    st, label = spark_state(raw)
    if st != "on":
        return None
    return int(label.replace("🔥", "") or 0)


class App:
    def __init__(self, root):
        self.root = root
        root.title("抖音续火花  v" + APP_VERSION)
        root.configure(bg=C_BG)

        self.cfg = sender.load_config()
        self.all_convs = []
        self._shown = []
        self.busy = False
        self._alerted = False
        self._pending_ui = []

        self._style()
        self._build()
        self._fill_sel()
        self._fill_all(quiet=True)

        root.update_idletasks()
        # DPI 陷阱：打包后进程是 DPI-aware，winfo_screenwidth() 返回物理像素（2560x1600），
        # 但 geometry 用的是逻辑像素（1707x1067）。不除缩放比就会开出比屏幕还高的窗口，
        # 150% 缩放的机器上底部按钮直接被切掉看不见。
        try:
            _dpi = float(root.winfo_fpixels("1i")) or 96.0
        except Exception:
            _dpi = 96.0
        _scale = max(1.0, _dpi / 96.0)
        _sw = int(round(root.winfo_screenwidth() / _scale))
        _sh = int(round(root.winfo_screenheight() / _scale))
        # 不按内容硬撑：初始占屏幕 66%，再夹到合理区间。
        # 分辨率/缩放不同的机器上都不会开出窗口外，也不会小到放不下右栏。
        # 窗口宽度至少装得下内容（右栏有三列，req 宽度比 66% 屏宽大），否则名单会被挤成一条缝
        _w = min(max(960, int(_sw * 0.66), root.winfo_reqwidth() + 36), _sw - 60)
        _h = min(max(720, int(_sh * 0.86), 930), _sh - 80)
        _need_h = root.winfo_reqheight() + 28
        if _need_h > _h:
            _h = min(_need_h, _sh - 60)
        _x = max(0, (_sw - _w) // 2)
        _y = max(0, min(40, (_sh - _h) // 4))
        try:
            root.state("normal")
        except Exception:
            pass
        root.geometry("%dx%d+%d+%d" % (_w, _h, _x, _y))
        root.minsize(min(920, _w), min(620, _h))
        try:
            sender.runlog("ui: screen=%dx%d(logical, dpi=%.0f x%.2f) req=%dx%d -> win=%dx%d"
                          % (_sw, _sh, _dpi, _scale, root.winfo_reqwidth(),
                             root.winfo_reqheight(), _w, _h))
        except Exception:
            pass
        root.after(300, self.check_login)
        self._log("就绪。先点「刷新会话列表」；没登录过就点「扫码登录」。")
        self.root.after(120, self._pump_ui)

    # ---------- 界面 ----------
    def _style(self):
        st = ttk.Style()
        for th in ("vista", "winnative", "clam"):
            try:
                st.theme_use(th)
                break
            except Exception:
                continue
        st.configure(".", font=FONT)
        st.configure("TButton", padding=(12, 5), font=FONT)
        st.configure("TCheckbutton", font=FONT)
        st.configure("TRadiobutton", font=FONT)
        st.configure("TEntry", padding=4)
        try:
            st.configure("Treeview", font=FONT_S, rowheight=28)
            st.configure("Treeview.Heading", font=FONT_S)
        except Exception:
            pass
        st.configure("TCombobox", padding=3)
        st.configure("Vertical.TScrollbar", width=12)

    def _card(self, parent, title=None, sub=None):
        """白底描边卡片。返回 (外壳, 内容容器)，由调用方决定 pack/grid"""
        outer = tk.Frame(parent, bg=C_CARD, highlightbackground=C_BORDER,
                         highlightcolor=C_BORDER, highlightthickness=1, bd=0)
        head = tk.Frame(outer, bg=C_CARD)
        head.pack(fill="x", padx=14, pady=(10, 6))
        if title:
            tk.Label(head, text=title, bg=C_CARD, fg=C_TITLE, font=FONT_B,
                     anchor="w").pack(side="left")
        self._card_head = head
        if sub:
            tk.Label(head, text=sub, bg=C_CARD, fg=C_SUB, font=FONT_S,
                     anchor="w").pack(side="right")
        inner = tk.Frame(outer, bg=C_CARD)
        inner.pack(fill="both", expand=True, padx=14, pady=(0, 13))
        return outer, inner, head

    def _mk_list(self, parent, height=1):
        lb = tk.Listbox(parent, selectmode="multiple", font=FONT, activestyle="none",
                        height=height, exportselection=False, bd=0,
                        bg="#ffffff", fg=C_TXT,
                        selectbackground="#d6e6ff", selectforeground=C_TXT,
                        highlightthickness=1, highlightbackground=C_BORDER,
                        highlightcolor="#9db8e0", relief="flat", selectborderwidth=0)
        sb = ttk.Scrollbar(parent, command=lb.yview)
        lb.configure(yscrollcommand=sb.set)
        lb.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y", padx=(2, 0))
        return lb

    def _mk_tree(self, parent):
        """两列列表：左昵称、右火花（状态放最右边，离名字远一点，好扫）"""
        tv = ttk.Treeview(parent, columns=("pick", "nick", "spark"), show="headings",
                          selectmode="extended", height=1)
        tv.heading("pick", text="")
        tv.heading("nick", text="昵称", anchor="w")
        tv.heading("spark", text="火花", anchor="e")
        tv.column("pick", anchor="center", width=34, minwidth=34, stretch=False)
        tv.column("nick", anchor="w", width=240, minwidth=90, stretch=True)
        tv.column("spark", anchor="e", width=88, minwidth=70, stretch=False)
        tv.tag_configure("off", foreground="#8b95a5")
        tv.tag_configure("unk", foreground="#b26a00")
        tv.tag_configure("odd", background="#f6f8fb")
        sb = ttk.Scrollbar(parent, command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        tv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y", padx=(2, 0))
        tv.bind("<Button-1>", self._on_tree_click, add="+")
        return tv

    def _on_tree_click(self, ev):
        """点最左边那一格 = 打勾；其余位置保持原生选择（Ctrl 加选 / Shift 连选）"""
        tv = self.tv_all
        try:
            if tv.identify_region(ev.x, ev.y) not in ("cell", "tree"):
                return None
            if tv.identify_column(ev.x) != "#1":
                return None
            iid = tv.identify_row(ev.y)
            nick = (getattr(self, "_tv_ids", {}) or {}).get(iid)
            if not nick:
                return "break"
            if nick in self._picked:
                self._picked.discard(nick)
            else:
                self._picked.add(nick)
            tv.set(iid, "pick", "☑" if nick in self._picked else "☐")
            self.lbl_shown.config(text="已勾选 %d 个　｜　显示 %d / 全部 %d"
                                  % (len(self._picked), len(self._shown), len(self.all_convs)))
        except Exception:
            return None
        return "break"

    def _build(self):
        # ================= 顶栏 =================
        head = tk.Frame(self.root, bg=C_HEAD)
        head.pack(fill="x")
        head_in = tk.Frame(head, bg=C_HEAD)
        head_in.pack(fill="x", padx=16, pady=11)
        tk.Label(head_in, text="续火花", bg=C_HEAD, fg="#ffffff",
                 font=FONT_T).pack(side="left")
        tk.Label(head_in, text="   每天一句话，把火花续上", bg=C_HEAD,
                 fg=C_HEAD_SUB, font=FONT_S).pack(side="left", pady=(6, 0))
        _ver = tk.Label(head_in, text=" v" + APP_VERSION + " ", bg="#2f3a4a",
                        fg="#ffffff", font=("Microsoft YaHei UI", 9, "bold"),
                        padx=6, pady=1)
        _ver.pack(side="left", padx=(12, 0), pady=(7, 0))
        try:
            self._img_gear = tk.PhotoImage(data=GEAR_B64)
        except Exception:
            self._img_gear = None
        kw = dict(command=self.open_settings, bg=C_HEAD_BTN, fg="#eef3fa",
                  activebackground="#3d4a5d", activeforeground="#ffffff",
                  relief="flat", bd=0, padx=12, pady=5, cursor="hand2", font=FONT)
        if self._img_gear is not None:
            self.btn_settings = tk.Button(head_in, text=" 设置", image=self._img_gear,
                                          compound="left", **kw)
        else:
            self.btn_settings = tk.Button(head_in, text="设置", **kw)
        self.btn_settings.pack(side="right")
        self.btn_now_top = tk.Button(head_in, text="立即续一次", command=self.do_send_now,
                                     bg=C_ACCENT, fg="#ffffff",
                                     activebackground=C_ACCENT_HI,
                                     activeforeground="#ffffff", relief="flat", bd=0,
                                     padx=14, pady=5, cursor="hand2", font=FONT_B)
        self.btn_now_top.pack(side="right", padx=(0, 10))

        # ================= 底部：操作条 + 状态条 =================
        bottom = tk.Frame(self.root, bg=C_BG)
        bottom.pack(side="bottom", fill="x")
        strip = tk.Frame(bottom, bg=C_STRIP, highlightbackground=C_BORDER,
                         highlightthickness=1, bd=0)
        strip.pack(side="bottom", fill="x")
        self.lbl_msg = tk.Label(strip, text="就绪", bg=C_STRIP, fg=C_STRIP_TXT,
                                font=FONT_S, anchor="w", justify="left", wraplength=980)
        self.lbl_msg.pack(side="left", fill="x", expand=True, padx=14, pady=7)
        strip.bind("<Configure>",
                   lambda e: self.lbl_msg.configure(wraplength=max(240, e.width - 32)))

        # ================= 主体：左（名单） + 右（账号/文案/定时） =================
        body = tk.Frame(self.root, bg=C_BG)
        body.pack(fill="both", expand=True, padx=14, pady=(12, 6))
        self._body = body
        body.columnconfigure(0, minsize=320)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        # —— 左：续火花对象（左边全部好友 / 右边已选名单） ——
        lcard, linner, lhead = self._card(body, "续火花对象")
        self.lbl_shown = tk.Label(lhead, text="", bg=C_CARD, fg=C_SUB, font=FONT_S)
        self.lbl_shown.pack(side="right")
        lcard.grid(row=0, column=1, sticky="nsew", padx=(12, 0))

        linner.columnconfigure(0, weight=3, minsize=240)
        linner.columnconfigure(1, weight=2, minsize=170)
        linner.rowconfigure(0, weight=1)

        leftbox = tk.Frame(linner, bg=C_CARD)
        leftbox.grid(row=0, column=0, sticky="nsew")

        top = tk.Frame(leftbox, bg=C_CARD)
        top.pack(fill="x", pady=(0, 7))
        tk.Label(top, text="搜索", bg=C_CARD, fg=C_SUB, font=FONT_S).pack(side="left")
        self.filter_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.filter_var, font=FONT_S).pack(
            side="left", padx=6, fill="x", expand=True)
        self.filter_var.trace_add("write", lambda *a: self._fill_all(quiet=True))
        ttk.Button(top, text="全选", width=6, command=self.sel_all).pack(side="right")
        ttk.Button(top, text="清空", width=6, command=self.clear_pick).pack(side="right", padx=(0, 4))

        flt = tk.Frame(leftbox, bg=C_CARD)
        flt.pack(fill="x", pady=(0, 7))
        self.var_filter = tk.StringVar(value="all")
        for val, txt in (("all", "全部"), ("on", "有火花"), ("off", "没有火花")):
            ttk.Radiobutton(flt, text=txt, value=val, variable=self.var_filter,
                            command=lambda: self._fill_all(quiet=True)).pack(
                                side="left", padx=(0, 9))

        lw = tk.Frame(leftbox, bg=C_CARD)
        lw.pack(fill="both", expand=True, pady=(0, 2))
        self.tv_all = self._mk_tree(lw)
        self._shown = []
        self._tv_ids = {}
        self._picked = set()

        rightbox = tk.Frame(linner, bg=C_CARD)
        rightbox.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self._linner, self._rightbox, self._lay_mode = linner, rightbox, "h"
        rhead = tk.Frame(rightbox, bg=C_CARD)
        rhead.pack(fill="x", pady=(0, 7))
        ttk.Button(rhead, text="加入", width=5, command=self.add_targets).pack(side="right")
        ttk.Button(rhead, text="移出", width=5, command=self.del_targets).pack(
            side="right", padx=(0, 4))
        self.lbl_sel = tk.Label(rhead, text="要续的名单（0 人）", bg=C_CARD,
                                fg=C_SUB, font=FONT_S, anchor="w")
        self.lbl_sel.pack(side="left", fill="x", expand=True)
        rw = tk.Frame(rightbox, bg=C_CARD)
        rw.pack(fill="both", expand=True, pady=(0, 2))
        self.lb_sel = self._mk_list(rw)
        self.lb_sel.configure(bg="#fafcff", width=10)

        # —— 右栏 ——
        rcol = tk.Frame(body, bg=C_BG)
        rcol.grid(row=0, column=0, sticky="nsew")
        rcol.columnconfigure(0, weight=1)

        # 左栏放进可滚动画布：窗口高度不够时可以滚，不会把下面的卡片切掉
        _lcv = tk.Canvas(rcol, bg=C_BG, highlightthickness=0, bd=0, width=330)
        _lsb = ttk.Scrollbar(rcol, orient="vertical", command=_lcv.yview)
        _lsb_state = {"on": False}
        _lcv.configure(yscrollcommand=_lsb.set)
        _lsb.pack(side="right", fill="y")
        _lcv.pack(side="left", fill="both", expand=True)
        rcol = tk.Frame(_lcv, bg=C_BG)
        _lwin = _lcv.create_window((0, 0), window=rcol, anchor="nw")
        rcol.bind("<Configure>",
                  lambda e: _lcv.configure(scrollregion=_lcv.bbox("all")))
        _lcv.bind("<Configure>",
                  lambda e: _lcv.itemconfigure(_lwin, width=e.width))

        def _wheel(ev, _c=_lcv):
            if _c.winfo_height() >= _c.winfo_reqheight():
                return
            _c.yview_scroll(-1 if getattr(ev, "delta", 0) > 0 else 1, "units")
        _lcv.bind("<Enter>", lambda e: _lcv.bind_all("<MouseWheel>", _wheel))
        _lcv.bind("<Leave>", lambda e: _lcv.unbind_all("<MouseWheel>"))
        def _tog_sb(*_a):
            need = rcol.winfo_reqheight() > _lcv.winfo_height() + 2
            try:
                if need and not _lsb_state["on"]:
                    _lsb.pack(side="right", fill="y", before=_lcv)
                    _lsb_state["on"] = True
                elif not need and _lsb_state["on"]:
                    _lsb.pack_forget()
                    _lsb_state["on"] = False
            except Exception:
                pass
        rcol.bind("<Configure>", _tog_sb, add="+")
        _lcv.bind("<Configure>", _tog_sb, add="+")
        self._lcanvas = _lcv

        # 账号
        acard, ainner, ahead = self._card(rcol, "账号")
        acard.pack(fill="x", pady=(0, 10))
        self.lbl_status = tk.Label(ainner, text="状态：未检测", bg=C_CARD, fg=C_BAD,
                                   font=FONT, anchor="w", justify="left", wraplength=330)
        self.lbl_status.pack(fill="x", pady=(0, 8))
        abt = tk.Frame(ainner, bg=C_CARD)
        abt.pack(fill="x")
        abt.columnconfigure(0, weight=1)
        abt.columnconfigure(1, weight=1)
        self.btn_refresh = ttk.Button(abt, text="刷新会话列表", command=self.do_refresh)
        self.btn_refresh.grid(row=0, column=0, sticky="ew", padx=(0, 5))
        ttk.Button(abt, text="扫码登录", command=self.do_login).grid(
            row=0, column=1, sticky="ew", padx=(5, 0))
        ttk.Button(abt, text="查看今天程序是否留过言", command=self.check_program).grid(
            row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))

        # 定时
        dcard, dinner, dhead = self._card(rcol, "定时")
        dcard.pack(fill="x", pady=(0, 10))
        self.var_auto = tk.BooleanVar(value=bool(self.cfg.get("auto")))
        ttk.Checkbutton(dinner, text="启用自动发送", variable=self.var_auto).pack(anchor="w")
        r1 = tk.Frame(dinner, bg=C_CARD)
        r1.pack(fill="x", pady=(8, 0))
        tk.Label(r1, text="每天", bg=C_CARD, fg=C_TXT, font=FONT).pack(side="left")
        self.var_time = tk.StringVar(value=norm_time(self.cfg.get("time")) or "09:30")
        _e = ttk.Entry(r1, textvariable=self.var_time, width=7, font=FONT)
        _e.pack(side="left", padx=6)
        _e.bind("<FocusOut>", self._fix_time)
        tk.Label(r1, text="执行", bg=C_CARD, fg=C_TXT, font=FONT).pack(side="left")
        r2 = tk.Frame(dinner, bg=C_CARD)
        r2.pack(fill="x", pady=(8, 0))
        tk.Label(r2, text="频率", bg=C_CARD, fg=C_TXT, font=FONT).pack(side="left")
        self.var_freq = tk.StringVar(value=self._freq_text(int(self.cfg.get("freq_days", 1))))
        ttk.Combobox(r2, textvariable=self.var_freq, width=8, state="readonly", font=FONT,
                     values=["每天", "每2天", "每3天", "每7天"]).pack(side="left", padx=6)
        r3 = tk.Frame(dinner, bg=C_CARD)
        r3.pack(fill="x", pady=(10, 0))
        r3.columnconfigure(0, weight=1)
        r3.columnconfigure(1, weight=1)
        ttk.Button(r3, text="应用定时", command=self.apply_schedule).grid(
            row=0, column=0, sticky="ew", padx=(0, 5))
        ttk.Button(r3, text="取消定时", command=self.remove_schedule).grid(
            row=0, column=1, sticky="ew", padx=(5, 0))
        _hint1 = tk.Label(dinner, text="到点只补今天还没发过的人（同一个对象每天最多一次）",
                          bg=C_CARD, fg=C_SUB, font=FONT_S, anchor="w", justify="left",
                          wraplength=300)
        _hint1.pack(fill="x", pady=(8, 0))
        _hint2 = tk.Label(dinner, text="开机后约 1~5 分钟自动检查：今天错过定时就补发（发过的跳过）",
                          bg=C_CARD, fg=C_SUB, font=FONT_S, anchor="w", justify="left",
                          wraplength=300)
        _hint2.pack(fill="x", pady=(2, 0))
        for _lbl in (_hint1, _hint2):
            _lbl.master.bind("<Configure>",
                             lambda e, _w=_lbl: _w.configure(wraplength=max(160, e.width - 34)),
                             add="+")

        # 文案例
        ccard, cinner, chead = self._card(rcol, "发送内容")
        ccard.pack(fill="x")
        self.var_msg = tk.StringVar(value=self.cfg.get("message", ""))
        ttk.Entry(cinner, textvariable=self.var_msg, font=("Microsoft YaHei UI", 11)).pack(fill="x")
        self.lbl_msg_hint = tk.Label(cinner, text="", bg=C_CARD, fg=C_SUB,
                                     font=FONT_S, anchor="w", justify="left")
        self.lbl_msg_hint.pack(fill="x", pady=(6, 0))
        self.lbl_msg_hint.master.bind(
            "<Configure>",
            lambda e, _w=self.lbl_msg_hint: _w.configure(
                wraplength=max(120, e.width - 30)), add="+")
        self._refresh_msg_hint()
        cbt = tk.Frame(cinner, bg=C_CARD)
        cbt.pack(fill="x", pady=(8, 0))
        cbt.columnconfigure(0, weight=1)
        cbt.columnconfigure(1, weight=1)
        ttk.Button(cbt, text="保存文案", command=self.save_msg).grid(
            row=0, column=0, sticky="ew", padx=(0, 5))
        self.btn_now = tk.Button(cbt, text="立即续一次", command=self.do_send_now,
                                 bg=C_ACCENT, fg="#ffffff", activebackground=C_ACCENT_HI,
                                 activeforeground="#ffffff", relief="flat", bd=0,
                                 padx=10, pady=5, cursor="hand2", font=FONT_B)
        self.btn_now.grid(row=0, column=1, sticky="ew", padx=(5, 0))

        # 这两个开关在「设置 → 发送」里，这里只保留变量，save_all 照旧能读
        self.var_skipman = tk.BooleanVar(value=bool(self.cfg.get("skip_after_manual", True)))
        self.root.bind("<Configure>", self._on_root_configure, add="+")

    # ---------- 小工具 ----------
    def _on_root_configure(self, event):
        """按窗口宽度自动切换右栏排法：宽的并排，窄的上下叠，任何分辨率都不留截断"""
        if getattr(event, "widget", None) is not self.root:
            return
        w = int(getattr(event, "width", 0) or 0)
        if w <= 1:
            return
        mode = "h" if w >= 1140 else "v"
        if getattr(self, "_lay_mode", None) == mode:
            return
        self._lay_mode = mode
        try:
            self._reflow(mode)
        except Exception as e:
            try:
                sender.runlog("reflow FAIL %r" % (e,))
            except Exception:
                pass

    def _reflow(self, mode):
        ln, rb = self._linner, self._rightbox
        if mode == "h":
            rb.grid_configure(row=0, column=1, sticky="nsew", padx=(8, 0), pady=(0, 0))
            ln.columnconfigure(0, weight=3, minsize=230)
            ln.columnconfigure(1, weight=2, minsize=168)
            ln.rowconfigure(0, weight=1)
            ln.rowconfigure(1, weight=0)
        else:
            rb.grid_configure(row=1, column=0, sticky="nsew", padx=(0, 0), pady=(10, 0))
            ln.columnconfigure(0, weight=1, minsize=200)
            ln.columnconfigure(1, weight=0, minsize=0)
            ln.rowconfigure(0, weight=3)
            ln.rowconfigure(1, weight=2)

    def _log(self, text, tone=None):
        """tone: info=蓝条(进行中) / ok=绿 / err=红 / None=普通灰条"""
        _c = {"info": ("#1f4d99", "#e8f0ff"),
              "ok": ("#1e6b3a", "#e9f7ee"),
              "warn": ("#8a5300", "#fff3dc"),
              "err": ("#a12a1a", "#ffecea")}.get(tone)

        def _apply():
            self.lbl_msg.config(text=text)
            if _c:
                self.lbl_msg.config(fg=_c[0], bg=_c[1])
            else:
                self.lbl_msg.config(fg=C_STRIP_TXT, bg=C_STRIP)
        self._ui(0, _apply)

    def check_login(self):
        self.lbl_status.config(text="状态：正在检查登录…", foreground="#7f8c8d")

        def apply(ok, why):
            if ok:
                self.lbl_status.config(text="状态：已登录（免扫码）", foreground="#1e8449")
            elif ok is None:
                # 浏览器被别的实例占着，不是登录失效——别吓人，也别弹框
                self.lbl_status.config(text="状态：后台正在跑，这次没检测", foreground="#7f8c8d")
                self._log("登录状态这次没检测：%s" % why)
            else:
                self.lbl_status.config(text="状态：登录已失效，请扫码登录", foreground="#c0392b")
                self._log("登录失效：" + why)
                if not self._alerted:
                    self._alerted = True
                    messagebox.showwarning(
                        "登录已失效",
                        "抖音那边已经不认这个登录态了。\n\n"
                        "原因：" + why + "\n\n"
                        "点「扫码登录」重新扫一次就好，扫完名单和定时都还在。")

        def job():
            # 后台守护/发送正在用浏览器（同一个 dy_profile 只能有一个实例），
            # 这时候去开浏览器必然 exitCode=21，检测也没意义，直接跳过
            try:
                if sender.lock_held():
                    self._ui(0, lambda: self.lbl_status.config(
                        text="状态：后台守护运行中（登录状态由后台维护）", foreground="#7f8c8d"))
                    self._ui(0, lambda: self._log("后台正在跑，登录状态这次不检测；要看详情点「看日志」。"))
                    return
            except Exception:
                pass
            if not sender.has_login():
                # 新机器第一次打开：没登录过不等于「失效」，别吓人也不用弹框
                self._ui(0, lambda: self.lbl_status.config(
                    text="状态：还没登录过，点「扫码登录」", foreground="#b9770e"))
                self._ui(0, lambda: self._log("还没扫码登录：先点「扫码登录」扫一次"))
                return
            try:
                ok, why = sender.check_alive()
            except Exception as e:
                ok, why = True, f"检查超时，按已登录处理（{e!r}）"
            self._ui(0, lambda: apply(ok, why))

        self._run_async(job)

    def _progress(self, title, subtitle=""):
        """过程弹窗：把每一步实时滚出来，不用再盯底部那行小字"""
        win = tk.Toplevel(self.root)
        win.title(title)
        win.geometry("680x430")
        win.configure(bg="#ffffff")
        tk.Label(win, text=title, bg="#ffffff", fg=C_TITLE,
                 font=FONT).pack(anchor="w", padx=16, pady=(14, 2))
        if subtitle:
            tk.Label(win, text=subtitle, bg="#ffffff", fg=C_SUB, font=FONT_S,
                     justify="left", wraplength=620).pack(anchor="w", padx=16, pady=(0, 8))
        wrap = tk.Frame(win, bg="#ffffff")
        wrap.pack(fill="both", expand=True, padx=16, pady=(0, 8))
        txt = tk.Text(wrap, wrap="word", font=FONT_S, bd=1, relief="solid",
                      bg="#fbfcfe", fg="#26313f", padx=10, pady=8,
                      highlightthickness=0)
        sb = ttk.Scrollbar(wrap, command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        txt.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        bar = tk.Frame(win, bg="#ffffff")
        bar.pack(fill="x", padx=16, pady=(0, 12))
        ttk.Button(bar, text="关闭", command=win.destroy).pack(side="right")
        win.bind("<Escape>", lambda e: win.destroy())

        for _t, _fg, _bg, _fn in (("info", "#1f4d99", "#eaf1ff", None),
                                  ("ok", "#1e6b3a", "#e9f7ee", None),
                                  ("warn", "#8a5300", "#fff3dc", None),
                                  ("err", "#a12a1a", "#ffecea", None),
                                  ("head", C_TITLE, "#ffffff", FONT_B),
                                  ("dim", "#78838f", "#ffffff", None)):
            try:
                txt.tag_configure(_t, foreground=_fg, background=_bg, font=_fn)
            except Exception:
                pass

        def log(msg, tone=None):
            def _add():
                try:
                    txt.insert("end", str(msg) + "\n", (tone,) if tone else ())
                    txt.see("end")
                except Exception:
                    pass
            self._ui(0, _add)
        return win, log

    def _ui(self, delay, fn):
        """跨线程改界面：主循环还没起来时先排队，别让线程直接抛 RuntimeError 崩掉"""
        try:
            self.root.after(delay, fn)
        except Exception:
            try:
                self._pending_ui.append(fn)
            except Exception:
                pass

    def _pump_ui(self):
        try:
            while self._pending_ui:
                fn = self._pending_ui.pop(0)
                try:
                    fn()
                except Exception:
                    pass
        except Exception:
            pass
        try:
            self.root.after(80, self._pump_ui)
        except Exception:
            pass

    def _run_async(self, job, done=None):
        def wrapper():
            try:
                job()
            except Exception as e:
                _m = str(e)
                if "Executable doesn't exist" in _m or "playwright" in _m.lower():
                    self._log("缺少浏览器内核：把整个分享包重新解压一份，别只拷 exe")
                    self._ui(0, lambda: messagebox.showerror(
                        "缺浏览器内核",
                        "程序自带的浏览器内核不在了（常见：只拷了 exe、或被杀毒软件删了文件）。\n\n"
                        "解决：把「抖音续火花-分享包.zip」整个重新解压，直接从文件夹里运行。"))
                else:
                    self._log(f"出错：{e}")
            finally:
                self._ui(0, lambda: setattr(self, "busy", False))
                if done:
                    self._ui(0, done)
        self.busy = True
        threading.Thread(target=wrapper, daemon=True).start()

    @staticmethod
    def _freq_text(d):
        return {1: "每天", 2: "每2天", 3: "每3天", 7: "每7天"}.get(int(d), "每天")

    @staticmethod
    def _freq_days(t):
        return {"每天": 1, "每2天": 2, "每3天": 3, "每7天": 7}.get(t, 1)

    def _fill_sel(self):
        self.lb_sel.delete(0, "end")
        for t in self.cfg.get("targets", []):
            self.lb_sel.insert("end", t)
        if not self.lb_sel.size():
            self.lb_sel.insert("end", "  还没选人")
            self.lb_sel.itemconfig(0, foreground="#9aa4b2")
        for i in range(self.lb_sel.size()):
            if i % 2:
                self.lb_sel.itemconfig(i, background="#f6f8fb")
        try:
            _n = len(self.cfg.get("targets") or [])
            self.lbl_sel.config(text="要续的名单（%d 人 · 约 %s）" % (_n, self._est_send(_n)))
        except Exception:
            pass

    @staticmethod
    def _est_send(n):
        """发送和核对都是「每人固定几秒」，人数越多越久——标出来，别让人等到怀疑卡死"""
        if not n:
            return "0 秒"
        _s = int(n * 3.5)
        return "不到 1 分钟" if _s < 60 else "%d 分 %d 秒" % (_s // 60, _s % 60)

    def _safe_status(self, text, color=None):
        try:
            if color:
                self.lbl_status.config(text=text, foreground=color)
            else:
                self.lbl_status.config(text=text)
        except Exception:
            pass

    def _fill_all(self, quiet=False):
        """把会话列表填进左边的框
        注意：sender.fetch_conversations() 返回的是 **字符串**，形如
        "某某 | 141 | 25分钟前 | [内容]"，不是字典（以前这里按字典取过 nick，
        结果每行都抛 AttributeError，被 _run_async 吞掉，界面就永远是空的）。
        """
        try:
            for _iid in self.tv_all.get_children():
                self.tv_all.delete(_iid)
            self._shown = []
            self._tv_ids = {}
            cfg = self.cfg
            kw = (self.filter_var.get() or "").strip().lower()
            flt = self.var_filter.get() if hasattr(self, "var_filter") else "all"
            n_all = n_on = n_off = n_unk = 0
            for r in self.all_convs:
                if isinstance(r, dict):
                    raw = str(r.get("raw") or "")
                    nick = str(r.get("nick") or sender._clean_nick(raw))
                else:
                    raw = str(r)
                    nick = sender._clean_nick(raw)
                if not nick:
                    continue
                if nick == cfg.get("self_name"):
                    continue
                is_grp = sender.is_group(nick, cfg)
                st, label = spark_state(raw)
                n_all += 1
                if st == "on":
                    n_on += 1
                elif st in ("off", "none"):
                    n_off += 1
                else:
                    n_unk += 1
                if flt == "on" and st != "on":
                    continue
                if flt == "off" and st not in ("off", "none"):
                    continue
                if kw and kw not in nick.lower():
                    continue
                spark_txt = label or ("没读到" if st == "unknown" else "无火花")
                if is_grp:
                    spark_txt = "群 · " + spark_txt
                nick_txt = nick + ("   ✓" if nick in cfg.get("targets", []) else "")
                _tags = []
                if st in ("off", "none"):
                    _tags.append("off")
                elif st == "unknown":
                    _tags.append("unk")
                if len(self._shown) % 2:
                    _tags.append("odd")
                _iid = "r%d" % len(self._shown)
                self.tv_all.insert("", "end", iid=_iid,
                                   values=("☑" if nick in getattr(self, "_picked", set()) else "☐",
                                           nick_txt, spark_txt),
                                   tags=tuple(_tags))
                self._tv_ids[_iid] = nick
                self._shown.append(nick)
            if not self._shown:
                self.tv_all.insert("", "end", iid="ph",
                                   values=("", "  没读到会话，点「刷新会话列表」重试", ""))
            try:
                self.lbl_shown.config(text="显示 %d / 全部 %d" % (len(self._shown), n_all))
            except Exception:
                pass
            if not quiet:
                if n_unk:
                    self._log("显示 %d 个｜全部 %d（有火花 %d / 没有火花 %d / 没读到 %d）"
                              "　—　有 %d 行火花那一列压根没取到，点「刷新会话列表」再来一次"
                              % (len(self._shown), n_all, n_on, n_off, n_unk, n_unk),
                              tone="err" if n_unk * 4 >= max(1, n_all) else "info")
                else:
                    self._log("显示 %d 个（含群聊）｜全部 %d（有火花 %d / 没有火花 %d）"
                              % (len(self._shown), n_all, n_on, n_off), tone="ok")
        except Exception as e:
            sender.runlog("fill_all FAIL %r" % (e,))
            self._log("列表没显示出来：%s" % (str(e)[:60],))

    def sel_all(self):
        for _iid in self.tv_all.get_children():
            _n = (self._tv_ids or {}).get(_iid)
            if _n:
                self._picked.add(_n)
                self.tv_all.set(_iid, "pick", "☑")
        self.tv_all.selection_set(self.tv_all.get_children())
        self.lbl_shown.config(text="已勾选 %d 个　｜　显示 %d / 全部 %d"
                              % (len(self._picked), len(self._shown), len(self.all_convs)))
        self._log("已勾选 %d 个，点「添加 →」加入名单" % len(self._picked), tone="info")

    def clear_pick(self):
        self._picked.clear()
        for _iid in self.tv_all.get_children():
            try:
                self.tv_all.set(_iid, "pick", "☐")
            except Exception:
                pass
        self.tv_all.selection_remove(self.tv_all.selection())
        self._fill_all(quiet=True)
        self._log("已清空勾选")

    # ---------- 动作 ----------
    def do_login(self):
        if self.busy:
            return
        self._log("正在打开浏览器窗口，请扫码…")

        def job():
            ok = sender.login(on_log=self._log)
            self._ui(0, lambda: self.lbl_status.config(
                text="状态：已登录" if ok else "状态：未登录",
                foreground="#1e8449" if ok else "#c0392b"))
            if ok:
                self._alerted = False
                self._log("登录成功")
                self.do_refresh()
        self._run_async(job)

    def do_refresh(self):
        if self.busy:
            return
        if not sender.acquire_lock():
            if not self._busy_dialog("后台正在忙", "后台正在发送/核对，刷新要跟它抢浏览器。"):
                return
        self._log("正在读取会话列表…（进度看底部状态栏）", tone="info")
        try:
            self.btn_refresh.config(text="正在读取…", state="disabled")
        except Exception:
            pass
        self._safe_status("状态：正在读取会话列表…", "#b9770e")
        _t0 = time.time()

        def _step(msg):
            _m = str(msg).replace("\n", " ").strip()
            if not _m:
                return
            self._ui(0, lambda: self._safe_status("状态：正在读取… " + _m[-46:], "#b9770e"))

        def job():
            try:
                rows = sender.fetch_conversations(on_log=_step)
                self.all_convs = rows
                _dt = max(1, int(round(time.time() - _t0)))
                self._ui(0, self._fill_all)
                self._ui(0, lambda: self._safe_status(
                    "状态：已登录 · 会话 %d 个（用时 %d 秒）" % (len(rows), _dt), "#1e8449"))
                self._ui(0, lambda: self._log(
                    "✅ 会话列表读取完成：%d 个，用时 %d 秒" % (len(rows), _dt), tone="ok"))
            except Exception as e:
                sender.runlog("refresh FAIL %r" % (e,))
                self._ui(0, lambda: self._safe_status("状态：读取失败，看日志", "#c0392b"))
                self._ui(0, lambda: self._log("读取失败：%s" % (str(e)[:70],), tone="err"))
            finally:
                sender.release_lock()
                self._ui(0, lambda: self.btn_refresh.config(
                    text="刷新会话列表", state="normal"))
        self._run_async(job)

    def add_targets(self):
        added = 0
        _names = list(getattr(self, "_picked", set()) or []) or \
            [((getattr(self, "_tv_ids", {}) or {}).get(_i)) for _i in self.tv_all.selection()]
        for nick in _names:
            if nick and nick not in self.cfg["targets"]:
                self.cfg["targets"].append(nick)
                added += 1
        self._fill_sel()
        self.save_all(quiet=True)
        self._fill_all()
        self._log(f"加入 {added} 个，名单共 {len(self.cfg['targets'])} 个")

    def del_targets(self):
        picks = [self.lb_sel.get(i) for i in self.lb_sel.curselection()]
        picks = [p for p in picks if p in self.cfg["targets"]]
        if not picks:
            self._log("先在右边选中要移除的人")
            return
        self.cfg["targets"] = [t for t in self.cfg["targets"] if t not in picks]
        self._fill_sel()
        self.save_all(quiet=True)
        if self.all_convs:
            self._fill_all()
        self._log(f"移除 {len(picks)} 个，名单共 {len(self.cfg['targets'])} 个")

    def _refresh_msg_hint(self):
        """主界面那句提示：池子里有几条、当前按哪种方式发"""
        try:
            pool = [str(x).strip() for x in (self.cfg.get("msg_pool") or []) if str(x).strip()]
            mode = ("按时段" if self.cfg.get("msg_hourly")
                    else ("文案池随机" if self.cfg.get("msg_pool_on") else "同一句"))
            if mode == "同一句":
                txt = "所有人同一句 · 池里 %d 句" % len(pool)
            else:
                txt = "%s · 池里 %d 句" % (mode, len(pool))
            if getattr(self, "lbl_msg_hint", None) is not None:
                self.lbl_msg_hint.config(text=txt)
        except Exception:
            pass

    def save_msg(self):
        """保存主界面这句：既当默认文案，也追加进随机文案池（去重）"""
        msg = str(self.var_msg.get() or "").strip()
        if not msg:
            self._log("文案是空的，没保存")
            return
        self.cfg["message"] = msg
        pool = [str(x).strip() for x in (self.cfg.get("msg_pool") or []) if str(x).strip()]
        if msg in pool:
            self._log("已保存（池子里本来就有这句，没重复加）")
        else:
            pool.append(msg)
            if len(pool) > 300:
                pool = pool[-300:]
            self.cfg["msg_pool"] = pool
            self._log("已保存：默认文案 + 文案池第 %d 句「%s」" % (len(pool), msg[:20]))
        self.save_all(quiet=True)
        self._refresh_msg_hint()

    def save_all(self, quiet=False):
        # GUI 的 self.cfg 是启动时的快照；后台 daemon 一直在往 config.json 写运行态
        # （send_log / sent_today / last_*）。直接整份写回会把后台刚写的记录抹掉，
        # 所以写之前先把这些字段从磁盘合并回来。2.5.11 修。
        try:
            _fresh = sender.load_config()
            for _k in ("send_log", "sent_today", "sent_today_date", "last_run", "last_sched",
                       "last_progress", "last_manual", "last_msg_today", "last_msg_date",
                       "login_alert_date", "watchdog_last"):
                if _k in _fresh:
                    self.cfg[_k] = _fresh[_k]
        except Exception as e:
            sender.runlog("save_all merge FAIL %r" % (e,))
        self.cfg["message"] = self.var_msg.get().strip()
        self.cfg["auto"] = bool(self.var_auto.get())
        _nt = norm_time(self.var_time.get())
        if _nt:
            self.var_time.set(_nt)
        self.cfg["time"] = _nt or self.var_time.get().strip()
        self.cfg["skip_after_manual"] = bool(self.var_skipman.get())
        self.cfg["freq_days"] = self._freq_days(self.var_freq.get())
        sender.save_config(self.cfg)
        if not quiet:
            self._log("配置已保存到 config.json")

    def _pythonw(self):
        pw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        return pw if os.path.exists(pw) else sys.executable

    def _make_bat(self):
        bat = os.path.join(HERE, "_scheduled.bat")
        with open(bat, "w", encoding="gbk", errors="ignore", newline="") as f:
            f.write("@echo off\r\n")
            f.write('cd /d "%~dp0"\r\n')
            if getattr(sys, "frozen", False):
                f.write('"%~dp0%s" --scheduled\r\n' % os.path.basename(sys.executable))
            else:
                f.write(f'"{self._pythonw()}" "%~dp0sender.py" --scheduled\r\n')
        return bat

    def _startup_dir(self):
        d = os.path.join(os.environ.get("APPDATA", ""),
                         "Microsoft", "Windows", "Start Menu", "Programs", "Startup")
        return d if os.path.isdir(d) else None

    def _catchup_path(self):
        d = self._startup_dir()
        if not d:
            return None
        return os.path.join(d, "抖音续火花补跑.vbs")

    def _make_catchup(self, bat):
        """把补跑脚本放进启动文件夹：登录后等 2 分钟跑一次，脚本自己判断今天发过没"""
        p = self._catchup_path()
        if not p:
            self._log("找不到启动文件夹，开机补跑未开启")
            return
        try:
            exe = sys.executable if getattr(sys, "frozen", False) else ""
            if not exe:
                return
            with open(p, "w", encoding="utf-16", newline="") as f:
                f.write('On Error Resume Next\r\n')
                f.write('WScript.Sleep 120000\r\n')
                f.write('CreateObject("WScript.Shell").Run """" & "%s" & """ --scheduled", 0, False\r\n'
                        % exe)
            self._log("开机补跑已开启：开机登录 2 分钟后自动补一次（发过就跳过）")
        except Exception as e:
            self._log(f"开机补跑写入失败：{e!r}")

    def _fix_time(self, event=None):
        t = norm_time(self.var_time.get())
        if t:
            self.var_time.set(t)

    def apply_schedule(self):
        raw = self.var_time.get().strip()
        t = norm_time(raw)
        if not t:
            messagebox.showerror("时间看不懂", "「%s」认不出来。\n填 11:30、1130、930 都行，我自动补零。" % raw)
            return
        if t != raw:
            self.var_time.set(t)
        if not self.cfg.get("targets"):
            messagebox.showwarning("名单为空", "先把要续的人加到右边名单里")
            return
        self.var_auto.set(True)
        self.save_all(quiet=True)
        subprocess.run(f'schtasks /delete /tn "{TASK_NAME}" /f', shell=True,
                       capture_output=True, text=True, encoding="gbk", errors="ignore")
        _tok, _tmsg = self._install_time_task(t)
        if not _tok:
            self._log("计划任务没建成：%s" % (_tmsg,))
        if self.cfg.get("bg_enabled"):
            self._install_daemon_boot()
            self._ensure_daemon_running()
            tail = "后台守护已启动，开机自动接管，窗口关掉也会发。"
        else:
            tail = ("没有后台常驻，靠系统计划任务到点自己跑一次，跑完就退出。\n"
                    "（想要更稳的「开着就一直盯着」，去 设置 → 稳定性 勾上后台常驻。）")
        self._log(f"定时已生效：{self.var_freq.get()} {t} 自动续 {len(self.cfg['targets'])} 个对象")
        messagebox.showinfo("已设置", f"{self.var_freq.get()} {t} 自动续火花\n\n"
                                      f"对象 {len(self.cfg['targets'])} 个\n"
                                      f"频率：{self.var_freq.get()}\n\n{tail}")

    def remove_schedule(self):
        r = subprocess.run(f'schtasks /delete /tn "{TASK_NAME}" /f', shell=True,
                           capture_output=True, text=True, encoding="gbk", errors="ignore")
        _cp = self._catchup_path()
        if _cp and os.path.exists(_cp):
            try:
                os.remove(_cp)
            except Exception:
                pass
        self.var_auto.set(False)
        self.save_all(quiet=True)
        self._log("定时已取消" if r.returncode == 0 else "本来就没有定时任务")

    def _install_time_task(self, t):
        """按「每天 HH:MM」建一条系统计划任务：到点跑一次 --scheduled 就退出。
        这条不需要后台常驻，也不需要开机自启，是「不许常驻」用户的正经定时方案。"""
        # 以前是用 schtasks + 一个 .bat 去跑：bat 里带中文 exe 名，控制台代码页不是 936 的机器上
        # 直接「找不到文件」，任务到点就退出码 1 —— 用户看到的就是「过了定时没发」。
        # 现在改成 PowerShell 直接建任务、动作就是 exe 本身，全走 Unicode，不再有代码页问题。
        try:
            mo = max(1, int(self.cfg.get("freq_days") or 1))
        except Exception:
            mo = 1
        try:
            hh, mm = [int(x) for x in t.split(":")]
        except Exception:
            return False, "时间看不懂"
        if getattr(sys, "frozen", False):
            act_exe = sys.executable
            act_arg = "--scheduled"
            workdir = os.path.dirname(sys.executable)
        else:
            act_exe = self._pythonw()
            act_arg = '"%s" app.py --scheduled' % HERE
            workdir = HERE
        ps = (
            "$ErrorActionPreference='Stop';"
            "try { Unregister-ScheduledTask -TaskName '%(tn)s' -Confirm:$false "
            "-ErrorAction SilentlyContinue } catch {};"
            "$a = New-ScheduledTaskAction -Execute '%(exe)s' -Argument '%(arg)s' "
            "-WorkingDirectory '%(wd)s';"
            "$t = New-ScheduledTaskTrigger -Daily -At '%(hh)02d:%(mm)02d' "
            "-DaysInterval %(mo)d;"
            "$s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries "
            "-DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew "
            "-ExecutionTimeLimit (New-TimeSpan -Minutes 40);"
            "Register-ScheduledTask -TaskName '%(tn)s' -Action $a -Trigger $t "
            "-Settings $s -Force | Out-Null; 'OK'"
        ) % {"tn": TASK_NAME, "exe": act_exe.replace("'", "''"),
             "arg": act_arg.replace("'", "''"), "wd": workdir.replace("'", "''"),
             "hh": hh, "mm": mm, "mo": mo}
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                                "-Command", ps],
                               capture_output=True, text=True, timeout=90,
                               creationflags=0x08000000)
            ok = (r.returncode == 0) and ("OK" in (r.stdout or ""))
            sender.runlog("schedule: 计划任务 rc=%s %s"
                          % (r.returncode, ((r.stdout or r.stderr or "").strip())[:160]))
            if ok:
                sender.relax_task_power(TASK_NAME)
                try:
                    _old_bat = os.path.join(HERE, "_scheduled.bat")
                    if os.path.exists(_old_bat):
                        os.remove(_old_bat)
                except Exception:
                    pass
            return ok, ((r.stdout or r.stderr or "").strip()[:160])
        except Exception as e:
            sender.runlog("schedule FAIL " + repr(e))
            return False, repr(e)

    def _install_daemon_boot(self):
        """把守护进程挂到启动文件夹（登录就起，不需要管理员）"""
        try:
            startup = self._startup_dir()
            os.makedirs(startup, exist_ok=True)
            vbs = os.path.join(startup, "抖音续火花守护.vbs")
            exe = sys.executable if getattr(sys, "frozen", False) else ""
            if not exe:
                return
            code = (
                'On Error Resume Next\r\n'
                'CreateObject("WScript.Shell").Run """" & "%s" & """ --daemon", 0, False\r\n'
            ) % exe
            with open(vbs, "w", encoding="utf-16", newline="") as f:
                f.write(code)
        except Exception as e:
            self._log("安装守护失败：" + str(e)[:80])

    def _ensure_daemon_running(self):
        """现在就把守护拉起来（如果还没在跑）
        用 start 彻底脱离父进程句柄，否则 Edge 起来会因为继承句柄/prof 冲突秒退
        """
        try:
            if not getattr(sys, "frozen", False):
                return
            if sender._daemon_alive():
                return
            subprocess.Popen(
                ['powershell', '-NoProfile', '-WindowStyle', 'Hidden',
                 '-Command',
                 'Start-Process -FilePath "%s" -ArgumentList --daemon -WindowStyle Hidden'
                 % sys.executable],
                creationflags=0x08000000,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, close_fds=True)
        except Exception:
            pass

    def _kill_daemon(self):
        """把常驻进程停掉（用户取消授权时立刻生效）"""
        try:
            pid = int(open(sender.DPID_PATH, encoding="utf-8").read().strip())
        except Exception:
            return
        try:
            subprocess.run(["taskkill", "/PID", str(pid), "/F"],
                           capture_output=True, creationflags=0x08000000)
            self._log("后台进程已停止（pid %d）" % pid)
        except Exception as e:
            self._log("停止后台失败：%r" % (e,))

    def _remove_catchup(self):
        p = self._catchup_path()
        if p and os.path.exists(p):
            try:
                os.remove(p)
            except Exception:
                pass

    def _apply_background(self, on):
        """用户点「允许/不允许后台常驻」后立刻落地，不用重启"""
        if on:
            self._install_daemon_boot()
            self._ensure_daemon_running()
            try:
                sender.ensure_watchdog()
            except Exception as e:
                self._log("看门狗没装上：%r" % (e,))
            self._log("已允许后台常驻：开机自启 + 守护进程已开启")
        else:
            self._set_autostart(False)
            try:
                sender.remove_watchdog()
            except Exception:
                pass
            self._remove_catchup()
            self._kill_daemon()
            self._log("已取消后台常驻：自启、看门狗、守护进程都撤了，只剩手动和计划任务")

    def open_log(self):
        """用记事本打开 _run.log，直接跳到最新一行"""
        path = sender.RUNLOG_PATH
        if not os.path.exists(path):
            messagebox.showinfo("还没有日志", "程序还没写过日志。\n\n跑一次发送或稍等一分钟就有了。")
            return
        try:
            subprocess.Popen(["notepad.exe", path], close_fds=True)
            self._log("已打开日志：" + path)
        except Exception as e:
            try:
                os.startfile(path)
            except Exception:
                messagebox.showerror("打不开日志", "%s\n\n%s" % (path, e))

    # ---------- 设置 ----------
    def _startup_vbs(self):
        d = self._startup_dir()
        return os.path.join(d, "抖音续火花守护.vbs") if d else ""

    def _autostart_on(self):
        p = self._startup_vbs()
        return bool(p) and os.path.exists(p)

    def _set_autostart(self, on):
        if on:
            self._install_daemon_boot()
            return self._autostart_on()
        p = self._startup_vbs()
        if p and os.path.exists(p):
            try:
                os.remove(p)
            except Exception as e:
                self._log("关开机自启失败：%r" % (e,))
        return self._autostart_on()

    def open_changelog(self):
        """打开程序目录下的 CHANGELOG.md（完整版本历史）"""
        p = os.path.join(HERE, "CHANGELOG.md")
        if not os.path.exists(p):
            messagebox.showinfo("没有变更记录", "程序目录下没有 CHANGELOG.md。")
            return
        try:
            subprocess.Popen(["notepad.exe", p], close_fds=True)
        except Exception:
            try:
                os.startfile(p)
            except Exception as e:
                messagebox.showerror("打不开", "没能打开变更记录：%r" % (e,))

    def _export_config(self):
        import shutil
        try:
            name = "config_backup_%s.json" % datetime.now().strftime("%Y%m%d_%H%M%S")
            dst = os.path.join(HERE, name)
            shutil.copy2(sender.CONFIG_PATH, dst)
            self._log("配置已备份：" + name)
            messagebox.showinfo("备份好了", "配置备份到：\n%s\n\n名单、文案、时间都在里面，"
                                        "换电脑时把它改回 config.json 就行。" % dst)
        except Exception as e:
            messagebox.showerror("备份失败", repr(e))

    def _open_folder(self):
        try:
            os.startfile(HERE)
        except Exception as e:
            messagebox.showerror("打不开文件夹", "%s\n\n%s" % (HERE, e))

    SETTINGS_TEXTS = [
        "发送前先翻聊天记录核对一遍（慢一点，只补今天真没发的人）",
        "开机自动启动后台（登录 Windows 后自动接管，不用开窗口）",
        "装一个每 15 分钟的看门狗（后台万一挂了有人兜底）",
        "发送失败时存一张现场截图到 dy_shots（排查用，平时不存）",
        "从下面的文案池里随机挑一条发（防止天天一模一样）",
        "看门狗和后台都是「发过就跳过」，不会重复打扰对方。",
    ]

    def _apply_src(self):
        """三选一：只让当前选中的那块可编辑，另外两块置灰"""
        try:
            mode = self._v_src.get()
        except Exception:
            return
        on_pool = (mode == "pool")
        on_hour = (mode == "hourly")
        try:
            self._pool_txt.config(state="normal" if on_pool else "disabled")
        except Exception:
            pass
        try:
            self._hour_txt.config(state="normal" if on_hour else "disabled")
        except Exception:
            pass
        for w, on in ((self.btn_gen, on_pool), (self._e_gen, on_pool),
                      (self.btn_hour_rand, on_hour), (self.btn_hour_reset, on_hour),
                      (self.btn_hour_try, on_hour)):
            try:
                w.config(state="normal" if on else "disabled")
            except Exception:
                pass
        try:
            self._e_gen.config(state="readonly" if on_pool else "disabled")
        except Exception:
            pass
        try:
            self.cb_hour.config(state="readonly" if on_hour else "disabled")
        except Exception:
            pass
        try:
            # 只有「池子/时段」才有得挑；单一默认文案时这一项没意义，置灰
            self._spread_row._cb.state(
                ["!disabled"] if (on_pool or on_hour) else ["disabled"])
        except Exception:
            pass

    def _gen_msg(self):
        """随机拼一条文案放到只读框里，想用再点「存进文案池」"""
        try:
            m = sender.random_message()
        except Exception as e:
            self._log("生成文案失败：%r" % (e,), "err")
            return
        self.var_gen.set(m)
        self.btn_pool_add.config(state="normal")

    def _hour_text(self):
        """告诉用户现在属于哪一段，以及那一段有多少句"""
        try:
            k = sender._hour_key()
            span = {"早": "05–08", "上午": "08–11", "午": "11–14",
                    "下午": "14–18", "晚": "18–23", "深夜": "23–05"}[k]
            n = len(sender.MSG_BY_HOUR[k])
            return "现在 %s · %s（%s 点），这一段有 %d 句" % (
                time.strftime("%H:%M"), k, span, n)
        except Exception:
            return "现在 %s" % time.strftime("%H:%M")

    def _gen_hourly(self):
        """按当前时段抽一句（分时段专用，和随机文案互不影响）"""
        try:
            m = sender.hourly_message()
        except Exception as e:
            self._log("生成失败：%r" % (e,), "err")
            return
        self.var_gen2.set(m)
        self.btn_pool_add2.config(state="normal")

    def _hour_lines(self):
        """读当前那个 Text 里的每一行"""
        return [x.strip() for x in
                self._hour_txt.get("1.0", "end").splitlines() if x.strip()]

    def _hour_flush(self):
        """把 Text 里改过的内容收回内存（切段、保存前都要先调）"""
        if getattr(self, "_hour_txt", None) is None:
            return
        self._hour_data[self._hour_cur] = self._hour_lines()

    def _hour_load(self, key):
        self._hour_cur = key
        if getattr(self, "_hour_txt", None) is None:
            return
        # 置灰状态下不能写，先临时解锁
        try:
            self._hour_txt.config(state="normal")
        except Exception:
            pass
        self._hour_txt.delete("1.0", "end")
        self._hour_txt.insert("1.0", "\n".join(self._hour_data.get(key) or []))
        try:
            self._apply_src()
        except Exception:
            pass
        _span = {"早": "05–08", "上午": "08–11", "午": "11–14",
                 "下午": "14–18", "晚": "18–23", "深夜": "23–05"}.get(key, "")
        _now = (key == sender._hour_key())
        self.lbl_hour.config(text="「%s」%s 点 · %d 句 · %s" % (
            key, _span, len(self._hour_data.get(key) or []),
            "现在 %s 就是这段" % time.strftime("%H:%M") if _now else
            "现在 %s 属「%s」" % (time.strftime("%H:%M"), sender._hour_key())))

    def _hour_switch(self, _e=None):
        self._hour_flush()
        self._hour_load(self.var_hour.get())

    def _hour_try(self):
        """按当前钟点抽一句，先给用户看看大概会发什么"""
        try:
            self._hour_flush()
            msg = sender.hourly_message(cfg=self.cfg)
        except Exception as e:
            try:
                self.lbl_try.config(text="抽不出来：%r" % (e,), foreground="#c0392b")
            except Exception:
                pass
            return
        try:
            self.lbl_try.config(text="到点大致会发：%s" % msg, foreground="#0e9f6e")
        except Exception:
            pass

    def _hour_add_random(self):
        """从内置库抽一句加进当前时段（已经有的就再抽，最多试 12 次）"""
        k = self._hour_cur
        cur = self._hour_lines()
        pick = None
        for _ in range(12):
            cand = sender.random.choice(sender.MSG_BY_HOUR[k])
            if cand not in cur:
                pick = cand
                break
        if pick is None:
            pick = sender.random.choice(sender.MSG_BY_HOUR[k])
        if cur:
            self._hour_txt.insert("end", "\n" + pick)
        else:
            self._hour_txt.insert("1.0", pick)
        self._hour_txt.see("end")
        self._hour_flush()
        self._hour_load(k)

    def _hour_reset(self):
        """把当前时段恢复成内置的 12 句"""
        k = self._hour_cur
        self._hour_data[k] = list(sender.MSG_BY_HOUR[k])
        self._hour_load(k)

    def _pool_add(self, var=None, btn=None):
        """把生成的那条追加进文案池（去重），真正落盘还得点「保存」"""
        var = var if var is not None else self.var_gen
        btn = btn if btn is not None else self.btn_pool_add
        m = (var.get() or "").strip()
        if not m:
            return
        txt = getattr(self, "_pool_txt", None)
        if txt is None:
            return
        cur = txt.get("1.0", "end").strip()
        lines = [x.strip() for x in cur.splitlines() if x.strip()]
        if m in lines:
            self._log("「%s」已经在池子里了" % m, "warn")
            var.set("")
            btn.config(state="disabled")
            return
        if cur:
            txt.insert("end", "\n" + m)
        else:
            txt.insert("1.0", m)
        txt.see("end")
        var.set("")
        btn.config(state="disabled")
        self._log("已加进文案池（共 %d 条）。记得点右下角「保存」才生效。" % (len(lines) + 1), "ok")

    def _settings_size(self):
        """按当前 DPI/字体量出设置窗口该多大，保证每个字都露得出来"""
        import tkinter.font as tkfont
        try:
            f10 = tkfont.Font(font=FONT)
            _texts = list(self.SETTINGS_TEXTS) + [
                "程序目录：" + HERE,
                "配置文件：" + sender.CONFIG_PATH,
                "运行日志：" + sender.RUNLOG_PATH,
            ]
            longest = max(f10.measure(t) for t in _texts)
        except Exception:
            longest = 560
        w = int(min(1040, max(760, longest + 190)))
        # 高度跟着屏幕走：1080p 上给 700，2K/4K 上最多 820，别超出屏幕
        try:
            _sh = self.root.winfo_screenheight()
        except Exception:
            _sh = 1000
        h = int(min(820, max(660, _sh * 0.68)))
        return w, h

    def _check_row(self, parent, text, var, wrap, on_change=None):
        """复选框 + 会自动换行的文字
        （ttk.Checkbutton 不支持 wraplength，只能拿一个空复选框 + Label 拼，点字也能勾）"""
        row = ttk.Frame(parent)
        cb = ttk.Checkbutton(row, variable=var,
                             command=(lambda: on_change() if on_change else None))
        cb.pack(side="left", anchor="n")
        row._cb = cb
        lab = ttk.Label(row, text=text, font=FONT, wraplength=wrap, justify="left")
        lab.pack(side="left", anchor="w", padx=(2, 0))

        def _toggle(_e=None):
            if "disabled" in cb.state():
                return "break"
            var.set(not var.get())
            if on_change:
                on_change()
            return "break"
        lab.bind("<Button-1>", _toggle)
        lab.bind("<Enter>", lambda e: lab.configure(cursor="hand2"))
        return row

    def open_settings(self):
        """设置窗口：发送节奏、文案池、稳定性开关、维护工具"""
        cfg = self.cfg
        win = tk.Toplevel(self.root)
        win.title("设置 · 续火花  v" + APP_VERSION)
        # 宽度按真实字体量出来：150% 缩放下写死 600 会把标签和按钮切掉（用户已投诉）
        _W, _H = self._settings_size()
        wrap = max(360, _W - 170)
        # 先按宽度量个初值，真正尺寸等内容摆完再按「最高的那一页」定
        try:
            self.root.update_idletasks()
            # 位置一律相对主窗口算：主窗口自己一定在屏内，设置窗比主窗口小，
            # 钳在主窗口范围里就一定不会被推到屏幕外（150% 缩放下坐标是逻辑像素，
            # 直接和 winfo_screenwidth 混算会算错，之前就因此把按钮挤出了屏幕）
            _rx, _ry = self.root.winfo_rootx(), self.root.winfo_rooty()
            _rw, _rh = self.root.winfo_width(), self.root.winfo_height()
            _x = _rx + max(0, (_rw - _W) // 2)
            _y = _ry + 20
            _x = max(_rx, min(_x, _rx + _rw - _W - 10))
            _y = max(_ry, min(_y, _ry + _rh - 240))
            win.geometry("+%d+%d" % (_x, _y))
        except Exception:
            pass
        try:
            win.iconphoto(False, tk.PhotoImage(data=GEAR_B64))
        except Exception:
            pass

        # 底部按钮必须先占位（side="bottom"），否则 Notebook 的 expand 会把它挤出窗口
        ttk.Separator(win, orient="horizontal").pack(side="bottom", fill="x")
        bar = ttk.Frame(win)
        bar.pack(side="bottom", fill="x", padx=12, pady=(6, 12))

        nb = ttk.Notebook(win)
        nb.pack(fill="both", expand=True, padx=12, pady=(12, 4))
        self._settings_win = win
        self._settings_nb = nb

# ---------------- 发送 ----------------
        t1 = ttk.Frame(nb, padding=16)
        nb.add(t1, text="  发送  ")
        t1.columnconfigure(0, weight=1)

        ttk.Label(t1, text="两个人之间隔多久（秒）", font=FONT).grid(row=0, column=0, sticky="w")
        rowg = ttk.Frame(t1)
        rowg.grid(row=1, column=0, sticky="w", pady=(4, 0))
        v_gap_min = tk.IntVar(value=int(cfg.get("gap_min") or 2))
        v_gap_max = tk.IntVar(value=int(cfg.get("gap_max") or 4))
        ttk.Spinbox(rowg, from_=1, to=120, width=5, textvariable=v_gap_min).pack(side="left")
        ttk.Label(rowg, text=" ~ ").pack(side="left")
        ttk.Spinbox(rowg, from_=1, to=120, width=5, textvariable=v_gap_max).pack(side="left")
        ttk.Label(rowg, text=" 秒", font=FONT).pack(side="left")
        ttk.Label(t1, text="太短容易触发抖音风控，建议 2~6 秒", font=FONT_S,
                  foreground="#888").grid(row=2, column=0, sticky="w", pady=(2, 0))

        ttk.Separator(t1, orient="horizontal").grid(row=3, column=0, sticky="ew", pady=12)

        v_skip = tk.BooleanVar(value=bool(cfg.get("skip_after_manual", True)))
        self._check_row(t1, "立即续一次之后，今天的定时/开机补跑整体跳过（不勾就只跳已发过的人）",
                        v_skip, wrap).grid(row=4, column=0, sticky="we", pady=3)

        _mode = str(cfg.get("verify_mode") or "off")
        v_off = tk.BooleanVar(value=(_mode == "off"))
        v_prog = tk.BooleanVar(value=_mode in ("program", "both"))
        v_you = tk.BooleanVar(value=_mode in ("you", "both"))
        box = ttk.LabelFrame(t1, text=" 到点前，先核对聊天记录（前两项可同时勾，跟「不看」互斥） ",
                             padding=(12, 8))
        box.grid(row=5, column=0, sticky="we", pady=(12, 0))
        _wrap2 = max(260, wrap - 70)
        _rows = {}

        def _sync_verify(*_a):
            if v_off.get():
                v_prog.set(False)
                v_you.set(False)
            elif v_prog.get() or v_you.get():
                v_off.set(False)
            _dis = "disabled" if v_off.get() else "!disabled"
            for _k in ("prog", "you"):
                if _k in _rows:
                    _rows[_k]._cb.state([_dis])

        def _sub(parent, text):
            ttk.Label(parent, text="　　" + text, font=FONT_S, foreground="#6b7684",
                      wraplength=_wrap2, justify="left").pack(anchor="w", pady=(0, 6))

        _rows["prog"] = self._check_row(box, "看「程序」今天是否留过言", v_prog, wrap, _sync_verify)
        _rows["prog"].pack(anchor="w")
        _sub(box, "聊天记录里能找到程序今天发的那条，就跳过这个人；找不到就照发")
        _rows["you"] = self._check_row(box, "看「你」今天是否发过", v_you, wrap, _sync_verify)
        _rows["you"].pack(anchor="w")
        _sub(box, "这个会话今天只要有你发的任何消息（手动聊的也算），就跳过这个人")
        ttk.Separator(box, orient="horizontal").pack(fill="x", pady=(2, 8))
        _rows["off"] = self._check_row(box, "都不看，到点直接发", v_off, wrap, _sync_verify)
        _rows["off"].pack(anchor="w")
        _sub(box, "上面两项一起关掉；只看程序自己的发送记录，谁发过就不再发谁")
        _sync_verify()
        self._v_off, self._v_prog, self._v_you = v_off, v_prog, v_you
        ttk.Label(box, text="读不到聊天记录时一律按「没留过言」处理，照常发——宁可多发一次，也不漏续一天。",
                  font=FONT_S, foreground="#2f6feb",
                  wraplength=max(280, wrap - 60), justify="left").pack(anchor="w")

        ttk.Separator(t1, orient="horizontal").grid(row=6, column=0, sticky="ew", pady=12)

        rowr = ttk.Frame(t1)
        rowr.grid(row=7, column=0, sticky="w")
        ttk.Label(rowr, text="当天失败最多重试", font=FONT).pack(side="left")
        v_retry = tk.IntVar(value=int(cfg.get("retry_max") or 6))
        ttk.Spinbox(rowr, from_=1, to=20, width=4, textvariable=v_retry).pack(side="left", padx=6)
        ttk.Label(rowr, text="次", font=FONT).pack(side="left")
        ttk.Label(t1, text="之后每 30 分钟再试一次，直到当天发完", font=FONT_S,
                  foreground="#888").grid(row=8, column=0, sticky="w", pady=(2, 0))

        v_shot = tk.BooleanVar(value=bool(cfg.get("save_shot", False)))
        self._check_row(t1, "发送失败时存一张现场截图到 dy_shots（排查用，平时不存）",
                        v_shot, wrap).grid(row=9, column=0, sticky="we", pady=(12, 0))

        # ---------------- 文案 ----------------
        t2 = ttk.Frame(nb, padding=16)
        nb.add(t2, text="  文案  ")

        # ---- 三选一：默认文案 / 文案池随机 / 按时段自动挑 ----
        _mode0 = "hourly" if cfg.get("msg_hourly") else (
            "pool" if cfg.get("msg_pool_on") else "fixed")
        self._v_src = tk.StringVar(value=_mode0)

        ttk.Label(t2, text="文案从哪儿来（三选一）", font=FONT).pack(anchor="w")
        rbox = ttk.Frame(t2)
        rbox.pack(fill="x", pady=(4, 8))

        f_fixed = ttk.Frame(rbox)
        f_fixed.pack(fill="x", pady=(0, 6))
        ttk.Radiobutton(f_fixed, text="用默认文案", variable=self._v_src,
                        value="fixed", command=self._apply_src).pack(side="left")
        ttk.Entry(f_fixed, textvariable=self.var_msg,
                  font=("Microsoft YaHei UI", 11)).pack(
            side="left", fill="x", expand=True, padx=(10, 0))

        ttk.Radiobutton(rbox, text="从文案池里随机挑一条发（池子在下面）",
                        variable=self._v_src, value="pool",
                        command=self._apply_src).pack(anchor="w", pady=(0, 4))
        ttk.Radiobutton(rbox, text="按时段自动挑（到点按当时钟点，从对应那一段里选一句）",
                        variable=self._v_src, value="hourly",
                        command=self._apply_src).pack(anchor="w")

        # ---- 同一句还是各挑一句 ----
        self._v_spread = tk.BooleanVar(value=bool(cfg.get("msg_spread", True)))
        self._spread_row = self._check_row(
            t2, "每人各挑一句（不勾 = 名单里所有人发同一句）",
            self._v_spread, wrap)
        self._spread_row.pack(anchor="w", fill="x", pady=(10, 0))
        try:
            self._apply_src()          # 按当前三选一把置灰状态摆正
        except Exception:
            pass

        # ---- 文案池 ----
        ttk.Separator(t2, orient="horizontal").pack(fill="x", pady=(12, 8))
        ttk.Label(t2, text="文案池（一行一条，空行忽略）", font=FONT).pack(anchor="w")
        f_gen = ttk.Frame(t2)
        f_gen.pack(fill="x", pady=(4, 6))
        self.btn_gen = ttk.Button(f_gen, text="随机生成一条", width=13,
                                  command=self._gen_msg)
        self.btn_gen.pack(side="left")
        self.var_gen = tk.StringVar(value="")
        self._e_gen = ttk.Entry(f_gen, textvariable=self.var_gen, font=FONT)
        self._e_gen.pack(side="left", fill="x", expand=True, padx=(8, 8))
        self.btn_pool_add = ttk.Button(f_gen, text="存进文案池", width=12,
                                       state="disabled",
                                       command=lambda: self._pool_add(
                                           self.var_gen, self.btn_pool_add))
        self.btn_pool_add.pack(side="left")
        self._e_gen.config(state="readonly")

        self._pool_txt = tk.Text(t2, height=6, wrap="word", font=FONT, undo=True)
        self._pool_txt.pack(fill="both", expand=True, pady=(2, 6))
        _pool = cfg.get("msg_pool") or []
        self._pool_txt.insert("1.0", "\n".join(str(x) for x in _pool))

        # ---- 分时段 ----
        ttk.Separator(t2, orient="horizontal").pack(fill="x", pady=(6, 8))
        tsec = ttk.LabelFrame(t2, text=" 分时段文案（到点按钟点挑一句） ", padding=(10, 6))
        tsec.pack(fill="both", expand=True, pady=(0, 2))
        self._hour_data = {}
        for _k in sender.HOUR_KEYS:
            self._hour_data[_k] = list(sender.hour_pool(cfg, _k))
        self._hour_cur = sender._hour_key()

        f_hour = ttk.Frame(tsec)
        f_hour.pack(fill="x", pady=(0, 4))
        ttk.Label(f_hour, text="编辑时段：", font=FONT_S,
                  foreground="#666").pack(side="left")
        self.var_hour = tk.StringVar(value=self._hour_cur)
        self.cb_hour = ttk.Combobox(f_hour, textvariable=self.var_hour, width=6,
                                    state="readonly", values=sender.HOUR_KEYS)
        self.cb_hour.pack(side="left")
        self.cb_hour.bind("<<ComboboxSelected>>", self._hour_switch)
        self.btn_hour_try = ttk.Button(f_hour, text="试发", width=6,
                                       command=self._hour_try)
        self.btn_hour_try.pack(side="right")
        self.btn_hour_rand = ttk.Button(f_hour, text="随机+1", width=8,
                                        command=self._hour_add_random)
        self.btn_hour_rand.pack(side="right", padx=(0, 4))
        self.btn_hour_reset = ttk.Button(f_hour, text="恢复", width=6,
                                         command=self._hour_reset)
        self.btn_hour_reset.pack(side="right", padx=(0, 4))

        self.lbl_hour = ttk.Label(tsec, text="", font=FONT_S, foreground="#2f6feb")
        self.lbl_hour.pack(anchor="w", pady=(0, 4))

        f_hb = ttk.Frame(tsec)
        f_hb.pack(fill="both", expand=True)
        self._hour_txt = tk.Text(f_hb, height=5, wrap="word", font=FONT, undo=True)
        _hs = ttk.Scrollbar(f_hb, orient="vertical", command=self._hour_txt.yview)
        self._hour_txt.configure(yscrollcommand=_hs.set)
        self._hour_txt.pack(side="left", fill="both", expand=True)
        _hs.pack(side="right", fill="y")

        self.lbl_try = ttk.Label(tsec, text="", font=FONT_S, foreground="#0e9f6e",
                                 wraplength=wrap, justify="left")
        self.lbl_try.pack(anchor="w", pady=(4, 0))
        self._hour_load(self._hour_cur)

        ttk.Label(t2, text="只按选中的那一种发，另外两块只是备着；改完点「保存并关闭」。",
                  font=FONT_S, foreground="#888", wraplength=wrap,
                  justify="left").pack(anchor="w", pady=(6, 0))
        self._apply_src()


        # ---------------- 稳定性 ----------------
        t3 = ttk.Frame(nb, padding=16)
        nb.add(t3, text="  稳定性  ")
        v_bg = tk.BooleanVar(value=bool(cfg.get("bg_enabled")))
        self._check_row(t3, "允许后台常驻（开机自启 + 一直占一点内存，到点自己发；开机 1~5 分钟内自检补发）",
                        v_bg, wrap).pack(anchor="w", fill="x", pady=(3, 4))
        ttk.Label(t3,
                  text=("不勾这个，程序就只用在你点「立即续一次」的时候干活：\n"
                        "   · 不写开机启动项，不留常驻进程\n"
                        "   · 定时发送靠系统计划任务，到点跑一次就退出\n"
                        "勾上以后才是「开机自己起、窗口关掉也继续发」。\n"
                        "随时可以取消，取消会立刻停掉后台进程并删掉自启项。"),
                  font=FONT_S, foreground="#6b7684", wraplength=wrap,
                  justify="left").pack(anchor="w", pady=(0, 10))
        v_wd = tk.BooleanVar(value=sender.watchdog_exists())
        self._check_row(t3, "装一个每 15 分钟的看门狗（后台万一挂了有人兜底，仅在允许常驻时生效）",
                        v_wd, wrap).pack(anchor="w", fill="x", pady=3)
        ttk.Label(t3, text="看门狗和后台都是「发过就跳过」，不会重复打扰对方。",
                  font=FONT_S, foreground="#888", wraplength=wrap,
                  justify="left").pack(anchor="w", pady=(10, 0))
        ttk.Separator(t3, orient="horizontal").pack(fill="x", pady=14)
        ttk.Label(t3, text="当前状态", font=("Microsoft YaHei UI", 10, "bold")).pack(anchor="w")
        _pid = ""
        try:
            _pid = open(sender.DPID_PATH, encoding="utf-8").read().strip()
        except Exception:
            pass
        _alive = sender._daemon_alive() if _pid else False
        info = ("后台进程：%s\n开机自启：%s\n看门狗：%s\n登录：%s" % (
            ("在跑（pid %s）" % _pid) if _alive else "没在跑",
            "已开" if self._autostart_on() else "没开",
            "已装" if sender.watchdog_exists() else "没装",
            self.lbl_status.cget("text").replace("状态：", "")))
        ttk.Label(t3, text=info, font=FONT_S, foreground="#444", wraplength=wrap,
                  justify="left").pack(anchor="w", pady=(4, 0))

        # ---------------- 维护 ----------------
        t4 = ttk.Frame(nb, padding=16)
        nb.add(t4, text="  维护  ")
        _dg = ttk.Frame(t4)
        _dg.pack(fill="x", pady=(0, 10))
        ttk.Button(_dg, text="定时没发？点这里自查", command=self.check_schedule).pack(side="left")
        ttk.Label(_dg, text="列出计划任务状态、开关、名单和最近日志", font=FONT_S,
                  foreground="#6b7684").pack(side="left", padx=(8, 0))
        r1 = ttk.Frame(t4)
        r1.pack(fill="x", pady=(0, 10))
        ttk.Button(r1, text="打开程序文件夹", command=self._open_folder).grid(row=0, column=0, sticky="w")
        ttk.Button(r1, text="看日志", command=self.open_log).grid(row=0, column=1, sticky="w", padx=(8, 0))
        ttk.Button(r1, text="备份一份配置", command=self._export_config).grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Button(r1, text="变更记录", command=self.open_changelog).grid(row=1, column=1, sticky="w", padx=(8, 0), pady=(8, 0))
        ttk.Separator(t4, orient="horizontal").pack(fill="x", pady=12)
        about = ("续火花 " + VER_TEXT + "\n\n"
                 "程序目录：%s\n"
                 "配置文件：%s\n"
                 "运行日志：%s\n"
                 "名单人数：%d 人\n\n"
                 "改了设置记得点「保存并关闭」；名单和定时在主界面。"
                 % (HERE, sender.CONFIG_PATH, sender.RUNLOG_PATH,
                    len(cfg.get("targets") or [])))
        lbl_about = ttk.Label(t4, text=about, font=FONT_S, foreground="#444",
                              justify="left", wraplength=wrap)
        lbl_about.pack(anchor="w", fill="x")
        lbl_about.bind("<Configure>",
                       lambda e, w=lbl_about: w.configure(wraplength=max(300, e.width - 10)))
        _hd = ttk.Frame(t4)
        _hd.pack(fill="x", pady=(14, 4))
        ttk.Label(_hd, text="版本历史", font=FONT_B,
                  foreground="#22303f").pack(side="left")
        ttk.Label(_hd, text="共 %d 个版本，滚轮上下翻" % len(CHANGELOG),
                  font=FONT_S, foreground="#98a2b3").pack(side="left", padx=(8, 0))
        ttk.Button(_hd, text="完整记录", command=self.open_changelog).pack(side="right")

        _wrapv = tk.Frame(t4)
        _wrapv.pack(fill="both", expand=True, pady=(0, 2))
        _cv = tk.Canvas(_wrapv, bg="#ffffff", highlightthickness=1,
                        highlightbackground=C_BORDER, bd=0, height=120)
        _sb = ttk.Scrollbar(_wrapv, orient="vertical", command=_cv.yview)
        _cv.configure(yscrollcommand=_sb.set)
        _cv.pack(side="left", fill="both", expand=True)
        _sb.pack(side="right", fill="y")
        _inner = tk.Frame(_cv, bg="#ffffff")
        _cv.create_window((0, 0), window=_inner, anchor="nw", tags="vin")
        for _v, _d, _t in CHANGELOG:
            _row = tk.Frame(_inner, bg="#ffffff")
            _row.pack(fill="x", pady=(2, 6), padx=(6, 8))
            _cur = (_v == APP_VERSION)
            tk.Label(_row, text="v" + _v, font=FONT_B,
                     fg="#2f6feb" if _cur else "#6b7684", bg="#ffffff",
                     width=7, anchor="nw").pack(side="left", anchor="n")
            _box = tk.Frame(_row, bg="#ffffff")
            _box.pack(side="left", fill="x", expand=True)
            tk.Label(_box, text=_d + (("   · 当前版本") if _cur else ""),
                     font=FONT_S, fg="#98a2b3", bg="#ffffff").pack(anchor="w")
            tk.Label(_box, text=_t, font=FONT_S, fg="#4b5563", bg="#ffffff",
                     justify="left", wraplength=wrap - 90).pack(anchor="w")

        def _vsync(_e=None):
            _cv.configure(scrollregion=_cv.bbox("all"))
            _cv.itemconfigure("vin", width=_cv.winfo_width())

        def _vwheel(e):
            _cv.yview_scroll(-1 if e.delta > 0 else 1, "units")

        _inner.bind("<Configure>", _vsync)
        _cv.bind("<Configure>", _vsync)
        _cv.bind("<Enter>", lambda e: _cv.bind_all("<MouseWheel>", _vwheel))
        _cv.bind("<Leave>", lambda e: _cv.unbind_all("<MouseWheel>"))
        _inner.bind("<Enter>", lambda e: _cv.bind_all("<MouseWheel>", _vwheel))
        _inner.bind("<Leave>", lambda e: _cv.unbind_all("<MouseWheel>"))

        # ---------------- 底部按钮 ----------------
        # （bar 已经在上面用 side="bottom" 占好位置，这里只往里放按钮）

        def _save(close=True):
            nonlocal _init
            try:
                gm = max(1, int(v_gap_min.get()))
                gx = max(gm, int(v_gap_max.get()))
                rm = max(1, int(v_retry.get()))
            except Exception:
                messagebox.showerror("数字没填对", "间隔和重试次数都要填整数。", parent=win)
                return
            # 先写到副本上：不点「保存」，内存里的配置一个字都不动，
            # 「取消」才是真的取消（以前直接改 cfg，取消后再点别处保存就会偷偷生效）
            new = dict(self.cfg)
            new["gap_min"], new["gap_max"] = gm, gx
            new["retry_max"] = rm
            new["save_shot"] = bool(v_shot.get())
            new["skip_after_manual"] = bool(v_skip.get())
            _p, _y = bool(self._v_prog.get()), bool(self._v_you.get())
            if bool(self._v_off.get()) or not (_p or _y):
                new["verify_mode"] = "off"
            elif _p and _y:
                new["verify_mode"] = "both"
            elif _p:
                new["verify_mode"] = "program"
            else:
                new["verify_mode"] = "you"
            lines = [ln.strip() for ln in self._pool_txt.get("1.0", "end").splitlines() if ln.strip()]
            new["msg_pool"] = lines
            new["msg_pool_on"] = (self._v_src.get() == "pool") and bool(lines)
            new["msg_spread"] = bool(self._v_spread.get())
            try:
                self._hour_flush()
                new["msg_hourly"] = (self._v_src.get() == "hourly")
                new["hour_msgs"] = {k: list(self._hour_data.get(k) or [])
                                    for k in sender.HOUR_KEYS}
            except Exception:
                new["msg_hourly"] = False
                new["hour_msgs"] = {}
            self.cfg = new
            self.var_skipman.set(bool(v_skip.get()))
            self.save_all(quiet=True)
            try:
                _want_bg = bool(v_bg.get())
                if _want_bg != bool(self.cfg.get("bg_enabled")):
                    self.cfg["bg_enabled"] = _want_bg
                    self.save_all(quiet=True)
                    self._apply_background(_want_bg)
                _want_wd = bool(v_wd.get()) and _want_bg
                if _want_wd != sender.watchdog_exists():
                    if _want_wd:
                        sender.ensure_watchdog()
                    else:
                        sender.remove_watchdog()
            except Exception as e:
                self._log("有项设置没应用成功：%r" % (e,))
            self._log("设置已保存：间隔 %d~%d 秒，重试 %d 次，文案池 %d 条%s"
                      % (gm, gx, rm, len(lines), "（随机开）" if new["msg_pool_on"] else ""))
            _init = _snapshot()
            if close:
                win.destroy()
                return
            try:
                _lbl_saved.config(text="✔ 已保存")
                win.after(2000, lambda: _lbl_saved.config(text=""))
            except Exception:
                pass

        def _snapshot():
            return (
                str(v_gap_min.get()), str(v_gap_max.get()), str(v_retry.get()),
                bool(v_shot.get()), bool(v_skip.get()),
                bool(self._v_off.get()), bool(self._v_prog.get()), bool(self._v_you.get()),
                self._pool_txt.get("1.0", "end").strip(),
                self._v_src.get(), bool(self._v_spread.get()),
                bool(v_bg.get()), bool(v_wd.get()),
            )

        _init = _snapshot()

        def _close():
            """点 X / 按 Esc：改过就问一句，没改就直接关，不再单独放一个按钮"""
            try:
                if _snapshot() != _init:
                    ans = messagebox.askyesnocancel(
                        "还没保存",
                        "设置改过了，要先保存吗？\n\n"
                        "「是」保存并关闭    「否」直接关闭（不保存）",
                        parent=win)
                    if ans is None:
                        return
                    if ans:
                        _save(True)
                        return
            except Exception:
                pass
            win.destroy()

        ttk.Button(bar, text="保存", command=lambda: _save(False)).pack(side="right")
        _lbl_saved = ttk.Label(bar, text="", font=FONT_S, foreground="#1f9d55")
        _lbl_saved.pack(side="right", padx=(0, 12))
        ttk.Label(bar, text=VER_TEXT, font=FONT_S, foreground="#9aa4b2").pack(side="left")
        win.protocol("WM_DELETE_WINDOW", _close)
        win.bind("<Escape>", lambda e: _close())

        # 所有控件都摆完了，最后按真实需求定尺寸：
        # 高度取「最高那一页」+ 底部按钮，宽度按最长文案，保证一个字都不被切
        win.update_idletasks()
        _rw = max(_W, int(win.winfo_reqwidth()))
        _rh = int(win.winfo_reqheight())
        _rw = min(_rw, int(win.winfo_screenwidth()) - 80)
        _rh = min(max(_H, _rh), int(win.winfo_screenheight()) - 160)
        win.geometry("%dx%d" % (_rw, _rh))
        win.minsize(min(_rw, 720), min(_rh, 520))
        try:
            self.root.update_idletasks()
            _x = self.root.winfo_rootx() + max(0, (self.root.winfo_width() - _rw) // 2)
            _y = self.root.winfo_rooty() + 10
            win.geometry("+%d+%d" % (_x, _y))
        except Exception:
            pass

        win.focus_set()


    def _show_report(self, title, body):
        """长结果放进可滚动窗口，26 个人的清单塞进 messagebox 会看不清"""
        win = tk.Toplevel(self.root)
        win.title(title + "  -  " + VER_TEXT)
        win.geometry("620x520")
        win.minsize(520, 400)
        try:
            win.configure(bg=C_BG)
        except Exception:
            pass
        head = ttk.Label(win, text=title, font=FONT_T)
        head.pack(anchor="w", padx=16, pady=(14, 6))
        wrapf = ttk.Frame(win)
        wrapf.pack(fill="both", expand=True, padx=16)
        txt = tk.Text(wrapf, wrap="word", font=FONT, relief="flat", bd=0,
                      bg="#ffffff", padx=10, pady=8)
        bar = ttk.Scrollbar(wrapf, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        txt.pack(side="left", fill="both", expand=True)
        txt.insert("1.0", body)
        txt.configure(state="disabled")
        foot = ttk.Frame(win)
        foot.pack(fill="x", padx=16, pady=12)

        def _copy():
            try:
                self.root.clipboard_clear()
                self.root.clipboard_append(body)
                self._log("结果已复制到剪贴板")
            except Exception:
                pass

        ttk.Button(foot, text="复制结果", command=_copy).pack(side="right")
        ttk.Button(foot, text="关闭", command=win.destroy).pack(side="right", padx=8)
        return win

    def check_schedule(self):
        """设置 → 维护 → 定时没发？把诊断结果直接摆出来，不用让人瞎猜"""
        self._run_async(self._do_check_schedule)

    def _do_check_schedule(self):
        txt = sender.diagnose()
        self._ui(0, lambda: self._show_report("定时自查", txt))

    def _busy_dialog(self, title, action):
        """忙的时候别只说「在忙」：把谁占着、占多久、是不是残留锁写清楚，并给强制解锁"""
        info = sender.lock_info()
        if not info:
            return True
        age = int(info.get("age") or 0)
        alive = "进程还在跑" if info.get("alive") else "进程已经没了（这是残留锁，可以直接清）"
        body = ("%s\n\n"
                "占用进程：pid %s，开始于 %s\n"
                "已经占着：%d 分 %d 秒（%s）\n\n"
                "锁每 20 秒续一次；4 分钟没动静会自动作废。\n"
                "点「是」= 立刻清掉这个锁并继续；点「否」= 再等等。"
                % (action, info.get("pid") or "?", info.get("since") or "?",
                   age // 60, age % 60, alive))
        if messagebox.askyesno(title, body):
            sender.force_unlock()
            self._log("已强制清除发送锁，继续", tone="warn")
            return True
        return False

    def check_program(self):
        """查看今天程序是否留过言：只认程序自己发的那条（按发送记录里的消息 id 对账）"""
        names = list(self.cfg.get("targets", []))
        if not names:
            messagebox.showwarning("名单为空", "先把要续的人加到右边名单里")
            return
        if self.busy:
            return
        if not sender.acquire_lock():
            if not self._busy_dialog("后台正在忙",
                                     "有别的任务正在发送/核对，26 个人要 3~4 分钟。"):
                return
        est = max(20, len(names) * 7)
        if not messagebox.askyesno(
                "查看今天程序是否留过言",
                "会逐个打开 %d 个会话，核对「程序今天有没有在这里发过消息」。\n\n"
                "只认程序自己发的：先用发送记录里的消息 id 对账，对不上再看文案和发送时间。\n"
                "大概要 %d~%d 秒（每人 5~8 秒），期间别关窗口。继续？"
                % (len(names), est, int(est * 1.4))):
            sender.release_lock()
            return
        self.busy = True
        self._log("正在核对：程序今天留过言没有…（过程在弹窗里）", tone="info")
        _win, _plog = self._progress(
            "查看今天程序是否留过言",
            "逐个打开 %d 个会话，用发送记录里的消息 id 对账；过程会一行行滚在这里。" % len(names))

        def job():
            try:
                try:
                    res = sender.check_program_today(names, on_log=_plog)
                except Exception as e:
                    self._log("核对失败：%r" % (e,))
                    self._ui(0, lambda: setattr(self, "busy", False))
                    return
                said, miss, none, unk = [], [], [], []
                for n in names:
                    r = res.get(n) or {}
                    st = r.get("state") or "unknown"
                    you = r.get("you", -1)
                    ytxt = ""
                    if isinstance(you, int) and you > 0:
                        ytxt = "（你今天手动发过 %d 条）" % you
                    if st == "said":
                        said.append("%s   %s   %s" % (n, r.get("time") or "",
                                                      (r.get("text") or "").replace("\n", " ")))
                    elif st == "missing":
                        miss.append("%s   记录里有发送，但聊天记录里找不到（可能被删了）" % n)
                    elif st == "none":
                        none.append(n + ytxt)
                    else:
                        unk.append("%s   读不到（会话没打开）" % n)

                # 不再单独弹结果窗：结论直接写在过程窗最下面，用颜色区分
                bad = bool(miss or unk)
                if said and not bad:
                    tone, head = "ok", "结论：程序今天在 %d 个会话里留过言" % len(said)
                elif said:
                    tone, head = "warn", "结论：程序今天留过言 %d 个，但有 %d 个对不上或读不到" % (
                        len(said), len(miss) + len(unk))
                else:
                    tone, head = "err", "结论：程序今天一个会话都没留过言（共 %d 人）" % len(names)

                _plog("")
                _plog(head, tone)

                for _title, _rows, _tone in (("程序今天留过言", said, "ok"),
                                             ("记录里有、聊天里找不到", miss, "warn"),
                                             ("程序今天没留过言", none, "dim"),
                                             ("读不到，判断不了", unk, "warn")):
                    if not _rows:
                        continue
                    _plog("")
                    _plog("%s：%d 人" % (_title, len(_rows)), "head")
                    for _x in _rows:
                        _plog("   " + _x, _tone)

                _plog("")
                _plog("（这里只算程序自己发的；你手动聊的不算）", "dim")
                if not said:
                    _plog("→ 没发出去：看「设置 → 维护 → 看日志」，搜 scheduled / daemon 那一行找原因", "info")
                elif bad:
                    _plog("→ 对不上的人多半是发送后又手动改过/删过，或者会话没打开", "info")

                _plog("")
                _plog("✅ 核对完成，用时约 %d 秒" % int(len(names) * 1.6), "ok")
                self._ui(0, lambda: _win.title("✅ 已完成 · 查看今天程序是否留过言"))
                self._log("核对完成：程序留过言 %d / 共 %d" % (len(said), len(names)), tone=tone)
                self._ui(0, lambda: setattr(self, "busy", False))
            finally:
                sender.release_lock()
        self._run_async(job)

    def do_send_now(self):
        if self.busy:
            return
        targets = list(self.cfg.get("targets", []))
        if not targets:
            messagebox.showwarning("名单为空", "先把要续的人加到右边名单里")
            return
        _typed = self.var_msg.get().strip()
        _saved = str(self.cfg.get("message") or "").strip()
        _picker = None
        if _typed and _typed != _saved:
            msg = _typed
            _src_note = "你刚在输入框改的这句（还没点保存，先按它发）"
        else:
            msg = sender.pick_message(self.cfg)
            _has_choice = self.cfg.get("msg_hourly") or self.cfg.get("msg_pool_on")
            if _has_choice and self.cfg.get("msg_spread", True):
                _picker = lambda: sender.pick_message(self.cfg)
                _src_note = "按设置逐人挑：%s" % (
                    "按时段" if self.cfg.get("msg_hourly") else "文案池随机")
            elif _has_choice:
                _src_note = "%s，但选了「所有人发同一句」" % (
                    "按时段" if self.cfg.get("msg_hourly") else "文案池随机")
            else:
                _src_note = "默认文案"
        if not msg:
            messagebox.showwarning("内容为空", "发送内容不能为空")
            return
        preview = "、".join(targets[:10]) + ("…" if len(targets) > 10 else "")
        _today = date.today().isoformat()
        _lm = (self.cfg.get("last_manual") or "")
        _ls = (self.cfg.get("last_sched") or "")
        _dup = ""
        if _lm[:10] == _today:
            _dup = "今天 " + (_lm[11:16] or "") + " 已经手动发过一次"
        elif _ls[:10] == _today:
            _dup = "今天定时任务已经发过一次"
        if _dup:
            if not messagebox.askyesno(
                    "今天已经发过了",
                    _dup + "。\n\n还要再发一遍吗？\n\n（选「否」就不重复打扰对方）"):
                self._log("当天已发过，取消")
                return
        if not messagebox.askyesno(
                "确认发送",
                f"将给 {len(targets)} 个对象发送：\n\n来源：{_src_note}\n"
                f"第一句：「{msg}」\n"
                + ("每人各自挑一条，%d 个人不一定一样\n\n" % len(targets) if _picker
                   else "%d 个人都是这一句\n\n" % len(targets))
                + f"{preview}\n\n确定现在发？"):
            self._log("已取消")
            return

        self.save_all(quiet=True)
        if not sender.acquire_lock():
            if not self._busy_dialog("后台正在发",
                                     "后台/看门狗正在发送，两个浏览器抢同一个登录配置会把发送搞失败。"):
                self._log("手动发送跳过：有任务在跑")
                return
        self.btn_now.config(state="disabled")
        try:
            self.btn_now_top.config(state="disabled")
        except Exception:
            pass
        self._log(f"开始发送给 {len(targets)} 个对象…（过程在弹窗里）", tone="info")
        _win, _plog = self._progress(
            "正在续火花",
            "给 %d 个对象逐个发送，每人之间随机间隔；失败会自己重试。这一步别关窗口。" % len(targets))

        def job():
            try:
                res = sender.send_batch(
                    targets, msg, self.cfg,
                    on_log=_plog, msg_picker=_picker,
                    on_progress=lambda d, t, n: _plog("进度 %d/%d  %s" % (d, t, n)))
            finally:
                sender.release_lock()
            ok = sum(1 for _, o, _ in res if o)
            if ok:
                _now = datetime.now().strftime("%Y-%m-%d %H:%M")
                self.cfg["last_manual"] = _now
                self.save_all(quiet=True)
                if self.cfg.get("skip_after_manual"):
                    self._log("今天到此为止：定时与开机补跑今天都不会再发"
                              "（「立即续一次之后不再发」开着）")
                else:
                    self._log("注意：这个开关关着，定时到点还会再发一次"
                              "（设置 → 发送 → 立即续一次之后…）")
            _bad = [n for n, o, _ in res if not o]
            _plog("")
            _plog("完成：成功 %d / %d" % (ok, len(res)),
                  "ok" if ok == len(res) else ("warn" if ok else "err"))
            if _bad:
                _plog("")
                _plog("没发出去：%d 人" % len(_bad), "head")
                for _n in _bad:
                    _plog("   " + _n, "dim")
                _plog("→ 这几个人看「设置 → 维护 → 看日志」里对应的报错", "info")
            self._ui(0, lambda: _win.title("✅ 已完成 · 正在续火花"))
            self._log("完成：成功 %d / %d" % (ok, len(res)),
                      tone=("ok" if ok == len(res) else ("warn" if ok else "err")))

        def _done():
            try:
                self.btn_now.config(state="normal")
            except Exception:
                pass
            try:
                self.btn_now_top.config(state="normal")
            except Exception:
                pass
        self._run_async(job, done=_done)


def _selftest_mode():
    """exe 里跑一次性环境自检：DouyinSpark.exe --selftest"""
    import sys as _sys
    if "--selftest" not in _sys.argv:
        return False
    sender.log_banner("自检")
    sender.runlog("=== selftest start ===")
    sender.runlog("frozen=%s exe=%s" % (getattr(_sys, "frozen", False), _sys.executable))
    sender.runlog("HERE=%s" % sender.HERE)
    sender.runlog("PROFILE=%s" % sender.PROFILE)
    ok = sender.playwright_selftest()
    sender.runlog("=== selftest done ok=%s ===" % ok)
    return True


def _consent_asked():
    """配置文件里有没有真的写过 bg_enabled（默认值不算，默认值只是兜底）"""
    try:
        import json
        with open(sender.CONFIG_PATH, encoding="utf-8") as f:
            return "bg_enabled" in json.load(f)
    except Exception:
        return False


def _install_crash_hook():
    """任何没接住的异常都要进日志 + 弹一次，别再出现「点了没反应」"""
    import traceback

    def _hook(t, e, tb):
        txt = "".join(traceback.format_exception(t, e, tb))
        try:
            sender.runlog("CRASH " + txt.replace("\n", " | ")[:2000])
        except Exception:
            pass
        try:
            messagebox.showerror(
                "程序出错了（已经写进日志）",
                "%s: %s\n\n日志位置：\n%s\n\n把日志发给开发者才能定位。" % (t.__name__, e,
                                                                  sender.RUNLOG_PATH))
        except Exception:
            pass

    sys.excepthook = _hook
    try:
        threading.excepthook = lambda a: _hook(a.exc_type, a.exc_value, a.exc_traceback)
    except Exception:
        pass


def _dir_writable():
    probe = os.path.join(sender.HERE, ".write_probe")
    try:
        with open(probe, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(probe)
        return True
    except Exception:
        return False


def main():
    if _selftest_mode():
        return
    _install_crash_hook()
    if "--daemon" in sys.argv:
        try:
            sender.run_daemon()
        except Exception as e:
            sender.runlog("daemon FAIL " + repr(e))
        return
    if "--scheduled" in sys.argv:
        try:
            sender.run_scheduled()
        except Exception as e:
            sender.runlog("scheduled FAIL " + repr(e))
        return
    # 命令行小工具（--list / --now / --help）直接给引擎，不要进界面：
    # 进了界面就会顺带拉起守护进程、改写开机启动，测试/查询时不该有这些副作用
    if any(a in sys.argv[1:] for a in ("--list", "--now", "--versions",
                                       "--version", "-v", "--help", "-h")):
        try:
            return sender._cli()
        except Exception as e:
            sender.runlog("cli FAIL " + repr(e))
            return 1
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            import ctypes
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    sender.log_banner("界面")
    root = tk.Tk()
    try:
        _base = getattr(sys, "_MEIPASS", HERE)
        _ico = os.path.join(_base, "app.ico")
        if os.path.exists(_ico):
            root.iconbitmap(_ico)
    except Exception:
        pass
    app = App(root)
    if not _dir_writable():
        messagebox.showerror(
            "这个文件夹不能写",
            "程序没法在这里存配置和日志（常见：放在了 C:\\\\Program Files、或者被 OneDrive 只读同步）。\n\n"
            "把整个「抖音续火花」文件夹挪到桌面或文档，再双击里面的 exe。")
    if not os.path.exists(sender.CONFIG_PATH):
        try:
            messagebox.showinfo(
                "第一次使用，四步就好",
                "1）点「扫码登录」，用抖音扫一下二维码\n"
                "2）点「刷新会话列表」，等左边把人列出来\n"
                "3）在左边选人，点「添加」放进右边名单\n"
                "4）设置 → 发送：填文案、定时间，勾「启用自动发送」，点「应用定时」\n\n"
                "只想手动发一次的话，做完第 3 步直接点「立即续一次」。")
        except Exception:
            pass
    if not _consent_asked():
        # 第一次问一次，问完就写进配置，以后不再骚扰
        try:
            _yes = messagebox.askyesno(
                "要不要让它在后台常驻？",
                "续火花有两种用法：\n\n"
                "· 只用「立即续一次」——不开机自启、不留后台进程，点一次发一次；\n"
                "· 让它自己到点发——需要允许它开机自启并在后台常驻（占几十 MB 内存）。\n\n"
                "现在就允许后台常驻吗？（以后随时可以在 设置 → 稳定性 里改）",
                default=messagebox.NO)
        except Exception:
            _yes = False
        app.cfg["bg_enabled"] = bool(_yes)
        app.save_all(quiet=True)
        app._log("后台常驻：%s" % ("已允许" if _yes else "没允许，只手动/计划任务"))
        try:
            app._apply_background(bool(_yes))
        except Exception as e:
            app._log("应用后台设置失败：%r" % (e,))

    # 等界面自己的登录自检跑完（它也要开一次浏览器），再拉守护，否则两个 Edge 抢 prof
    def _boot_when_idle(tries=0):
        try:
            if app.busy and tries < 60:
                root.after(2000, lambda: _boot_when_idle(tries + 1))
                return
            if app.cfg.get("bg_enabled"):
                app._install_daemon_boot()
                app._ensure_daemon_running()
        except Exception:
            pass
    root.after(2000, _boot_when_idle)
    root.mainloop()


if __name__ == "__main__":
    main()
