# -*- coding: utf-8 -*-
"""پخش صدای هشدار پایان جلسه."""
import os
import sys
import threading
import winsound


def _asset_path(name):
    if getattr(sys, "frozen", False):
        base = sys._MEIPASS  # type: ignore
    else:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "web", "assets", name)


def play_finish(enabled=True):
    if not enabled:
        return

    def _run():
        wav = _asset_path("finish.wav")
        try:
            if os.path.exists(wav):
                winsound.PlaySound(wav, winsound.SND_FILENAME | winsound.SND_ASYNC)
            else:
                # System asterisk as fallback
                winsound.MessageBeep(winsound.MB_ICONASTERISK)
        except Exception:
            try:
                winsound.MessageBeep(-1)
            except Exception:
                pass

    threading.Thread(target=_run, daemon=True).start()


def play_reminder(enabled=True):
    if not enabled:
        return

    def _run():
        try:
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        except Exception:
            pass

    threading.Thread(target=_run, daemon=True).start()
