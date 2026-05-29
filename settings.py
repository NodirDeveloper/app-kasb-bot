from database import get_setting, get_all_settings as _get_all


def morning_time() -> str:
    return get_setting("morning_time") or "08:00"


def evening_time() -> str:
    return get_setting("evening_time") or "20:00"


def report_time() -> str:
    return get_setting("report_time") or "22:00"


def morning_msg() -> str:
    return get_setting("morning_msg")


def evening_intro() -> str:
    return get_setting("evening_intro")


def carried_over_msg() -> str:
    return get_setting("carried_over_msg")


def timezone() -> str:
    return get_setting("timezone") or "Asia/Tashkent"


def all_settings() -> list:
    return _get_all()
