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
    /* 1) اتجاه التطبيق من اليمين لليسار. تطبيقه على حاوية العرض يقلب ترتيب
       الشريط الجانبي والمحتوى تلقائياً، فيصبح الشريط على اليمين. */
    [data-testid="stApp"],
    [data-testid="stAppViewContainer"] {
        direction: rtl;
    }

    /* 2) الشريط الجانبي على اليمين مع حد فاصل على حافته اليسرى */
    [data-testid="stSidebar"] {
        direction: rtl;
        text-align: right;
        border-right: none;
        border-left: 1px solid rgba(15, 23, 42, 0.12);
    }

    /* 3) المحتوى الرئيسي: اتجاه ومحاذاة صحيحة، مع تقييد العرض لأسطر القراءة */
    [data-testid="stMain"] .block-container,
    [data-testid="stSidebarUserContent"] {
        direction: rtl;
        text-align: right;
    }

    /* 4) يفرض Streamlit محاذاة يسارية على عناصر الماركداون، لذا نُبطلها صراحةً
       لكل عناوين ونصوص وملاحظات الواجهة */
    [data-testid="stMarkdown"],
    [data-testid="stMarkdown"] p,
    [data-testid="stMarkdown"] li,
    [data-testid="stMarkdown"] ul,
    [data-testid="stMarkdown"] ol,
    [data-testid="stMarkdown"] h1,
    [data-testid="stMarkdown"] h2,
    [data-testid="stMarkdown"] h3,
    [data-testid="stMarkdown"] h4,
    [data-testid="stMarkdownContainer"],
    [data-testid="stHeading"],
    [data-testid="stCaptionContainer"],
    [data-testid="stCaptionContainer"] p,
    [data-testid="stAlert"] p {
        direction: rtl !important;
        text-align: right !important;
    }

    /* 5) شريط التقدم يمتلئ من اليمين لليسار.
       Streamlit يرسم التعبئة بعرض كامل ثم يزحف بها يساراً بنسبة مئوية، لذا
       قلب المسار أفقياً يجعل الفراغ يظهر على اليسار بدل اليمين. */
    [data-testid="stProgressBarTrack"] {
        direction: rtl !important;
        transform: scaleX(-1);
    }

    /* 6) إبقاء نصوص الأزرار في الوسط (قاعدة المحاذاة أعلاه تخص النصوص فقط) */
    [data-testid="stButton"] p,
    [data-testid="stDownloadButton"] p,
    [data-testid="stFormSubmitButton"] p,
    [data-testid="stBaseButton-secondary"] p {
        text-align: center !important;
    }

    /* 7) جدول المعاملات بديل عن st.dataframe (التي تُرسم على canvas ولا تدعم RTL) */
    .rtl-table-wrap {
        max-height: 420px;
        overflow: auto;
        border: 1px solid rgba(15, 23, 42, 0.12);
        border-radius: 10px;
        margin-top: 0.35rem;
    }

    table.rtl-table {
        width: 100%;
        border-collapse: collapse;
        direction: rtl;
        text-align: right;
        font-size: 0.9rem;
    }

    table.rtl-table thead th {
        position: sticky;
        top: 0;
        z-index: 1;
        background: #F4F6F9;
        font-weight: 700;
        white-space: nowrap;
    }

    table.rtl-table th,
    table.rtl-table td {
        padding: 0.5rem 0.65rem;
        border-bottom: 1px solid rgba(15, 23, 42, 0.08);
        white-space: nowrap;
        vertical-align: middle;
    }

    table.rtl-table td.txt {
        white-space: normal;
        min-width: 8rem;
    }

    table.rtl-table td.num,
    table.rtl-table th.num {
        text-align: center;
        font-variant-numeric: tabular-nums;
    }

    table.rtl-table tbody tr:hover {
        background: #F8FAFC;
    }

    /* 8) إخفاء الشريط الجانبي بالكامل عند طيه.
       صفة aria-expanded موجودة على زر الطي لا على العنصر نفسه، لذا نستخدم ظهور
       زر التوسيع في الترويسة كعلامة على أن الشريط مطوي. */
    html:has([data-testid="stExpandSidebarButton"]) [data-testid="stSidebar"] {
        display: none !important;
    }

    /* 9) تكييف التخطيط على الشاشات المتوسطة: لفّ الأعمدة بدل ضغطها */
    @media (max-width: 1100px) {
        [data-testid="stMain"] [data-testid="stHorizontalBlock"] {
            flex-wrap: wrap !important;
            row-gap: 0.6rem !important;
        }

        [data-testid="stMain"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
            flex: 1 1 calc(50% - 0.6rem) !important;
            width: auto !important;
            min-width: 0 !important;
        }

        [data-testid="stMetricValue"] {
            font-size: 1.55rem !important;
        }
    }

    /* 10) الهواتف: عمود واحد لكل صف */
    @media (max-width: 560px) {
        [data-testid="stMain"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
            flex: 1 1 100% !important;
        }

        [data-testid="stMetricValue"] {
            font-size: 1.9rem !important;
        }

        [data-testid="stMain"] h1 {
            font-size: 1.7rem !important;
            line-height: 1.35 !important;
        }

        [data-testid="stMain"] h2,
        [data-testid="stMain"] h3 {
            font-size: 1.15rem !important;
        }
    }

    /* 11) تحسين التجاوب على شاشات الهواتف (نفس نقطة تحوّل Streamlit للدرج) */
    @media (max-width: 640px) {
        [data-testid="stSidebar"] {
            width: 85vw !important;
            max-width: 340px !important;
        }

        [data-testid="stMain"] .block-container {
            padding-left: 0.6rem !important;
            padding-right: 0.6rem !important;
            padding-top: 3.5rem !important;
        }

        /* منع فيض الجدول على الشاشات الضيقة */
        table.rtl-table {
            font-size: 0.82rem;
        }
    }

    /* 12) عناوين المؤشرات تلتف بدل أن تُقصّ بنقاط */
    [data-testid="stMetricLabel"] {
        white-space: normal !important;
        overflow: visible !important;
        text-overflow: clip !important;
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