# -*- coding: utf-8 -*-
"""storage.py —— 最高分的读取与保存。

单独一个文件，是因为「存档」是游戏规则之外的事：
规则算分，存不存得进磁盘跟规则无关。这里所有失败都被吞掉，
绝不让存档问题影响开游戏。
"""

import json

from .config import SCORE_FILE


def load_best():
    """读取最高分。文件不存在或内容损坏时返回 0。"""
    try:
        with open(SCORE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        best = int(data.get("best", 0))
        return best if best > 0 else 0
    except Exception:
        return 0


def save_best(best):
    """保存最高分。写不进去也不报错（比如文件被占用或目录只读）。"""
    try:
        with open(SCORE_FILE, "w", encoding="utf-8") as f:
            json.dump({"best": int(best)}, f, ensure_ascii=False, indent=2)
    except Exception:
        pass
