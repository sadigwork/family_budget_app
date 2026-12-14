import pytest
from core.analytics import (
    build_category_meb_df,
    build_transactions_df,
    filter_df_by_month,
    get_available_months,
    simulate_emergency_fund_runway,
)


@pytest.fixture
def sample_transactions() -> list[dict]:
    return [
        {
            "id": 1,
            "date": "2026-12-02",
            "type": "expense",
            "category": "السكن والإيجار",
            "description": "إيجار ديسمبر",
            "amount": 1200.0,
        },
        {
            "id": 2,
            "date": "2026-12-05",
            "type": "expense",
            "category": "الغذاء (سلة MEB)",
            "description": "مواد غذائية",
            "amount": 950.0,
        },
        {
            "id": 3,
            "date": "2026-11-10",
            "type": "expense",
            "category": "الصحة والنظافة",
            "description": "أدوية",
            "amount": 250.0,
        },
        {
            "id": 4,
            "date": "2026-12-12",
            "type": "income",
            "category": "دخل إضافي / بدل",
            "description": "مكافأة عمل حر",
            "amount": 400.0,
        },
    ]


def test_month_extraction_and_filtering(sample_transactions):
    df = build_transactions_df(sample_transactions)
    months = get_available_months(df)
    assert "2026-12" in months
    assert "2026-11" in months

    dec_df = filter_df_by_month(df, "2026-12")
    assert len(dec_df) == 3
    assert set(dec_df["التاريخ"].str[:7]) == {"2026-12"}

    all_df = filter_df_by_month(df, "الكل")
    assert len(all_df) == 4


def test_category_meb_summary_percentages(sample_transactions):
    df = build_transactions_df(sample_transactions)
    dec_df = filter_df_by_month(df, "2026-12")
    # مصروفات ديسمبر: 1200 + 950 = 2150 (يُستبعد الدخل الإضافي 400)
    summary = build_category_meb_df(dec_df, meb_target=1900.0)

    total_row = summary[summary["الفئة"] == "الإجمالي الكلي للمصروفات"].iloc[0]
    assert total_row["إجمالي المصروفات (د.ل)"] == pytest.approx(2150.0)
    assert total_row["النسبة من إجمالي المصروفات (%)"] == pytest.approx(100.0)
    assert total_row["النسبة من سلة MEB (%)"] == pytest.approx((2150.0 / 1900.0) * 100.0)

    housing_row = summary[summary["الفئة"] == "السكن والإيجار"].iloc[0]
    assert housing_row["النسبة من إجمالي المصروفات (%)"] == pytest.approx((1200.0 / 2150.0) * 100.0)
    assert housing_row["النسبة من سلة MEB (%)"] == pytest.approx((1200.0 / 1900.0) * 100.0)


def test_emergency_fund_depletion_under_inflation():
    # دخل 3,600 مقابل سلة 1,900 (بتضخم 35%) + إيجار 1,200 => عجز يبدأ مبكراً ويستنزف 6,000 د.ل
    res = simulate_emergency_fund_runway(
        emergency_fund_0=6000.0,
        income_effective=3600.0,
        meb_0=1900.0,
        rent=1200.0,
        annual_inf_pct=35.0,
        horizon_months=24,
    )

    assert res["depletion_exact_month"] is not None
    assert 0.0 < res["depletion_exact_month"] <= 24.0
    assert res["ppi_end"] < 100.0
    assert res["min_extra_no_depletion"] > 0.0
    assert res["extra_zero_withdrawal"] >= res["min_extra_no_depletion"]


def test_emergency_fund_no_depletion_when_income_covers_expenses():
    res = simulate_emergency_fund_runway(
        emergency_fund_0=6000.0,
        income_effective=6000.0,
        meb_0=1900.0,
        rent=1200.0,
        annual_inf_pct=10.0,
        horizon_months=12,
    )

    assert res["depletion_exact_month"] is None
    assert res["min_extra_no_depletion"] == pytest.approx(0.0)
    assert res["extra_zero_withdrawal"] == pytest.approx(0.0)
    assert (res["schedule_df"]["رصيد صندوق الطوارئ (د.ل)"] == 6000.0).all()