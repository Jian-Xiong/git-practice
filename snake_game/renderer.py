# -*- coding: utf-8 -*-
"""renderer.py —— 把游戏状态「画」到 Canvas 上。

只做一件事：读 SnakeGame 的状态，往 canvas 上画东西。它不改游戏状态、
不接键盘、不管定时器——那些在 app.py 里。这样「怎么画」和「什么时候画」
就分开了：想换皮肤只改这个文件，想改交互只改 app.py。

tkinter 的 Canvas 比较朴素（没有透明度、没有圆角），所以这里用了几个土办法：
  - 圆角矩形  → 平滑多边形（_round_rect）
  - 连续蛇身  → 圆头粗线连相邻两节
  - 发光      → 几个越来越暗的同心圆
  - 半透明    → stipple 点阵填充
  - 不闪烁    → 底图只画一次打 "bg" 标签，每帧只删 "dyn" 图元
"""

import math
import tkinter as tk

from .config import BOARD_H, BOARD_W, CELL, COLS, ROWS
from .theme import (
    C_ACCENT,
    C_CARD,
    C_CANVAS,
    C_CANVAS_2,
    C_FOOD,
    C_GOLD,
    C_GRID,
    C_MUTED,
    C_TEXT,
    FONT_UI,
    snake_color,
)


class Renderer:
    """负责所有 Canvas 绘制。构造时给它 canvas 和 game，之后只管 refresh。"""

    def __init__(self, canvas, game):
        self.canvas = canvas
        self.game = game

    # ------------------------------------------------------------------
    # 棋盘底图（只在启动时画一次）
    # ------------------------------------------------------------------
    def draw_board_bg(self):
        c = self.canvas
        c.delete("bg")

        # 棋盘底色
        c.create_rectangle(0, 0, BOARD_W, BOARD_H, fill=C_CANVAS, outline="", tags="bg")

        # 棋盘格：深浅交替，让格子有存在感
        for y in range(ROWS):
            for x in range(COLS):
                if (x + y) % 2 == 0:
                    continue
                c.create_rectangle(
                    x * CELL, y * CELL, (x + 1) * CELL, (y + 1) * CELL,
                    fill=C_CANVAS_2, outline="", tags="bg",
                )

        # 网格线
        for i in range(1, COLS):
            c.create_line(i * CELL, 0, i * CELL, BOARD_H, fill=C_GRID, tags="bg")
            c.create_line(0, i * CELL, BOARD_W, i * CELL, fill=C_GRID, tags="bg")

        # 棋盘内描边，让边界更清楚
        c.create_rectangle(1, 1, BOARD_W - 1, BOARD_H - 1, outline="#1c2a45", width=2, tags="bg")

    # ------------------------------------------------------------------
    # 一帧：清掉动态图元后重画
    # ------------------------------------------------------------------
    def refresh(self, state):
        """state 是界面状态（ready / running / paused / over），决定压暗层和面板。"""
        self.canvas.delete("dyn")     # 清掉上一帧画的东西

        self._draw_food()
        self._draw_bonus()
        self._draw_snake()

        # 不是「正在玩」的时候，整块棋盘压暗一层，突出中间的面板。
        # tkinter 没有透明度，用 stipple（点阵填充）模拟半透明效果。
        if state != "running":
            self.canvas.create_rectangle(
                0, 0, BOARD_W, BOARD_H,
                fill="#04060d", stipple="gray50", outline="", tags="dyn",
            )

        # 根据状态画面板
        if state == "ready":
            self._draw_overlay("准备开始", "按 空格 或 点击「开始游戏」",
                               "吃掉果子变长，撞墙或咬到自己就结束")
        elif state == "paused":
            self._draw_overlay("已暂停", "按 空格 继续", "休息一下")
        elif state == "over":
            title = "新纪录！" if self.game.record else "游戏结束"
            self._draw_overlay(
                title,
                "得分 %d · 长度 %d" % (self.game.score, len(self.game.snake)),
                "按 R 或 点击「再来一局」",
            )

    # ------------------------------------------------------------------
    # 普通果子
    # ------------------------------------------------------------------
    def _draw_food(self):
        """画普通果子：由外到内画几个同心圆，模拟发光效果。"""
        x, y = self.game.food
        cx = x * CELL + CELL / 2
        cy = y * CELL + CELL / 2
        r = CELL * 0.30

        for scale, color in ((1.9, "#2a0f18"), (1.55, "#42131f"), (1.25, "#611a2b")):
            rr = r * scale
            self.canvas.create_oval(
                cx - rr, cy - rr, cx + rr, cy + rr,
                fill=color, outline="", tags="dyn",
            )

        self.canvas.create_oval(
            cx - r, cy - r, cx + r, cy + r,
            fill=C_FOOD, outline="", tags="dyn",
        )
        # 高光
        hr = r * 0.28
        self.canvas.create_oval(
            cx - r * 0.35 - hr, cy - r * 0.35 - hr,
            cx - r * 0.35 + hr, cy - r * 0.35 + hr,
            fill="#ffd6de", outline="", tags="dyn",
        )
        # 小叶子
        lr = r * 0.40
        self.canvas.create_oval(
            cx + r * 0.05 - lr, cy - r * 1.05 - lr * 0.45,
            cx + r * 0.05 + lr, cy - r * 1.05 + lr * 0.45,
            fill="#3ddc97", outline="", tags="dyn",
        )

    # ------------------------------------------------------------------
    # 金果子
    # ------------------------------------------------------------------
    def _draw_bonus(self):
        """画金果子：五角星 + 剩余时间圆环。"""
        bonus = self.game.bonus
        if bonus is None:
            return

        cx = bonus["x"] * CELL + CELL / 2
        cy = bonus["y"] * CELL + CELL / 2
        ratio = max(0.0, min(1.0, bonus["remain"] / bonus["life"]))

        # 倒计时圆环：从 12 点方向开始，顺时针减少。
        # 注意绘制顺序：辉光 → 圆环 → 星，否则圆环会被辉光盖住。
        ring = CELL * 0.44

        # 五角星：先画两层暗金做「辉光」
        outer = CELL * 0.30
        inner = CELL * 0.13

        for scale, color in ((1.9, "#2e2308"), (1.45, "#4a3810")):
            rr = outer * scale
            self.canvas.create_oval(
                cx - rr, cy - rr, cx + rr, cy + rr,
                fill=color, outline="", tags="dyn",
            )

        self.canvas.create_arc(
            cx - ring, cy - ring, cx + ring, cy + ring,
            start=90, extent=-360 * ratio,
            style=tk.ARC, outline=C_GOLD, width=2, tags="dyn",
        )

        points = []
        for i in range(10):
            r = outer if i % 2 == 0 else inner
            angle = math.radians(-90 + i * 36)
            points.extend([cx + math.cos(angle) * r, cy + math.sin(angle) * r])
        self.canvas.create_polygon(points, fill=C_GOLD, outline="#fff1b8", width=1, tags="dyn")

    # ------------------------------------------------------------------
    # 蛇
    # ------------------------------------------------------------------
    def _draw_snake(self):
        """画蛇：相邻两节之间画「圆头粗线」连起来，就是一条连续的蛇。"""
        snake = self.game.snake
        n = len(snake)
        if n == 0:
            return

        # 1) 身体：逐段画线。线的两端是圆头，所以两段相接处自然圆滑。
        for i in range(n - 1):
            x1, y1 = snake[i]
            x2, y2 = snake[i + 1]
            # 穿墙时这两节不相邻，跳过，否则会从屏幕一边拉一条长线到另一边
            if abs(x1 - x2) > 1 or abs(y1 - y2) > 1:
                continue
            color = snake_color((i + 0.5) / max(1, n - 1))
            self.canvas.create_line(
                x1 * CELL + CELL / 2, y1 * CELL + CELL / 2,
                x2 * CELL + CELL / 2, y2 * CELL + CELL / 2,
                width=CELL * 0.70, capstyle=tk.ROUND, fill=color, tags="dyn",
            )

        # 2) 尾巴补一个圆点，让末端看起来是圆的
        tx, ty = snake[-1]
        tr = CELL * 0.35
        tcx = tx * CELL + CELL / 2
        tcy = ty * CELL + CELL / 2
        self.canvas.create_oval(
            tcx - tr, tcy - tr, tcx + tr, tcy + tr,
            fill=snake_color(1.0), outline="", tags="dyn",
        )

        # 3) 蛇头：一个亮色圆 + 两只眼睛
        hx, hy = snake[0]
        cx = hx * CELL + CELL / 2
        cy = hy * CELL + CELL / 2
        hr = CELL * 0.42
        self.canvas.create_oval(
            cx - hr, cy - hr, cx + hr, cy + hr,
            fill="#b6ffdf", outline="#e8fff6", width=1, tags="dyn",
        )

        dx, dy = self.game.direction
        px, py = -dy, dx          # 垂直于前进方向（用来把两只眼睛分到两侧）
        for sign in (1, -1):
            ex = cx + dx * CELL * 0.15 + px * CELL * 0.19 * sign
            ey = cy + dy * CELL * 0.15 + py * CELL * 0.19 * sign
            er = CELL * 0.13
            self.canvas.create_oval(
                ex - er, ey - er, ex + er, ey + er,
                fill="#f2fffa", outline="", tags="dyn",
            )
            pr = er * 0.52
            ppx = ex + dx * er * 0.45
            ppy = ey + dy * er * 0.45
            self.canvas.create_oval(
                ppx - pr, ppy - pr, ppx + pr, ppy + pr,
                fill="#0a3a2c", outline="", tags="dyn",
            )

    # ------------------------------------------------------------------
    # 居中的信息面板
    # ------------------------------------------------------------------
    def _draw_overlay(self, title, desc, hint):
        """在棋盘中间偏上画一块深色面板，显示「准备开始 / 暂停 / 结束」。

        故意往上挪一点，这样开局时棋盘正中的蛇不会被面板完全盖住。
        """
        w, h = 340, 170
        x1 = (BOARD_W - w) / 2
        y1 = BOARD_H / 2 - h / 2 - 88
        x2 = x1 + w
        y2 = y1 + h

        self._round_rect(x1, y1, x2, y2, r=16, fill="#0c1428", outline="#22314f", tags="dyn")

        cx = BOARD_W / 2
        self.canvas.create_text(
            cx, y1 + 46, text=title, fill=C_TEXT,
            font=(FONT_UI, 19, "bold"), tags="dyn",
        )
        self.canvas.create_text(
            cx, y1 + 92, text=desc, fill=C_ACCENT,
            font=(FONT_UI, 11), tags="dyn",
        )
        self.canvas.create_text(
            cx, y1 + 134, text=hint, fill=C_MUTED,
            font=(FONT_UI, 9), tags="dyn",
        )

    # ------------------------------------------------------------------
    # 工具
    # ------------------------------------------------------------------
    def _round_rect(self, x1, y1, x2, y2, r, **kw):
        """画圆角矩形。

        tkinter 没有现成的圆角矩形，用「平滑多边形」模拟：
        把 8 个角和边中点连成多边形，再让 tkinter 把拐角平滑掉。
        """
        r = min(r, (x2 - x1) / 2, (y2 - y1) / 2)
        points = [
            x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
            x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
            x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
        ]
        return self.canvas.create_polygon(points, smooth=True, **kw)
