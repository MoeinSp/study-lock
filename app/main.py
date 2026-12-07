# -*- coding: utf-8 -*-
"""Study Lock — نقطه ورود."""
import os
import sys

# ensure app package dir on path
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
        width=1200,
        height=800,
        min_size=(980, 640),
        background_color="#0c1220",
        text_select=True,
    )
    api.set_window(window)

    def on_closing():
        if api.lock.active:
            return False  # prevent close while locked
        return True

    window.events.closing += on_closing

    webview.start(debug=bool(os.environ.get("STUDYLOCK_DEBUG")))


if __name__ == "__main__":
    os.chdir(app_dir())
    main()
