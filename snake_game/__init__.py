# -*- coding: utf-8 -*-
"""snake_game —— 贪吃蛇桌面版的全部代码，按职责拆成几个模块。

阅读顺序（也是依赖方向，越下面的越依赖上面的）：

    config.py    参数：棋盘大小、速度、分数、文件路径（想调手感只改这里）
    theme.py     配色与字体：颜色常量、lerp_color、snake_color
    storage.py   存档：最高分的读 / 写（失败也不影响游戏）
    audio.py     音效：用 winsound 发短音，放后台线程避免卡画面
    rules.py     规则：SnakeGame，蛇怎么走/怎么吃/怎么死（不依赖 tkinter）
    renderer.py  绘制：Renderer，把状态画到 Canvas（圆角、渐变、发光、压暗）
    app.py       界面：SnakeApp 窗口与按钮、键盘、定时器；main() 启动

分层原则：
    - rules.py 不认识 tkinter，所以能不开窗口直接测；
    - renderer.py 只画不改状态，换皮肤不用碰交互；
    - app.py 只做接线和状态切换，不重复实现规则或画法。

这个文件本身故意不 import 任何子模块：这样 `import snake_game.rules`
做规则测试时不会顺带把 tkinter 窗口那套东西加载进来。
"""
