"""أدوات تنسيق نصوص عربية/رقمية لمنع انقلاب الأرقام والإشارات في واجهة RTL."""

_LRI = "\u2066"  # Left-to-Right Isolate
_PDI = "\u2069"  # Pop Directional Isolate


def ltr(text: str) -> str:
    """يعزل نصاً لاتينياً/رقمياً داخل سياق عربي كي لا يعيد الخوارزم ترتيبه.

    مثال: النسبة "200.0%" كانت تُعرض "(%200.0)" بدون العزل، والآن تظهر صحيحة.
    """
    return f"{_LRI}{text}{_PDI}"


def fmt_money(value: float, digits: int = 1) -> str:
    """تنسيق مبلغ مع عزل اتجاهي (بدون رمز العملة)."""
    return ltr(f"{float(value):,.{digits}f}")


def fmt_pct(value: float, digits: int = 1) -> str:
    """تنسيق نسبة مئوية مع عزل اتجاهي، مثل "12.5%"."""
    return ltr(f"{float(value):.{digits}f}%")


def fmt_clock(total_seconds: int) -> str:
    """تنسيق عدّاد بصيغة MM:SS مع عزل اتجاهي."""
    total_seconds = max(int(total_seconds), 0)
    return ltr(f"{total_seconds // 60:02d}:{total_seconds % 60:02d}")
