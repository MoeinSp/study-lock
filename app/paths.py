# -*- coding: utf-8 -*-
"""مسیرهای برنامه و داده (پرتابل و نصب‌شده)."""
import os
import sys


def app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def resource_dir():
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", app_dir())
    return app_dir()


def _is_program_files(path):
    path = os.path.normcase(os.path.abspath(path))
    candidates = [
        os.environ.get("ProgramFiles", r"C:\Program Files"),
        os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs"),
    ]
    for c in candidates:
        if not c:
            continue
        c = os.path.normcase(os.path.abspath(c))
        if path.startswith(c + os.sep) or path == c:
            return True
    return False


def _installed_marker():
    return os.path.exists(os.path.join(app_dir(), "installed.flag"))


def is_installed_mode():
    if os.environ.get("STUDYLOCK_PORTABLE") == "1":
        return False
    if os.environ.get("STUDYLOCK_INSTALLED") == "1":
        return True
    if _installed_marker():
        return True
    if getattr(sys, "frozen", False) and _is_program_files(app_dir()):
        return True
    return False


def data_dir():
    if is_installed_mode():
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        d = os.path.join(base, "StudyLock", "data")
    else:
        d = os.path.join(app_dir(), "data")
    os.makedirs(d, exist_ok=True)
    return d


def data_file():
    return os.path.join(data_dir(), "study_data.json")


def web_index():
    return os.path.join(resource_dir(), "web", "index.html")
