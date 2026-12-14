from datetime import date
import numpy as np
import pandas as pd


def build_transactions_df(transactions: list[dict]) -> pd.DataFrame:
    cols = ["المعرف", "التاريخ", "النوع", "الفئة", "الوصف", "المبلغ (د.ل)"]
    if not transactions:
        return pd.DataFrame(columns=cols)

    df = pd.DataFrame(transactions).rename(
        columns={
            "id": "المعرف",
            "date": "التاريخ",
            "type": "النوع",
            "category": "الفئة",
            "description": "الوصف",
            "amount": "المبلغ (د.ل)",
        }
    )
    df["النوع"] = df["النوع"].map({"expense": "مصروف", "income": "دخل إضافي"}).fillna(df["النوع"])
    df["المبلغ (د.ل)"] = pd.to_numeric(df["المبلغ (د.ل)"], errors="coerce").fillna(0.0)
    return df[cols]


def get_available_months(df: pd.DataFrame) -> list[str]:
    current_ym = date.today().strftime("%Y-%m")
    if df.empty or "التاريخ" not in df.columns:
        return [current_ym]

    parsed = pd.to_datetime(df["التاريخ"], errors="coerce")
    months = sorted(parsed.dropna().dt.strftime("%Y-%m").unique().tolist(), reverse=True)
    if current_ym not in months:
        months.insert(0, current_ym)
    return months


def filter_df_by_month(df: pd.DataFrame, selected_month: str) -> pd.DataFrame:
    if df.empty or selected_month == "الكل":
        return df.copy()

    parsed = pd.to_datetime(df["التاريخ"], errors="coerce")
    return df.loc[parsed.dt.strftime("%Y-%m") == selected_month].copy()


def build_category_meb_df(df: pd.DataFrame, meb_target: float) -> pd.DataFrame:
    cols = [
        "الفئة",
        "إجمالي المصروفات (د.ل)",
        "النسبة من إجمالي المصروفات (%)",
        "النسبة من سلة MEB (%)",
    ]
    if df.empty:
        return pd.DataFrame(columns=cols)

    exp_df = df[df["النوع"] == "مصروف"].copy()
    if exp_df.empty:
        return pd.DataFrame(columns=cols)

    grouped = (
        exp_df.groupby("الفئة", as_index=False)["المبلغ (د.ل)"]
        .sum()
        .rename(columns={"المبلغ (د.ل)": "إجمالي المصروفات (د.ل)"})
        .sort_values(by="إجمالي المصروفات (د.ل)", ascending=False)
    )

    total_exp = float(grouped["إجمالي المصروفات (د.ل)"].sum())
    meb_val = float(meb_target) if meb_target and meb_target > 0 else 0.0

    grouped["النسبة من إجمالي المصروفات (%)"] = (
        (grouped["إجمالي المصروفات (د.ل)"] / total_exp * 100.0) if total_exp > 0 else 0.0
    )
    grouped["النسبة من سلة MEB (%)"] = (
        (grouped["إجمالي المصروفات (د.ل)"] / meb_val * 100.0) if meb_val > 0 else 0.0
    )

    total_row = pd.DataFrame(
        [
            {
                "الفئة": "الإجمالي الكلي للمصروفات",
                "إجمالي المصروفات (د.ل)": total_exp,
                "النسبة من إجمالي المصروفات (%)": 100.0 if total_exp > 0 else 0.0,
                "النسبة من سلة MEB (%)": (total_exp / meb_val * 100.0) if meb_val > 0 else 0.0,
            }
        ]
    )

    return pd.concat([grouped[cols], total_row[cols]], ignore_index=True)


def simulate_emergency_fund_runway(
    emergency_fund_0: float,
    income_effective: float,
    meb_0: float,
    rent: float,
    annual_inf_pct: float,
    horizon_months: int = 24,
) -> dict:
    """يحسب استنزاف صندوق الطوارئ شهراً بشهر والدخل الإضافي المطلوب لمنع النفاد."""
    r_m = float(annual_inf_pct) / 100.0 / 12.0
    t = np.arange(0, horizon_months + 1)

    meb_t = float(meb_0) * ((1.0 + r_m) ** t)
    expenses_t = meb_t + float(rent)
    monthly_deficit_t = np.maximum(0.0, expenses_t - float(income_effective))

    balance = np.zeros_like(t, dtype=float)
    balance[0] = float(emergency_fund_0)

    depletion_exact_month = None
    for i in range(1, len(t)):
        balance[i] = max(0.0, balance[i - 1] - monthly_deficit_t[i])
        if depletion_exact_month is None and balance[i] == 0.0 and balance[i - 1] > 0.0 and monthly_deficit_t[i] > 0.0:
            frac = balance[i - 1] / monthly_deficit_t[i]
            depletion_exact_month = (i - 1) + frac

    # حساب أقل دخل إضافي شهري ثابت لمنع نفاد الصندوق خلال horizon_months
    t_fut = np.arange(1, horizon_months + 1)
    exp_fut = float(meb_0) * ((1.0 + r_m) ** t_fut) + float(rent)

    def _end_bal(extra_inc: float) -> float:
        b = float(emergency_fund_0)
        for flow in (float(income_effective) + extra_inc) - exp_fut:
            b = max(0.0, b + flow)
        return b

    low, high = 0.0, max(0.0, float(np.max(exp_fut - float(income_effective))))
    for _ in range(80):
        mid = (low + high) / 2.0
        if _end_bal(mid) > 0.0:
            high = mid
        else:
            low = mid

    min_extra_no_depletion = high
    extra_zero_withdrawal = max(0.0, float(np.max(exp_fut - float(income_effective))))
    ppi_end = 100.0 / ((1.0 + r_m) ** horizon_months)

    schedule_df = pd.DataFrame(
        {
            "الشهر": t,
            "السلة MEB المتوقعة (د.ل)": np.round(meb_t, 1),
            "إجمالي الالتزامات (د.ل)": np.round(expenses_t, 1),
            "العجز الشهري (د.ل)": np.round(monthly_deficit_t, 1),
            "رصيد صندوق الطوارئ (د.ل)": np.round(balance, 1),
        }
    )

    return {
        "depletion_exact_month": depletion_exact_month,
        "min_extra_no_depletion": min_extra_no_depletion,
        "extra_zero_withdrawal": extra_zero_withdrawal,
        "ppi_end": ppi_end,
        "schedule_df": schedule_df,
    }