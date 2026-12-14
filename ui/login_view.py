import time
import streamlit as st
from core.session import SENSITIVE_KEYS, enforce_idle_timeout, verify_app_password


def render_login_gate(timeout_minutes: int) -> str:
    """
    يتحقق من حالة الجلسة ومهلة عدم النشاط؛ ويعرض واجهة تسجيل الدخول
    ويوقف تنفيذ بقية الصفحة عبر st.stop() إذا لم تكن الجلسة مفتوحة.
    """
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
    st.caption(
        "أدخل كلمة المرور لفتح ميزانية الأسرة وفك تشفير ملف البيانات (`family_budget_data.enc`) محلياً."
    )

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