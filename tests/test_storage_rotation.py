import json
from pathlib import Path
import pytest
from core.crypto import decrypt_dict_from_file, encrypt_dict_to_file, reencrypt_vault_file
from core.storage import load_vault_data, normalize_budget_payload, save_vault_data


def test_normalize_budget_payload_fills_missing_defaults():
    partial = {"settings": {"monthly_income": 4200.0}}
    normalized = normalize_budget_payload(partial)

    assert normalized["settings"]["monthly_income"] == 4200.0
    assert normalized["settings"]["meb_target"] == 1900.0
    assert normalized["settings"]["emergency_target"] == 6000.0
    assert isinstance(normalized["transactions"], list)


def test_save_and_load_vault_roundtrip(tmp_path: Path):
    enc_path = tmp_path / "family_budget_data.enc"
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

    save_vault_data(payload, password, enc_path=enc_path)
    assert enc_path.exists()
    # عدم ترك ملف مؤقت (.tmp) بعد الكتابة الذرية الناجحة
    assert not (tmp_path / "family_budget_data.enc.tmp").exists()

    loaded = load_vault_data(password, enc_path=enc_path)
    assert loaded["settings"]["monthly_income"] == 3800.0
    assert len(loaded["transactions"]) == 1
    assert loaded["transactions"][0]["amount"] == 310.0


def test_migrates_legacy_json_to_encrypted_vault(tmp_path: Path):
    enc_path = tmp_path / "family_budget_data.enc"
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
        enc_path=enc_path,
        legacy_json_path=legacy_json,
    )

    assert enc_path.exists()
    assert migrated["settings"]["rent_target"] == 1200.0
    assert len(migrated["transactions"]) == 1


def test_password_rotation_flow_preserves_data_and_blocks_old_key(tmp_path: Path):
    enc_path = tmp_path / "family_budget_data.enc"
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
    save_vault_data(initial, old_pw, enc_path=enc_path)

    rotated = reencrypt_vault_file(enc_path, old_pw, new_pw, min_length=8)
    assert rotated["settings"]["emergency_target"] == 6000.0
    assert len(rotated["transactions"]) == 1
    assert not (tmp_path / "family_budget_data.enc.tmp").exists()

    with pytest.raises(ValueError):
        decrypt_dict_from_file(enc_path, old_pw)

    reloaded = load_vault_data(new_pw, enc_path=enc_path)
    assert reloaded["transactions"][0]["description"] == "دواء"


def test_password_rotation_rejects_same_or_short_password(tmp_path: Path):
    enc_path = tmp_path / "family_budget_data.enc"
    encrypt_dict_to_file({"settings": {}, "transactions": []}, "CurrentPass#1", enc_path)

    with pytest.raises(ValueError, match="تختلف"):
        reencrypt_vault_file(enc_path, "CurrentPass#1", "CurrentPass#1")

    with pytest.raises(ValueError, match="8 أحرف"):
        reencrypt_vault_file(enc_path, "CurrentPass#1", "short7")