# -*- coding: utf-8 -*-
"""اعلان‌های toast ویندوز."""
import ctypes
import threading


def toast(title, message, duration=5):
    """نمایش اعلان ساده با MessageBox غیرمسدودکننده در thread جدا."""
    def _run():
        try:
            # Try win11toast if available
            from win11toast import notify
            notify(title=title, body=message, duration="short")
            return
        except Exception:
            pass
        try:
            # PowerShell BurntToast / balloon via [Windows.UI.Notifications]
            # Fallback: system tray balloon via Shell_NotifyIcon is complex;
            # use a topmost MessageBox with MB_TOPMOST | MB_ICONINFORMATION as last resort
            MB_ICONINFORMATION = 0x40
            MB_TOPMOST = 0x40000
            MB_SETFOREGROUND = 0x10000
            ctypes.windll.user32.MessageBoxW(
                None, str(message), str(title),
                MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND
            )
        except Exception:
            pass

    threading.Thread(target=_run, daemon=True).start()


def toast_quiet(title, message):
    """اعلان بدون MessageBox — فقط win11toast یا PowerShell."""
    def _run():
        try:
            from win11toast import notify
            notify(title=title, body=message, duration="short")
            return
        except Exception:
            pass
        try:
            import subprocess
            # Use PowerShell toast via Windows Runtime
            ps = f'''
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
$template = @"
<toast><visual><binding template="ToastGeneric">
<text>{_xml_escape(title)}</text>
<text>{_xml_escape(message)}</text>
</binding></visual></toast>
"@
$xml = New-Object Windows.Data.Xml.Dom.XmlDocument
$xml.LoadXml($template)
$toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("Study Lock").Show($toast)
'''
            subprocess.Popen(
                ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
                creationflags=0x08000000,
            )
        except Exception:
            pass

    threading.Thread(target=_run, daemon=True).start()


def _xml_escape(s):
    return (str(s)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;"))
