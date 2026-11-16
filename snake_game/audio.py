# -*- coding: utf-8 -*-
"""audio.py —— 音效。

用 Windows 自带的 winsound 发「哔」声，不需要任何音频文件。
单独成一个文件，是因为它和游戏规则、界面都没关系：
规则只管「吃到了」，界面只决定「什么时候叫一声」，怎么发声是这里的事。
"""

import os
import threading


def beep(freq, duration_ms=70):
    """发一个短音（freq 是频率，单位赫兹）。

    注意：winsound.Beep() 是**阻塞**的——响多久，调用它的线程就停多久。
    所以这里丢进后台线程播放，否则画面会一顿一顿。
    daemon=True 表示程序关了线程也跟着结束，不会残留进程。
    """
    if os.name != "nt":       # 非 Windows 系统直接跳过（不影响游戏）
        return

    def _play():
        try:
            import winsound
            winsound.Beep(int(freq), int(duration_ms))
        except Exception:
            pass

    threading.Thread(target=_play, daemon=True).start()
