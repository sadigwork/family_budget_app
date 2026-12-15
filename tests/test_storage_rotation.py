import json
import sqlite3
from pathlib import Path
import pytest
from core.crypto import decrypt_dict_from_file, encrypt_dict_to_file
from core.storage import (
    load_vault_data,
    normalize_budget_payload,
    rotate_vault_password,
    save_vault_data,
)


def test_normalize_budget_payload_fills_missing_defaults():
    partial = {"settings": {"monthly_income": 4200.0}}
    normalized = normalize_budget_payload(partial)

    assert normalized["settings"]["monthly_income"] == 4200.0
    assert normalized["settings"]["meb_target"] == 1900.0
    assert normalized["settings"]["emergency_target"] == 6000.0
    assert isinstance(normalized["transactions"], list)


def test_save_and_load_vault_roundtrip(tmp_path: Path):
    db_path = tmp_path / "family_budget.db"
    password = "VaultSecretPassword#1"
    payload = {
        "settings": {"monthly_income": 3800.0, "meb_target": 1900.0},
        "transactions": [
            {
                "id": 10,
                "date": "2026-12-14",
                "type": "expense",
                "category": "الغذاء (سلة MEB)",
                "description": "مشتريات أسبوعية",
                "amount": 310.0,
            }
        ],
    }

    save_vault_data(payload, password, db_path=db_path)
    assert db_path.exists()

    with sqlite3.connect(db_path) as conn:
        rows = conn.execute("SELECT payload FROM vault").fetchall()
    assert len(rows) == 1
    # البيانات مشفرة في القاعدة ولا يمكن قراءتها كنص صريح
    assert "مشتريات أسبوعية".encode("utf-8") not in bytes(rows[0][0])

    loaded = load_vault_data(password, db_path=db_path)
    assert loaded["settings"]["monthly_income"] == 3800.0
    assert len(loaded["transactions"]) == 1
    assert loaded["transactions"][0]["amount"] == 310.0


def test_migrates_legacy_json_to_sqlite(tmp_path: Path):
    db_path = tmp_path / "family_budget.db"
    legacy_enc = tmp_path / "family_budget_data.enc"
    legacy_json = tmp_path / "family_budget_data.json"
    legacy_payload = {
        "settings": {"monthly_income": 3600.0, "rent_target": 1200.0},
        "transactions": [
            {
                "id": 1,
                "date": "2026-12-01",
                "type": "expense",
                "category": "السكن والإيجار",
                "description": "إيجار",
                "amount": 1200.0,
            }
        ],
    }
    legacy_json.write_text(json.dumps(legacy_payload, ensure_ascii=False), encoding="utf-8")

    migrated = load_vault_data(
        "MigrationPass#2026",
        db_path=db_path,
        legacy_enc_path=legacy_enc,
        legacy_json_path=legacy_json,
    )

    assert db_path.exists()
    assert migrated["settings"]["rent_target"] == 1200.0
    assert len(migrated["transactions"]) == 1

    reloaded = load_vault_data(
        "MigrationPass#2026",
        db_path=db_path,
        legacy_enc_path=legacy_enc,
        legacy_json_path=legacy_json,
    )
    assert reloaded["transactions"][0]["description"] == "إيجار"


def test_migrates_legacy_encrypted_file_to_sqlite(tmp_path: Path):
    db_path = tmp_path / "family_budget.db"
    legacy_enc = tmp_path / "family_budget_data.enc"
    password = "LegacyVaultPass#1"
    legacy_payload = {
        "settings": {"monthly_income": 4100.0},
        "transactions": [],
    }
    encrypt_dict_to_file(legacy_payload, password, legacy_enc)

    migrated = load_vault_data(
        password,
        db_path=db_path,
        legacy_enc_path=legacy_enc,
        legacy_json_path=tmp_path / "missing.json",
    )

    assert migrated["settings"]["monthly_income"] == 4100.0
    # الملف القديم يبقى كنسخة احتياطية دون تعديل
    assert decrypt_dict_from_file(legacy_enc, password)["settings"]["monthly_income"] == 4100.0


def test_password_rotation_flow_preserves_data_and_blocks_old_key(tmp_path: Path):
    db_path = tmp_path / "family_budget.db"
    old_pw = "OldVaultPassword#1"
    new_pw = "NewVaultPassword#2"

    initial = {
        "settings": {"monthly_income": 3600.0, "emergency_target": 6000.0},
        "transactions": [
            {
                "id": 1,
                "date": "2026-12-10",
                "type": "expense",
                "category": "الصحة والنظافة",
                "description": "دواء",
                "amount": 180.0,
            }
        ],
    }
    save_vault_data(initial, old_pw, db_path=db_path)

    rotated = rotate_vault_password(db_path, old_pw, new_pw, min_length=8)
    assert rotated["settings"]["emergency_target"] == 6000.0
    assert len(rotated["transactions"]) == 1

    with pytest.raises(ValueError):
        load_vault_data(old_pw, db_path=db_path)

    reloaded = load_vault_data(new_pw, db_path=db_path)
    assert reloaded["transactions"][0]["description"] == "دواء"


def test_password_rotation_rejects_same_or_short_password(tmp_path: Path):
    db_path = tmp_path / "family_budget.db"
    save_vault_data({"settings": {}, "transactions": []}, "CurrentPass#1", db_path=db_path)

    with pytest.raises(ValueError, match="تختلف"):
        rotate_vault_password(db_path, "CurrentPass#1", "CurrentPass#1")

    with pytest.raises(ValueError, match="8 أحرف"):
        rotate_vault_password(db_path, "CurrentPass#1", "short7")
