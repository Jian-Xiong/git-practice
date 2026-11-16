# -*- coding: utf-8 -*-
"""贪吃蛇 · 桌面版 —— 启动入口。

这个文件故意写得很短：它只负责「把游戏跑起来」，真正的内容都在
snake_game/ 文件夹里，按职责分了几个模块（见 snake_game/__init__.py 的说明）：

    snake_game/config.py     参数
    snake_game/theme.py      配色与字体
    snake_game/storage.py    最高分存档
    snake_game/audio.py      音效
    snake_game/rules.py      游戏规则（SnakeGame）
    snake_game/renderer.py   绘制（Renderer）
    snake_game/app.py        窗口与交互（SnakeApp）、main()

双击「开始游戏.bat」或直接运行本文件都能玩。
"""

from snake_game.app import main

if __name__ == "__main__":
    main()
