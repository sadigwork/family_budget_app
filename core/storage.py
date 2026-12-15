import copy
import json
from pathlib import Path
from config import (
    DB_FILE,
    DEFAULT_BUDGET_DATA,
    LEGACY_ENC_FILE,
    LEGACY_JSON_FILE,
)
from core.crypto import (
    decrypt_dict_from_bytes,
    decrypt_dict_from_file,
    encrypt_dict_to_bytes,
    validate_new_password,
)
from core.db import read_vault_payload, write_vault_payload


def normalize_budget_payload(payload: dict | None) -> dict:
    """يضمن وجود المفاتيح الأساسية (settings و transactions) بقيم افتراضية سليمة."""
    base = copy.deepcopy(DEFAULT_BUDGET_DATA)
    if not isinstance(payload, dict):
        return base

    loaded_settings = payload.get("settings")
    if isinstance(loaded_settings, dict):
        base["settings"].update(loaded_settings)

    loaded_txs = payload.get("transactions")
    if isinstance(loaded_txs, list):
        base["transactions"] = loaded_txs

    return base


def load_vault_data(
    vault_password: str,
    db_path: Path = DB_FILE,
    legacy_enc_path: Path = LEGACY_ENC_FILE,
    legacy_json_path: Path = LEGACY_JSON_FILE,
) -> dict:
    """
    يحمّل البيانات من قاعدة SQLite، أو يرحّل تلقائياً الخزنة القديمة (.enc)
    أو ملف JSON القديم إلى SQLite، أو ينشئ خزنة جديدة.
    """
    blob = read_vault_payload(db_path)
    if blob is not None:
        return normalize_budget_payload(decrypt_dict_from_bytes(blob, vault_password))

    if legacy_enc_path.exists():
        raw_data = decrypt_dict_from_file(legacy_enc_path, vault_password)
        normalized = normalize_budget_payload(raw_data)
        save_vault_data(normalized, vault_password, db_path=db_path)
        return normalized

    if legacy_json_path.exists():
        legacy_raw = json.loads(legacy_json_path.read_text(encoding="utf-8"))
        normalized = normalize_budget_payload(legacy_raw)
        save_vault_data(normalized, vault_password, db_path=db_path)
        return normalized

    initial = copy.deepcopy(DEFAULT_BUDGET_DATA)
    save_vault_data(initial, vault_password, db_path=db_path)
    return initial


def save_vault_data(
    data: dict,
    vault_password: str,
    db_path: Path = DB_FILE,
) -> None:
    """يشفّر البيانات ويكتبها في SQLite ضمن معاملة ذرية."""
    normalized = normalize_budget_payload(data)
    encrypted = encrypt_dict_to_bytes(normalized, vault_password)
    write_vault_payload(encrypted, db_path=db_path)


def rotate_vault_password(
    db_path: Path,
    old_password: str,
    new_password: str,
    min_length: int = 8,
) -> dict:
    """
    يفك تشفير الخزنة المخزنة في SQLite بكلمة المرور القديمة، يتحقق من الجديدة،
    ثم يعيد تشفيرها بملح جديد ويكتبها ذرياً في نفس الصف.
    """
    blob = read_vault_payload(db_path)
    if blob is None:
        raise FileNotFoundError("خزنة البيانات غير موجودة في قاعدة البيانات.")

    # 1. فك التشفير والتحقق من كلمة المرور الحالية أولاً
    data = decrypt_dict_from_bytes(blob, old_password)

    # 2. التحقق من كلمة المرور الجديدة
    validate_new_password(old_password, new_password, min_length=min_length)

    # 3. إعادة التشفير بمفتاح وملح جديدين وكتابة ذرية
    encrypted = encrypt_dict_to_bytes(data, new_password)
    write_vault_payload(encrypted, db_path=db_path)

    return data
