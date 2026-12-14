from pathlib import Path
import pytest
from core.crypto import (
    decrypt_dict_from_file,
    derive_fernet_key,
    encrypt_dict_to_file,
    reencrypt_vault_file,
)



def test_encrypt_and_decrypt_roundtrip(tmp_path: Path):
    sample_data = {
        "settings": {"monthly_income": 3600.0, "meb_target": 1900.0},
        "transactions": [
            {
                "id": 1,
                "date": "2026-12-13",
                "type": "expense",
                "category": "الغذاء (سلة MEB)",
                "description": "مشتريات أساسية — د.ل",
                "amount": 450.5,
            }
        ],
    }
    enc_file = tmp_path / "vault.enc"
    password = "StrongVaultPassword#2026"

    encrypt_dict_to_file(sample_data, password, enc_file)

    assert enc_file.exists()
    raw_bytes = enc_file.read_bytes()
    # يجب أن يحتوي الملف على 16 بايت ملح + نص مشفر أطول من النص الأصلي
    assert len(raw_bytes) > 16
    assert "مشتريات أساسية".encode("utf-8") not in raw_bytes

    restored = decrypt_dict_from_file(enc_file, password)
    assert restored == sample_data


def test_random_salt_produces_distinct_ciphertexts(tmp_path: Path):
    payload = {"value": 6000}
    file_a = tmp_path / "a.enc"
    file_b = tmp_path / "b.enc"
    pw = "same-password"

    encrypt_dict_to_file(payload, pw, file_a)
    encrypt_dict_to_file(payload, pw, file_b)

    assert file_a.read_bytes() != file_b.read_bytes()
    assert decrypt_dict_from_file(file_a, pw) == payload
    assert decrypt_dict_from_file(file_b, pw) == payload


def test_wrong_password_raises_value_error(tmp_path: Path):
    enc_file = tmp_path / "vault.enc"
    encrypt_dict_to_file({"secret": "data"}, "correct-pass", enc_file)

    with pytest.raises(ValueError, match="كلمة المرور غير صحيحة"):
        decrypt_dict_from_file(enc_file, "wrong-pass")


def test_corrupted_or_short_file_raises_value_error(tmp_path: Path):
    short_file = tmp_path / "short.enc"
    short_file.write_bytes(b"too_short")

    with pytest.raises(ValueError, match="تالف"):
        decrypt_dict_from_file(short_file, "any-pass")

    tampered_file = tmp_path / "tampered.enc"
    encrypt_dict_to_file({"a": 1}, "pass123", tampered_file)
    data = bytearray(tampered_file.read_bytes())
    data[-1] ^= 0xFF
    tampered_file.write_bytes(bytes(data))

    with pytest.raises(ValueError):
        decrypt_dict_from_file(tampered_file, "pass123")


def test_empty_password_raises_value_error():
    with pytest.raises(ValueError, match="فارغة"):
        derive_fernet_key("", b"1234567890123456")

def test_reencrypt_vault_rotates_password_safely(tmp_path):
    vault_file = tmp_path / "family_budget_data.enc"
    original_data = {"settings": {"emergency_target": 6000.0}, "transactions": []}
    encrypt_dict_to_file(original_data, "OldVaultPass#1", vault_file)
    before_bytes = vault_file.read_bytes()

    restored = reencrypt_vault_file(vault_file, "OldVaultPass#1", "NewVaultPass#2")
    assert restored == original_data
    assert vault_file.read_bytes() != before_bytes

    # كلمة المرور القديمة يجب أن تفشل بعد إعادة التشفير
    with pytest.raises(ValueError):
        decrypt_dict_from_file(vault_file, "OldVaultPass#1")

    # كلمة المرور الجديدة يجب أن تفك التشفير بنجاح
    assert decrypt_dict_from_file(vault_file, "NewVaultPass#2") == original_data