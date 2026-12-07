# -*- coding: utf-8 -*-
"""تاریخ شمسی و فرمت فارسی."""
import datetime as dt
import time

J_MONTHS = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
            "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]
WEEKDAYS = ["دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه", "شنبه", "یکشنبه"]
_FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
_EN = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def g2j(gy, gm, gd):
    g_d_m = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy + 1 if gm > 2 else gy
    days = (355666 + 365 * gy + (gy2 + 3) // 4 - (gy2 + 99) // 100
            + (gy2 + 399) // 400 + gd + g_d_m[gm - 1])
    jy = -1595 + 33 * (days // 12053)
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        jm, jd = 1 + days // 31, 1 + days % 31
    else:
        jm, jd = 7 + (days - 186) // 30, 1 + (days - 186) % 30
    return jy, jm, jd


def j2g(jy, jm, jd):
    jy2 = jy + 1595
    days = -355668 + 365 * jy2 + (jy2 // 33) * 8 + ((jy2 % 33) + 3) // 4 + jd
    if jm < 7:
        days += (jm - 1) * 31
    else:
        days += (jm - 7) * 30 + 186
    gy = 400 * (days // 146097)
    days %= 146097
    if days > 36524:
        days -= 1
        gy += 100 * (days // 36524)
        days %= 36524
        if days >= 365:
            days += 1
    gy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        gy += (days - 1) // 365
        days = (days - 1) % 365
    gd = days + 1
    sal_a = [0, 31, 29 if (gy % 4 == 0 and gy % 100 != 0) or (gy % 400 == 0) else 28,
             31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    gm = 1
    while gm <= 12 and gd > sal_a[gm]:
        gd -= sal_a[gm]
        gm += 1
    return gy, gm, gd


def fa(x):
    return str(x).translate(_FA)


def en(s):
    return str(s).translate(_EN)


def jfmt(d, long=True):
    jy, jm, jd = g2j(d.year, d.month, d.day)
    if long:
        return f"{WEEKDAYS[d.weekday()]} {fa(jd)} {J_MONTHS[jm - 1]} {fa(jy)}"
    return fa(f"{jy}/{jm:02d}/{jd:02d}")


def jshort(d):
    jy, jm, jd = g2j(d.year, d.month, d.day)
    return f"{fa(jd)} {J_MONTHS[jm - 1]}"


def jparts(d):
    return g2j(d.year, d.month, d.day)


def hm(ts):
    return fa(time.strftime("%H:%M", time.localtime(ts)))


def dur(sec):
    m = int(round(max(0, sec) / 60))
    h, mm = divmod(m, 60)
    if h and mm:
        return f"{fa(h)} ساعت و {fa(mm)} دقیقه"
    if h:
        return f"{fa(h)} ساعت"
    return f"{fa(mm)} دقیقه"


def dur_short(sec):
    m = int(max(0, sec) // 60)
    h, mm = divmod(m, 60)
    return fa(f"{h}:{mm:02d}")


def day_of(ts):
    return dt.date.fromtimestamp(ts).isoformat()


def midnight(d):
    return dt.datetime.combine(d, dt.time()).timestamp()


def days_in_jmonth(jy, jm):
    if jm <= 6:
        return 31
    if jm <= 11:
        return 30
    # leap check via converting day 30 of Esfand
    gy, gm, gd = j2g(jy, 12, 30)
    jy2, jm2, jd2 = g2j(gy, gm, gd)
    return 30 if (jy2 == jy and jm2 == 12 and jd2 == 30) else 29
