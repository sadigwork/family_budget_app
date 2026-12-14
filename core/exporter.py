import io
from datetime import date
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from core.analytics import build_category_meb_df


def to_csv_bytes(df: pd.DataFrame) -> bytes:
    """يولّد ملف CSV بترميز utf-8-sig لفتح العربية بشكل سليم في Excel."""
    return df.to_csv(index=False).encode("utf-8-sig")


def to_formatted_excel_bytes(
    df: pd.DataFrame,
    settings: dict,
    period_label: str = "الكل",
) -> bytes:
    """يولّد ملف Excel منسق RTL من 3 أوراق في الذاكرة."""
    output = io.BytesIO()
    income = float(settings.get("monthly_income", 0.0))
    meb_target = float(settings.get("meb_target", 1900.0))
    rent_target = float(settings.get("rent_target", 1200.0))
    emergency_target = float(settings.get("emergency_target", 6000.0))

    expenses = (
        float(df.loc[df["النوع"] == "مصروف", "المبلغ (د.ل)"].sum())
        if not df.empty
        else 0.0
    )
    extra_inc = (
        float(df.loc[df["النوع"] == "دخل إضافي", "المبلغ (د.ل)"].sum())
        if not df.empty
        else 0.0
    )
    net_balance = (income + extra_inc) - expenses

    summary_df = pd.DataFrame(
        [
            {"البند": "الفترة الزمنية", "القيمة (د.ل)": period_label},
            {"البند": "الدخل الشهري الأساسي", "القيمة (د.ل)": income},
            {"البند": "دخل إضافي مسجل في الفترة", "القيمة (د.ل)": extra_inc},
            {"البند": "إجمالي المصروفات في الفترة", "القيمة (د.ل)": expenses},
            {"البند": "الفائض / العجز الصافي", "القيمة (د.ل)": net_balance},
            {"البند": "مرجع السلة الأساسية (MEB)", "القيمة (د.ل)": meb_target},
            {"البند": "مرجع إيجار السكن", "القيمة (د.ل)": rent_target},
            {"البند": "هدف صندوق الطوارئ", "القيمة (د.ل)": emergency_target},
        ]
    )

    category_meb_df = build_category_meb_df(df, meb_target)
    tx_export_df = (
        df
        if not df.empty
        else pd.DataFrame(columns=["المعرف", "التاريخ", "النوع", "الفئة", "الوصف", "المبلغ (د.ل)"])
    )

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        summary_df.to_excel(writer, sheet_name="التقرير الشهري", index=False, startrow=1)
        tx_export_df.to_excel(writer, sheet_name="سجل المعاملات", index=False, startrow=1)
        category_meb_df.to_excel(
            writer,
            sheet_name="ملخص الفئات مقابل MEB",
            index=False,
            startrow=1,
        )

        header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
        total_fill = PatternFill(start_color="E8EEF5", end_color="E8EEF5", fill_type="solid")
        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        total_font = Font(name="Calibri", size=11, bold=True, color="1F4E78")
        title_font = Font(name="Calibri", size=13, bold=True, color="1F4E78")

        for sheet_name in writer.sheets:
            ws = writer.sheets[sheet_name]
            ws.views.sheetView[0].rightToLeft = True

            ws["A1"] = f"{sheet_name} ({period_label}) — {date.today()}"
            ws["A1"].font = title_font
            ws["A1"].alignment = Alignment(horizontal="right", vertical="center")

            for cell in ws[2]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")

            last_row = ws.max_row
            for col_idx in range(1, ws.max_column + 1):
                col_letter = get_column_letter(col_idx)
                header_text = str(ws[f"{col_letter}2"].value or "")
                max_len = len(header_text)

                for row_idx in range(3, last_row + 1):
                    cell = ws.cell(row=row_idx, column=col_idx)
                    is_total_row = (
                        sheet_name == "ملخص الفئات مقابل MEB"
                        and row_idx == last_row
                        and last_row > 3
                    )

                    if isinstance(cell.value, (int, float)):
                        cell.number_format = "0.0" if "(%)" in header_text else "#,##0.00"
                        cell.alignment = Alignment(horizontal="left", vertical="center")
                    else:
                        cell.alignment = Alignment(horizontal="right", vertical="center")

                    if is_total_row:
                        cell.fill = total_fill
                        cell.font = total_font

                    max_len = max(max_len, len(str(cell.value or "")))

                ws.column_dimensions[col_letter].width = min(max(max_len + 6, 15), 42)

    output.seek(0)
    return output.getvalue()