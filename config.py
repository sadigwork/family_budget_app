import hashlib
import os
from datetime import date
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_FILE = DATA_DIR / "family_budget.db"

# مسارات قديمة تُستخدم للترحيل التلقائي إلى SQLite فقط
LEGACY_ENC_FILE = DATA_DIR / "family_budget_data.enc"
LEGACY_JSON_FILE = DATA_DIR / "family_budget_data.json"

# كلمة المرور الافتراضية المبدئية للتجربة المحلية: "family123"
# يُنصح بضبط BUDGET_APP_PASSWORD_HASH في متغيرات البيئة أو .streamlit/secrets.toml
DEFAULT_PASSWORD_PLAIN = "family123"
DEFAULT_PASSWORD_HASH = hashlib.sha256(DEFAULT_PASSWORD_PLAIN.encode("utf-8")).hexdigest()
EXPECTED_PASSWORD_HASH = os.getenv("BUDGET_APP_PASSWORD_HASH", DEFAULT_PASSWORD_HASH)

DEFAULT_IDLE_TIMEOUT_MINUTES = 10

CATEGORIES = [
    "السكن والإيجار",
    "الغذاء (سلة MEB)",
    "الصحة والنظافة",
    "الطاقة والاتصالات والنقل",
    "التعليم والملابس",
    "دخل إضافي / بدل",
    "أخرى",
]

DEFAULT_BUDGET_DATA = {
    "settings": {
        "monthly_income": 3600.0,
        "meb_target": 1900.0,
        "rent_target": 1200.0,
        "emergency_target": 6000.0,
        "idle_timeout_minutes": DEFAULT_IDLE_TIMEOUT_MINUTES,
    },
    "transactions": [
        {
            "id": 1,
            "date": str(date.today()),
            "type": "expense",
            "category": "السكن والإيجار",
            "description": "إيجار السكن الشهري",
            "amount": 1200.0,
        },
        {
            "id": 2,
            "date": str(date.today()),
            "type": "expense",
            "category": "الغذاء (سلة MEB)",
            "description": "مشتريات غذائية أساسية",
            "amount": 1150.0,
        },
        {
            "id": 3,
            "date": str(date.today()),
            "type": "expense",
            "category": "الصحة والنظافة",
            "description": "أدوية ومستلزمات نظافة",
            "amount": 320.0,
        },
    ],
}