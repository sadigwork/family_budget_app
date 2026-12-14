import streamlit as st

from config import DEFAULT_IDLE_TIMEOUT_MINUTES
from core.storage import load_vault_data
from ui.dashboard import render_dashboard
from ui.login_view import render_login_gate
from ui.sidebar import render_sidebar

st.set_page_config(
    page_title="متابعة ميزانية الأسرة ومحاكاة الصدمات (د.ل)",
    page_icon="🛡️",
    layout="wide",
)

st.markdown(
    """
    <style>
    /* اتجاه RTL للمحتوى الرئيسي والشريط الجانبي دون كسر الحسابات الهندسية */
    [data-testid="stMain"] .block-container {
        direction: rtl;
        text-align: right;
    }

    [data-testid="stSidebar"] {
        direction: rtl;
        text-align: right;
    }

    /* إخفاء الشريط الجانبي ومساحته بالكامل عند طيه على سطح المكتب */
    [data-testid="stSidebar"][aria-expanded="false"] {
        display: none !important;
        width: 0 !important;
        min-width: 0 !important;
    }

    /* تحسين التجاوب على شاشات الهواتف */
    @media (max-width: 768px) {
        [data-testid="stSidebar"] {
            width: 85vw !important;
            max-width: 340px !important;
        }

        [data-testid="stMain"] .block-container {
            padding-left: 0.75rem !important;
            padding-right: 0.75rem !important;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

configured_timeout = (
    st.session_state.get("budget_data", {})
    .get("settings", {})
    .get("idle_timeout_minutes", DEFAULT_IDLE_TIMEOUT_MINUTES)
)

vault_password = render_login_gate(timeout_minutes=int(configured_timeout))

if "budget_data" not in st.session_state:
    try:
        st.session_state["budget_data"] = load_vault_data(vault_password)
    except Exception as exc:
        st.error(f"تعذر فتح الخزنة المشفرة: {exc}")
        st.stop()

budget_data = st.session_state["budget_data"]
render_sidebar(budget_data, vault_password)
render_dashboard(budget_data, vault_password)