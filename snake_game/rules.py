# -*- coding: utf-8 -*-
"""rules.py —— 纯游戏规则（SnakeGame）。

这个模块里**不出现 tkinter**：它只负责算「蛇现在在哪、往哪走、吃到没有、
死没死」，不负责画。好处是：

  - 可以不开窗口、直接 import 进来跑测试（我确实是这么测的）；
  - 想换界面（pygame、网页、命令行）时，这个文件一行都不用改。

坐标约定：格子用 (x, y) 表示，左上角是 (0, 0)，向右 x 增大，向下 y 增大。
snake 是一个列表，**索引 0 是蛇头**，最后一个是蛇尾。
"""

import random

from .config import (
    BONUS_EVERY,
    BONUS_LIFETIME,
    BONUS_SCORE,
    COLS,
    DELAY_STEP,
    BASE_DELAY,
    FOOD_SCORE,
    LEVEL_EVERY,
    MAX_LEVEL,
    MIN_DELAY,
    ROWS,
)


class SnakeGame:
    """一局游戏的全部状态和规则。"""

    def __init__(self, best=0):
        self.best = best          # 历史最高分
        self.wrap = False         # 是否开启穿墙模式
        self.reset()

    # ------------------------------------------------------------------
    # 开局 / 重置
    # ------------------------------------------------------------------
    def reset(self):
        """把这一局恢复成初始状态：蛇长 3 节，朝右，分数清零。"""
        cx, cy = COLS // 2, ROWS // 2
        # 蛇头在前，身体在左后方，这样开局向右走不会撞到自己
        self.snake = [(cx, cy), (cx - 1, cy), (cx - 2, cy)]

        self.direction = (1, 0)   # 当前方向：向右
        self.pending = []         # 待执行的转向（最多缓存 2 个，防止手快被吞）

        self.score = 0
        self.eaten = 0            # 一共吃了几个普通果子（用来算等级）
        self.level = 1
        self.record = False       # 本局是否破了自己的纪录

        self.food = (0, 0)
        self.bonus = None         # 金果子：{"x","y","remain","life"}，没有就是 None

        self.game_over = False
        self.paused = True        # 开局先暂停，等玩家按空格

        self._place_food()

    # ------------------------------------------------------------------
    # 只读属性
    # ------------------------------------------------------------------
    @property
    def delay(self):
        """当前每一步的间隔（毫秒）。等级越高越快，但不会快过 MIN_DELAY。"""
        return max(MIN_DELAY, BASE_DELAY - (self.level - 1) * DELAY_STEP)

    @property
    def head(self):
        return self.snake[0]

    # ------------------------------------------------------------------
    # 随机放置食物
    # ------------------------------------------------------------------
    def _free_cells(self):
        """返回所有「空着的格子」，用于随机放食物。"""
        occupied = set(self.snake)
        occupied.add(self.food)
        if self.bonus is not None:
            occupied.add((self.bonus["x"], self.bonus["y"]))
        return [
            (x, y)
            for y in range(ROWS)
            for x in range(COLS)
            if (x, y) not in occupied
        ]

    def _place_food(self):
        """在空格子里随机挑一个放普通果子。"""
        cells = self._free_cells()
        if cells:
            self.food = random.choice(cells)

    def _spawn_bonus(self):
        """刷一个金果子（有空位才刷）。"""
        cells = self._free_cells()
        if not cells:
            return
        x, y = random.choice(cells)
        self.bonus = {
            "x": x,
            "y": y,
            "remain": BONUS_LIFETIME,   # 还能存在多久（毫秒）
            "life": BONUS_LIFETIME,     # 总时长，用来算倒计时圆环的比例
        }

    # ------------------------------------------------------------------
    # 输入：转向
    # ------------------------------------------------------------------
    def turn(self, dx, dy):
        """玩家按方向键时调用。

        规则：
          - 不能原地掉头（向右走时按左，会直接撞死自己，所以忽略）；
          - 相同方向重复按没有意义，忽略；
          - 最多缓存 2 个转向，这样快速「上、右」两连按不会丢操作。
        """
        base = self.pending[-1] if self.pending else self.direction
        if (dx, dy) == base:
            return
        if (dx, dy) == (-base[0], -base[1]):
            return
        if len(self.pending) >= 2:
            return
        self.pending.append((dx, dy))

    # ------------------------------------------------------------------
    # 走一步（核心逻辑）
    # ------------------------------------------------------------------
    def step(self):
        """让蛇向前走一格，返回本步发生了什么（给界面用来放音效）。

        返回值形如：
            {"ate_food": False, "ate_bonus": False, "died": False, "level_up": False}
        """
        events = {"ate_food": False, "ate_bonus": False, "died": False, "level_up": False}

        if self.game_over or self.paused:
            return events

        # 1) 从队列里取出一个转向
        if self.pending:
            self.direction = self.pending.pop(0)

        hx, hy = self.head
        dx, dy = self.direction
        nx, ny = hx + dx, hy + dy

        # 2) 算出新的头在哪：穿墙模式取模，否则检查是否撞墙
        if self.wrap:
            nx %= COLS
            ny %= ROWS
        elif not (0 <= nx < COLS and 0 <= ny < ROWS):
            self.game_over = True
            events["died"] = True
            return events

        # 3) 判断这一步会不会吃到东西（吃到就不缩短，也就是「长一格」）
        hit_food = (nx, ny) == self.food
        hit_bonus = self.bonus is not None and (nx, ny) == (self.bonus["x"], self.bonus["y"])
        grows = hit_food or hit_bonus

        # 4) 撞自己了吗？注意：不吃东西时尾巴这一步会移开，可以踩上去
        body = self.snake if grows else self.snake[:-1]
        if (nx, ny) in body:
            self.game_over = True
            events["died"] = True
            return events

        # 5) 真正移动：头插到最前面；没吃到东西就把尾巴弹掉
        self.snake.insert(0, (nx, ny))
        if not grows:
            self.snake.pop()

        # 6) 结算计分
        if hit_bonus:
            self.score += BONUS_SCORE
            self.bonus = None
            events["ate_bonus"] = True

        if hit_food:
            self.score += FOOD_SCORE
            self.eaten += 1
            events["ate_food"] = True

            new_level = min(MAX_LEVEL, 1 + self.eaten // LEVEL_EVERY)
            if new_level != self.level:
                self.level = new_level
                events["level_up"] = True

            self._place_food()                                # 换个新果子
            if self.eaten % BONUS_EVERY == 0 and self.bonus is None:
                self._spawn_bonus()                           # 到点刷金果子

        # 7) 金果子倒计时（按「一步」的时间扣，暂停时不会扣）
        if self.bonus is not None:
            self.bonus["remain"] -= self.delay
            if self.bonus["remain"] <= 0:
                self.bonus = None

        # 8) 更新最高分
        if self.score > self.best:
            self.best = self.score
            self.record = True

        return events
