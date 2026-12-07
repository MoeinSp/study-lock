# -*- coding: utf-8 -*-
"""مسیرهای برنامه و داده (پرتابل)."""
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


def data_dir():
    d = os.path.join(app_dir(), "data")
    os.makedirs(d, exist_ok=True)
    return d


def data_file():
    return os.path.join(data_dir(), "study_data.json")


def web_index():
    return os.path.join(resource_dir(), "web", "index.html")
