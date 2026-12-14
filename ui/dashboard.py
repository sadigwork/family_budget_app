from datetime import date
import pandas as pd
import streamlit as st
from config import CATEGORIES, ENC_DATA_FILE
from core.analytics import (
    build_transactions_df,
    filter_df_by_month,
    get_available_months,
    simulate_emergency_fund_runway,
)
from core.exporter import to_csv_bytes, to_formatted_excel_bytes
from core.storage import save_vault_data


def _render_progress_row(title: str, spent: float, target: float, note: str = "") -> None:
    safe_target = float(target) if target and target > 0 else 0.0
    ratio = (spent / safe_target) if safe_target > 0 else 0.0
    bar_val = min(max(ratio, 0.0), 1.0)
    pct_str = f"{ratio * 100:.1f}%" if safe_target > 0 else "غير محدد"
    diff = spent - safe_target
    diff_str = (
        f"تجاوز بمقدار {diff:,.1f} د.ل"
        if diff > 0
        else f"متبقٍ ضمن الحد {abs(diff):,.1f} د.ل"
    )

    c_left, c_right = st.columns([2, 3])
    with c_left:
        st.markdown(f"**{title}**")
        st.caption(f"{spent:,.1f} / {safe_target:,.1f} د.ل ({pct_str}) — {diff_str}")
        if note:
            st.caption(note)
    with c_right:
        st.progress(bar_val)
        if ratio > 1.0:
            st.caption(f"⚠️ تجاوز الحد المرجعي بنسبة {(ratio - 1.0) * 100:.1f}%")


def render_dashboard(budget_data: dict, vault_password: str) -> None:
    """يرسم لوحة الميزانية مقسمة إلى تبويب الإحصاءات والمحاكاة وتبويب المعاملات."""
    settings = budget_data["settings"]
    transactions = budget_data["transactions"]

    st.title("ميزانية الأسرة الليبية ومحاكاة الصدمات (د.ل)")

    df_all = build_transactions_df(transactions)
    available_months = get_available_months(df_all)
    month_options = ["الكل"] + available_months
    current_ym = date.today().strftime("%Y-%m")
    default_idx = month_options.index(current_ym) if current_ym in month_options else 1

    epoch = st.session_state.get("session_epoch", 0)

    col_month, col_csv, col_xlsx = st.columns([2, 1, 1])
    with col_month:
        selected_month = st.selectbox(
            "الشهر المحدد للمعاينة والتصدير",
            options=month_options,
            index=default_idx,
            key=f"dashboard_selected_month_{epoch}",
        )

    df_period = filter_df_by_month(df_all, selected_month)
    file_suffix = "all_months" if selected_month == "الكل" else selected_month

    with col_csv:
        st.write("")
        st.download_button(
            label=f"⬇️ CSV ({selected_month})",
            data=to_csv_bytes(df_period),
            file_name=f"family_budget_{file_suffix}.csv",
            mime="text/csv",
            use_container_width=True,
            key=f"export_csv_btn_{selected_month}_{epoch}",
        )

    with col_xlsx:
        st.write("")
        st.download_button(
            label=f"📊 Excel ({selected_month})",
            data=to_formatted_excel_bytes(df_period, settings, period_label=selected_month),
            file_name=f"family_budget_{file_suffix}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
            key=f"export_xlsx_btn_{selected_month}_{epoch}",
        )

    expenses_total = (
        float(df_period.loc[df_period["النوع"] == "مصروف", "المبلغ (د.ل)"].sum())
        if not df_period.empty
        else 0.0
    )
    extra_income_total = (
        float(df_period.loc[df_period["النوع"] == "دخل إضافي", "المبلغ (د.ل)"].sum())
        if not df_period.empty
        else 0.0
    )
    effective_income = float(settings.get("monthly_income", 3600.0)) + extra_income_total

    tab_stats, tab_tx = st.tabs(["📊 الإحصاءات والمحاكاة", "🧾 المعاملات"])

    with tab_stats:
        net_balance = effective_income - expenses_total
        baseline_gap = effective_income - (
            float(settings.get("meb_target", 1900.0)) + float(settings.get("rent_target", 1200.0))
        )

        st.subheader("📌 مؤشرات الأداء الفورية")
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("الدخل المتاح", f"{effective_income:,.1f} د.ل")
        k2.metric("إجمالي المصروفات", f"{expenses_total:,.1f} د.ل")
        k3.metric("الفائض / العجز الفعلي", f"{net_balance:,.1f} د.ل")
        k4.metric("الفارق مقابل MEB والإيجار", f"{baseline_gap:,.1f} د.ل")

        st.subheader("📏 مقارنة الإنفاق الفعلي مقابل سلة MEB والإيجار")
        exp_period = (
            df_period[df_period["النوع"] == "مصروف"] if not df_period.empty else pd.DataFrame()
        )
        if not exp_period.empty:
            rent_spent = float(
                exp_period.loc[exp_period["الفئة"] == "السكن والإيجار", "المبلغ (د.ل)"].sum()
            )
            non_rent_spent = float(
                exp_period.loc[exp_period["الفئة"] != "السكن والإيجار", "المبلغ (د.ل)"].sum()
            )

            _render_progress_row(
                title="السكن والإيجار مقابل الحد المرجعي",
                spent=rent_spent,
                target=float(settings.get("rent_target", 1200.0)),
            )
            _render_progress_row(
                title="المصروفات غير السكنية مقابل سلة MEB",
                spent=non_rent_spent,
                target=float(settings.get("meb_target", 1900.0)),
                note="يقيس التزام الإنفاق التشغيلي والغذائي بمعيار سلة MEB.",
            )
        else:
            st.info("لا توجد مصروفات مسجلة في الفترة المختارة.")

        st.subheader("📉 محاكاة استنزاف صندوق الطوارئ والقدرة الشرائية")
        s1, s2, s3 = st.columns(3)
        sim_inf = s1.slider(
            "معدل التضخم السنوي المتوقع (%)",
            min_value=5,
            max_value=80,
            value=35,
            step=5,
            key=f"sim_inf_{epoch}",
        )
        sim_months = s2.slider(
            "أفق المحاكاة (أشهر)",
            min_value=6,
            max_value=36,
            value=18,
            step=3,
            key=f"sim_months_{epoch}",
        )
        sim_rent = s3.number_input(
            "الإيجار المعتمد في المحاكاة (د.ل)",
            min_value=0.0,
            value=float(settings.get("rent_target", 1200.0)),
            step=50.0,
            key=f"sim_rent_{epoch}",
        )

        sim_res = simulate_emergency_fund_runway(
            emergency_fund_0=float(settings.get("emergency_target", 6000.0)),
            income_effective=effective_income,
            meb_0=float(settings.get("meb_target", 1900.0)),
            rent=float(sim_rent),
            annual_inf_pct=float(sim_inf),
            horizon_months=int(sim_months),
        )

        m1, m2, m3 = st.columns(3)
        runway_label = (
            f"{sim_res['depletion_exact_month']:.1f} شهر"
            if sim_res["depletion_exact_month"] is not None
            else "لم ينفد خلال المدة"
        )
        m1.metric("المدة المتوقعة لنفاد صندوق الطوارئ", runway_label)
        m2.metric("أقل دخل إضافي لمنع النفاد", f"{sim_res['min_extra_no_depletion']:,.1f} د.ل/شهر")
        m3.metric("القدرة الشرائية بنهاية المدة", f"{sim_res['ppi_end']:.1f}%")

        st.line_chart(sim_res["schedule_df"].set_index("الشهر")["رصيد صندوق الطوارئ (د.ل)"])

    with tab_tx:
        st.subheader("➕ إضافة مصروف أو دخل إضافي")
        with st.form(f"add_tx_form_{epoch}", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            tx_type = c1.selectbox(
                "النوع",
                options=["expense", "income"],
                format_func=lambda x: "مصروف" if x == "expense" else "دخل إضافي",
                key=f"add_tx_type_{epoch}",
            )
            category = c2.selectbox("الفئة", options=CATEGORIES, key=f"add_tx_cat_{epoch}")
            amount = c3.number_input(
                "المبلغ (د.ل)", min_value=1.0, step=10.0, key=f"add_tx_amt_{epoch}"
            )

            c4, c5 = st.columns([2, 1])
            description = c4.text_input("الوصف أو ملاحظة", key=f"add_tx_desc_{epoch}")
            tx_date = c5.date_input("التاريخ", value=date.today(), key=f"add_tx_date_{epoch}")

            if st.form_submit_button("إضافة وحفظ مشفر", use_container_width=True):
                next_id = max([int(t.get("id", 0)) for t in transactions], default=0) + 1
                transactions.insert(
                    0,
                    {
                        "id": next_id,
                        "date": str(tx_date),
                        "type": tx_type,
                        "category": category,
                        "description": description.strip() or category,
                        "amount": float(amount),
                    },
                )
                save_vault_data(budget_data, vault_password, enc_path=ENC_DATA_FILE)
                st.rerun()

        st.subheader("🧾 سجل المعاملات")
        if not df_period.empty:
            st.dataframe(
                df_period,
                use_container_width=True,
                hide_index=True,
                key=f"tx_df_{selected_month}_{epoch}",
            )

            d_col1, d_col2 = st.columns([2, 1])
            del_id = d_col1.number_input(
                "رقم (المعرف) لحذف معاملة",
                min_value=0,
                step=1,
                value=0,
                key=f"delete_tx_id_{selected_month}_{epoch}",
            )
            with d_col2:
                st.write("")
                if st.button(
                    "🗑️ حذف المعاملة",
                    use_container_width=True,
                    key=f"delete_tx_btn_{selected_month}_{epoch}",
                ):
                    updated_txs = [t for t in transactions if int(t.get("id", -1)) != int(del_id)]
                    if len(updated_txs) < len(transactions):
                        budget_data["transactions"] = updated_txs
                        save_vault_data(budget_data, vault_password, enc_path=ENC_DATA_FILE)
                        st.rerun()
                    else:
                        st.warning("لم يتم العثور على معاملة بهذا المعرف.")
        else:
            st.info("لا توجد معاملات لعرضها في هذا الشهر.")