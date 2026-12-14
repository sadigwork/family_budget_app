import streamlit as st
from config import ENC_DATA_FILE
from core.crypto import reencrypt_vault_file
from core.session import get_remaining_idle_seconds, logout_and_lock
from core.storage import save_vault_data


def render_sidebar(budget_data: dict, vault_password: str) -> dict:
    """يعرض إعدادات الميزانية، تغيير كلمة مرور التشفير، مؤقت الخمول، وزر الخروج."""
    settings = budget_data["settings"]

    with st.sidebar:
        st.header("⚙️ إعدادات الميزانية والأمان")

        monthly_income = st.number_input(
            "الدخل الشهري الأساسي (د.ل)",
            min_value=0.0,
            value=float(settings.get("monthly_income", 3600.0)),
            step=50.0,
            key="sidebar_monthly_income",
        )
        meb_target = st.number_input(
            "مرجع السلة الأساسية MEB (د.ل)",
            min_value=0.0,
            value=float(settings.get("meb_target", 1900.0)),
            step=50.0,
            key="sidebar_meb_target",
        )
        rent_target = st.number_input(
            "مرجع إيجار السكن الشهري (د.ل)",
            min_value=0.0,
            value=float(settings.get("rent_target", 1200.0)),
            step=25.0,
            key="sidebar_rent_target",
        )
        emergency_target = st.number_input(
            "رصيد / هدف صندوق الطوارئ (د.ل)",
            min_value=0.0,
            value=float(settings.get("emergency_target", 6000.0)),
            step=100.0,
            key="sidebar_emergency_target",
        )
        idle_minutes = st.number_input(
            "مهلة القفل التلقائي (دقائق)",
            min_value=1,
            max_value=120,
            value=int(settings.get("idle_timeout_minutes", 10)),
            step=1,
            key="sidebar_idle_minutes",
        )

        if st.button("💾 حفظ وتشفير الإعدادات", use_container_width=True, key="sidebar_save_settings_btn"):
            settings.update(
                {
                    "monthly_income": float(monthly_income),
                    "meb_target": float(meb_target),
                    "rent_target": float(rent_target),
                    "emergency_target": float(emergency_target),
                    "idle_timeout_minutes": int(idle_minutes),
                }
            )
            save_vault_data(budget_data, vault_password, enc_path=ENC_DATA_FILE)
            st.success("تم حفظ الإعدادات وتشفيرها.")

        with st.expander("🔑 تغيير كلمة مرور الخزنة", expanded=False):
            with st.form("rotate_vault_pw_form", clear_on_submit=True):
                old_pw = st.text_input("كلمة المرور الحالية", type="password", key="rot_old_pw")
                new_pw = st.text_input(
                    "كلمة المرور الجديدة (8 أحرف فأكثر)",
                    type="password",
                    key="rot_new_pw",
                )
                confirm_pw = st.text_input(
                    "تأكيد كلمة المرور الجديدة",
                    type="password",
                    key="rot_confirm_pw",
                )
                rotate_submit = st.form_submit_button(
                    "إعادة تشفير الخزنة",
                    use_container_width=True,
                )

                if rotate_submit:
                    if new_pw != confirm_pw:
                        st.error("كلمة المرور الجديدة وتأكيدها غير متطابقين.")
                    else:
                        try:
                            rotated_data = reencrypt_vault_file(
                                vault_path=ENC_DATA_FILE,
                                old_password=old_pw,
                                new_password=new_pw,
                                min_length=8,
                            )
                            st.session_state["vault_password"] = new_pw
                            st.session_state["budget_data"] = rotated_data
                            st.success("تم تغيير كلمة المرور وإعادة تشفير الخزنة بنجاح.")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"تعذر تغيير كلمة المرور: {exc}")

        st.divider()
        active_timeout = int(settings.get("idle_timeout_minutes", 10))
        rem_sec = get_remaining_idle_seconds(active_timeout)
        st.caption(f"⏱️ القفل التلقائي بعد: {rem_sec // 60:02d}:{rem_sec % 60:02d} من الخمول")

        if st.button("🔒 تسجيل الخروج وقفل الخزنة", use_container_width=True, key="sidebar_logout_btn"):
            logout_and_lock()

    return st.session_state["budget_data"]["settings"]