import hashlib
import hmac
import time
import streamlit as st
from config import DEFAULT_IDLE_TIMEOUT_MINUTES, EXPECTED_PASSWORD_HASH

SENSITIVE_KEYS = [
    "authenticated",
    "vault_password",
    "budget_data",
]


def verify_app_password(plain_password: str) -> bool:
    """يتحقق من كلمة المرور عبر مقارنة تجزئة SHA-256 بأمان."""
    if not plain_password:
        return False
    candidate_hash = hashlib.sha256(plain_password.encode("utf-8")).hexdigest()
    return hmac.compare_digest(candidate_hash, EXPECTED_PASSWORD_HASH)


def clear_sensitive_session(reason: str | None = None) -> None:
    """يمسح كلمة مرور التشفير والبيانات الحساسة فوراً من st.session_state."""
    for key in SENSITIVE_KEYS:
        st.session_state.pop(key, None)

    st.session_state.pop("last_activity_ts", None)
    st.session_state["session_epoch"] = st.session_state.get("session_epoch", 0) + 1
    if reason:
        st.session_state["lock_notice"] = reason


def logout_and_lock() -> None:
    """يقفل الجلسة يدوياً ويمسح كلمة المرور فوراً."""
    clear_sensitive_session(reason="تم تسجيل الخروج وقفل الخزنة بنجاح.")
    st.rerun()


def touch_activity() -> None:
    """يحدّث الطابع الزمني لآخر نشاط للمستخدم."""
    if st.session_state.get("authenticated", False):
        st.session_state["last_activity_ts"] = time.time()


def enforce_idle_timeout(timeout_minutes: int = DEFAULT_IDLE_TIMEOUT_MINUTES) -> None:
    """يقفل الجلسة تلقائياً عند تجاوز فترة عدم النشاط المحددة."""
    if not st.session_state.get("authenticated", False):
        return

    timeout_seconds = max(1, int(timeout_minutes)) * 60
    now = time.time()
    last_ts = st.session_state.get("last_activity_ts")

    if last_ts is None:
        st.session_state["last_activity_ts"] = now
        return

    elapsed = now - float(last_ts)
    if elapsed >= timeout_seconds:
        clear_sensitive_session(
            reason=(
                f"تم قفل الجلسة ومسح كلمة مرور التشفير تلقائياً بعد "
                f"{int(timeout_minutes)} دقيقة من عدم النشاط."
            )
        )
        st.rerun()

    st.session_state["last_activity_ts"] = now


def get_remaining_idle_seconds(timeout_minutes: int = DEFAULT_IDLE_TIMEOUT_MINUTES) -> int:
    """يعيد الثواني المتبقية التقريبية قبل القفل التلقائي."""
    timeout_seconds = max(1, int(timeout_minutes)) * 60
    last_ts = st.session_state.get("last_activity_ts")
    if last_ts is None:
        return timeout_seconds
    return max(0, int(timeout_seconds - (time.time() - float(last_ts))))


def require_unlocked_session(
    timeout_minutes: int = DEFAULT_IDLE_TIMEOUT_MINUTES,
) -> str:
    """يعرض شاشة الدخول إذا كانت الجلسة مقفلة ويعيد كلمة مرور التشفير عند النجاح."""
    enforce_idle_timeout(timeout_minutes=timeout_minutes)

    is_auth = bool(st.session_state.get("authenticated", False))
    vault_pw = st.session_state.get("vault_password", "")

    if is_auth and isinstance(vault_pw, str) and len(vault_pw) > 0:
        return vault_pw

    for key in SENSITIVE_KEYS:
        st.session_state.pop(key, None)

    notice = st.session_state.pop("lock_notice", None)
    if notice:
        st.warning(notice)

    st.markdown("## 🔐 تسجيل الدخول وفتح الخزنة المشفرة")
    st.caption("أدخل كلمة المرور لفتح ميزانية الأسرة وفك تشفير ملف البيانات محلياً.")

    epoch = st.session_state.get("session_epoch", 0)
    with st.form(f"login_form_{epoch}", clear_on_submit=True):
        password_input = st.text_input(
            "كلمة المرور",
            type="password",
            key=f"login_pw_{epoch}",
        )
        submitted = st.form_submit_button("فتح الخزنة", use_container_width=True)

        if submitted:
            if verify_app_password(password_input):
                st.session_state["authenticated"] = True
                st.session_state["vault_password"] = password_input
                st.session_state["last_activity_ts"] = time.time()
                st.rerun()
            else:
                st.error("كلمة المرور غير صحيحة.")

    st.stop()