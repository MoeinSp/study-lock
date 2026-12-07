# -*- coding: utf-8 -*-
"""Study Lock — نقطه ورود."""
import os
import sys

APP_DIR = os.path.dirname(os.path.abspath(__file__))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

import webview

from paths import data_file, web_index, app_dir
from store import Store
from api import Api


def main():
    store = Store(data_file())
    api = Api(store)
    index = web_index()
    if not os.path.exists(index):
        raise SystemExit(f"UI not found: {index}")

    window = webview.create_window(
        "Study Lock",
        url=index,
        js_api=api,
        width=1240,
        height=820,
        min_size=(960, 640),
        background_color="#0a0f16",
        text_select=True,
        frameless=True,
        easy_drag=False,
        maximized=False,
    )
    api.set_window(window)

    def on_closing():
        if api.lock.active:
            return False
        return True

    window.events.closing += on_closing
    webview.start(debug=bool(os.environ.get("STUDYLOCK_DEBUG")))


if __name__ == "__main__":
    os.chdir(app_dir())
    main()
