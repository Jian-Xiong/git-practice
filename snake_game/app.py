# -*- coding: utf-8 -*-
"""app.py —— 窗口、按钮、键盘、主循环（SnakeApp），以及 main()。

这一层是「接线员」：
    - 把 SnakeGame 的规则、Renderer 的绘制、storage 的存档、audio 的音效接起来；
    - 管四个状态之间的切换（ready / running / paused / over）；
    - 管定时器：每 delay 毫秒让蛇走一步。

真正的画法在 renderer.py，真正的规则在 rules.py，这里都不重复实现。
"""

import tkinter as tk

from .audio import beep
from .config import BOARD_H, BOARD_W, TITLE
from .renderer import Renderer
from .rules import SnakeGame
from .storage import load_best, save_best
from .theme import (
    C_ACCENT,
    C_ACCENT_2,
    C_BG,
    C_CARD,
    C_CANVAS,
    C_GOLD,
    C_MUTED,
    C_TEXT,
    FONT_MONO,
    FONT_UI,
)


class SnakeApp:
    """把 SnakeGame 的状态画到 tkinter 窗口上，并处理按键/按钮。

    四个状态：
        ready   —— 还没开始（显示「准备开始」）
        running —— 正在玩（定时器每 delay 毫秒走一步）
        paused  —— 暂停
        over    —— 死了，等玩家重开
    """

    def __init__(self, root):
        self.root = root
        self.best = load_best()
        self.game = SnakeGame(best=self.best)

        self.state = "ready"
        self.muted = False
        self.flash_job = None      # 分数闪烁的定时任务 id
        self.timer_id = None       # 主循环的定时任务 id

        self._build_ui()
        self._bind_keys()

        self.renderer = Renderer(self.canvas, self.game)
        self.renderer.draw_board_bg()   # 棋盘底图只画一次
        self._update_hud()              # 先把数据卡片填上初始值
        self._refresh()                 # 画蛇、果子、遮罩
        self._center_window()

    # ------------------------------------------------------------------
    # 界面搭建
    # ------------------------------------------------------------------
    def _build_ui(self):
        self.root.title(TITLE)
        self.root.configure(bg=C_BG)
        self.root.resizable(False, False)

        # 外层容器：四周留白
        outer = tk.Frame(self.root, bg=C_BG, padx=18, pady=14)
        outer.pack()

        # --- 顶部标题行 ---
        header = tk.Frame(outer, bg=C_BG)
        header.pack(fill="x", pady=(0, 10))

        tk.Label(
            header, text="贪吃蛇", bg=C_BG, fg=C_ACCENT_2,
            font=(FONT_UI, 20, "bold"),
        ).pack(side="left")

        tk.Label(
            header, text="SNAKE", bg=C_BG, fg=C_MUTED,
            font=(FONT_MONO, 9, "bold"),
        ).pack(side="left", padx=(10, 0), pady=(8, 0))

        self.btn_sound = tk.Button(
            header, text="音效：开", command=self.toggle_sound,
            bg=C_CARD, fg=C_MUTED, activebackground="#1b2742", activeforeground=C_TEXT,
            relief="flat", bd=0, padx=12, pady=4, cursor="hand2",
            font=(FONT_UI, 9),
        )
        self.btn_sound.pack(side="right")

        # --- 数据卡片：得分 / 最高分 / 等级 / 长度 ---
        stats = tk.Frame(outer, bg=C_BG)
        stats.pack(fill="x", pady=(0, 10))

        self.value_labels = {}
        for text, key in (("得分", "score"), ("最高分", "best"), ("等级", "level"), ("长度", "length")):
            card = tk.Frame(stats, bg=C_CARD, padx=10, pady=6)
            card.pack(side="left", expand=True, fill="x", padx=3)

            tk.Label(
                card, text=text, bg=C_CARD, fg=C_MUTED,
                font=(FONT_UI, 9),
            ).pack(anchor="w")

            value = tk.Label(
                card, text="0", bg=C_CARD, fg=C_TEXT,
                font=(FONT_UI, 15, "bold"),
            )
            value.pack(anchor="w")
            self.value_labels[key] = value

        # --- 棋盘 ---
        self.canvas = tk.Canvas(
            outer, width=BOARD_W, height=BOARD_H,
            bg=C_CANVAS, highlightthickness=0,
        )
        self.canvas.pack(pady=(0, 10))
        self.canvas.bind("<Button-1>", self._on_canvas_click)

        # --- 按钮行 ---
        controls = tk.Frame(outer, bg=C_BG)
        controls.pack(fill="x")

        self.btn_start = tk.Button(
            controls, text="开始游戏", command=self.toggle_pause,
            bg=C_ACCENT, fg="#04120c", activebackground=C_ACCENT_2, activeforeground="#04120c",
            relief="flat", bd=0, padx=18, pady=6, cursor="hand2",
            font=(FONT_UI, 10, "bold"),
        )
        self.btn_start.pack(side="left")

        self.btn_restart = tk.Button(
            controls, text="重新开始 (R)", command=self.restart,
            bg=C_CARD, fg=C_TEXT, activebackground="#1b2742", activeforeground=C_TEXT,
            relief="flat", bd=0, padx=14, pady=6, cursor="hand2",
            font=(FONT_UI, 10),
        )
        self.btn_restart.pack(side="left", padx=8)

        self.wrap_var = tk.BooleanVar(value=False)
        self.btn_wrap = tk.Checkbutton(
            controls, text="穿墙模式：关", variable=self.wrap_var,
            command=self.toggle_wrap, indicatoron=False,
            bg=C_CARD, fg=C_MUTED, selectcolor="#12301f",
            activebackground="#1b2742", activeforeground=C_TEXT,
            relief="flat", bd=0, padx=14, pady=6, cursor="hand2",
            font=(FONT_UI, 10),
        )
        self.btn_wrap.pack(side="right")

        # --- 底部提示 ---
        tk.Label(
            outer,
            text="方向键 / WASD 移动 · 空格 暂停 · R 重开 · M 静音 · Esc 退出",
            bg=C_BG, fg=C_MUTED, font=(FONT_UI, 9),
        ).pack(pady=(10, 0))

    def _center_window(self):
        """把窗口摆在屏幕上，并保证整窗不会露出屏幕外。"""
        self.root.update_idletasks()
        w = self.root.winfo_reqwidth()
        h = self.root.winfo_reqheight()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()

        # 任务栏大约占 48 像素，留出余量，避免窗口底部被挡住
        usable_h = sh - 60
        y = max(0, (usable_h - h) // 2)
        x = max(0, (sw - w) // 2)
        self.root.geometry("%dx%d+%d+%d" % (w, h, x, y))

    # ------------------------------------------------------------------
    # 键盘
    # ------------------------------------------------------------------
    def _bind_keys(self):
        self.root.bind("<KeyPress>", self._on_key)

    def _on_key(self, event):
        key = event.keysym

        if key in ("Up", "w", "W"):
            self._turn(0, -1)
        elif key in ("Down", "s", "S"):
            self._turn(0, 1)
        elif key in ("Left", "a", "A"):
            self._turn(-1, 0)
        elif key in ("Right", "d", "D"):
            self._turn(1, 0)
        elif key == "space":
            self.toggle_pause()
        elif key in ("r", "R"):
            self.restart()
        elif key in ("m", "M"):
            self.toggle_sound()
        elif key == "Escape":
            self.close()

        return "break"   # 阻止 tkinter 默认行为（比如按空格触发按钮）

    def _turn(self, dx, dy):
        """方向键统一入口：没开始就先生成，游戏中才转方向。"""
        if self.state == "ready":
            self.start()
        if self.state == "running":
            self.game.turn(dx, dy)

    # ------------------------------------------------------------------
    # 状态切换
    # ------------------------------------------------------------------
    def start(self):
        """开始新的一局。"""
        self.game.reset()
        self.game.paused = False
        self.state = "running"
        self.btn_start.config(text="暂停 (空格)")
        self._update_hud()
        self._refresh()
        self._schedule_tick()

    def toggle_pause(self):
        if self.state == "ready":
            self.start()
        elif self.state == "running":
            self.state = "paused"
            self.game.paused = True
            self._cancel_tick()
            self.btn_start.config(text="继续 (空格)")
            self._refresh()
        elif self.state == "paused":
            self.state = "running"
            self.game.paused = False
            self.btn_start.config(text="暂停 (空格)")
            self._refresh()
            self._schedule_tick()

    def restart(self):
        """重开：不管当前什么状态，都从头来。"""
        self._cancel_tick()
        self.start()

    def toggle_wrap(self):
        self.game.wrap = self.wrap_var.get()
        self.btn_wrap.config(
            text="穿墙模式：开" if self.game.wrap else "穿墙模式：关",
            fg=C_ACCENT if self.game.wrap else C_MUTED,
        )

    def toggle_sound(self):
        self.muted = not self.muted
        self.btn_sound.config(
            text="音效：关" if self.muted else "音效：开",
            fg=C_MUTED if self.muted else C_ACCENT,
        )

    # ------------------------------------------------------------------
    # 主循环：每 delay 毫秒走一步
    # ------------------------------------------------------------------
    def _schedule_tick(self):
        if self.timer_id is not None:
            return
        self.timer_id = self.root.after(self.game.delay, self._tick)

    def _cancel_tick(self):
        if self.timer_id is not None:
            self.root.after_cancel(self.timer_id)
            self.timer_id = None

    def _tick(self):
        self.timer_id = None
        if self.state != "running":
            return

        events = self.game.step()

        if events["died"]:
            self._on_death()
            return

        if events["ate_food"]:
            self._play(880)
            self._flash_score()
        if events["ate_bonus"]:
            self._play(1180)
            self._flash_score()
        if events["level_up"]:
            self._play(920)

        self._update_hud()
        self._refresh()
        self._schedule_tick()

    def _on_death(self):
        self.state = "over"
        self.btn_start.config(text="再来一局")
        self._play(150, 300)
        save_best(self.game.best)
        self._update_hud()
        self._refresh()

    def _play(self, freq, duration=70):
        if not self.muted:
            beep(freq, duration)

    def _flash_score(self):
        """吃果子时让「得分」闪一下金色，给一点正反馈。"""
        label = self.value_labels["score"]
        label.config(fg=C_GOLD)
        if self.flash_job is not None:
            self.root.after_cancel(self.flash_job)
        self.flash_job = self.root.after(180, lambda: label.config(fg=C_TEXT))

    def _update_hud(self):
        self.value_labels["score"].config(text=str(self.game.score))
        self.value_labels["best"].config(text=str(self.game.best))
        self.value_labels["level"].config(text=str(self.game.level))
        self.value_labels["length"].config(text=str(len(self.game.snake)))

    # ------------------------------------------------------------------
    # 关闭
    # ------------------------------------------------------------------
    def shutdown(self):
        """停掉所有排队中的定时任务。

        窗口销毁后如果还有 after 回调在排队，tkinter 会往 stderr 吐
        `invalid command name ...` 之类的噪音，所以关之前先取消干净。
        """
        self._cancel_tick()
        if self.flash_job is not None:
            self.root.after_cancel(self.flash_job)
            self.flash_job = None

    def close(self):
        """关窗口：先存最高分、清定时任务，再销毁窗口。"""
        save_best(self.game.best)
        self.shutdown()
        self.root.destroy()

    # ------------------------------------------------------------------
    # 绘制（交给 Renderer）
    # ------------------------------------------------------------------
    def _refresh(self):
        self.renderer.refresh(self.state)

    # ------------------------------------------------------------------
    # 鼠标
    # ------------------------------------------------------------------
    def _on_canvas_click(self, _event):
        """点棋盘：准备阶段开始，暂停时继续。"""
        if self.state in ("ready", "paused"):
            self.toggle_pause()


def main():
    """创建窗口并进入 tkinter 的事件循环。"""
    root = tk.Tk()
    app = SnakeApp(root)

    # 点右上角关闭时也走同一套收尾逻辑（存最高分 + 清定时任务）
    root.protocol("WM_DELETE_WINDOW", app.close)
    root.focus_force()     # 让窗口直接能接收键盘
    root.mainloop()
