import copy
import json
import os
from pathlib import Path
from config import DEFAULT_BUDGET_DATA, ENC_DATA_FILE, LEGACY_JSON_FILE
from core.crypto import decrypt_dict_from_file, encrypt_dict_to_file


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
    enc_path: Path = ENC_DATA_FILE,
    legacy_json_path: Path = LEGACY_JSON_FILE,
) -> dict:
    """يحمّل البيانات من الملف المشفر .enc أو يرحّل ملف JSON القديم أو ينشئ خزنة جديدة."""
    if enc_path.exists():
        raw_data = decrypt_dict_from_file(enc_path, vault_password)
        return normalize_budget_payload(raw_data)

    if legacy_json_path.exists():
        legacy_raw = json.loads(legacy_json_path.read_text(encoding="utf-8"))
        normalized = normalize_budget_payload(legacy_raw)
        save_vault_data(normalized, vault_password, enc_path=enc_path)
        return normalized

    initial = copy.deepcopy(DEFAULT_BUDGET_DATA)
    save_vault_data(initial, vault_password, enc_path=enc_path)
    return initial


def save_vault_data(
    data: dict,
    vault_password: str,
    enc_path: Path = ENC_DATA_FILE,
) -> None:
    """يشفّر البيانات ويكتبها ذرياً عبر ملف مؤقت لتفادي التلف أثناء الكتابة."""
    enc_path.parent.mkdir(parents=True, exist_ok=True)
    normalized = normalize_budget_payload(data)
    temp_path = enc_path.with_suffix(f"{enc_path.suffix}.tmp")
    try:
        encrypt_dict_to_file(normalized, vault_password, temp_path)
        os.replace(temp_path, enc_path)
    except Exception:
        if temp_path.exists():
            temp_path.unlink(missing_ok=True)
        raise