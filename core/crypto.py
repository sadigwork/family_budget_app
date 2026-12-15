import base64
import json
import os
from pathlib import Path
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

SALT_SIZE = 16
PBKDF2_ITERATIONS = 480_000


def derive_fernet_key(password: str, salt: bytes) -> bytes:
    """يشتق مفتاح Fernet بصيغة URL-safe base64 من كلمة المرور وملح عشوائي."""
    if not password:
        raise ValueError("كلمة المرور لا يمكن أن تكون فارغة.")
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=PBKDF2_ITERATIONS,
    )
    return base64.urlsafe_b64encode(kdf.derive(password.encode("utf-8")))


def encrypt_dict_to_bytes(data: dict, password: str) -> bytes:
    """يشفّر قاموس بيانات JSON ويعيد ملح عشوائي + نصاً مشفراً كبايتات."""
    salt = os.urandom(SALT_SIZE)
    key = derive_fernet_key(password, salt)
    fernet = Fernet(key)

    plain_bytes = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    token = fernet.encrypt(plain_bytes)
    return salt + token


def decrypt_dict_from_bytes(raw: bytes, password: str) -> dict:
    """يفك تشفير حمولة مشفرة (ملح + رمز Fernet) ويعيد قاموس JSON."""
    if len(raw) <= SALT_SIZE:
        raise ValueError("البيانات المشفرة تالفة أو غير مكتملة.")

    salt = raw[:SALT_SIZE]
    token = raw[SALT_SIZE:]
    key = derive_fernet_key(password, salt)
    fernet = Fernet(key)

    try:
        plain_bytes = fernet.decrypt(token)
    except InvalidToken as exc:
        raise ValueError("كلمة المرور غير صحيحة أو تم تعديل البيانات.") from exc

    return json.loads(plain_bytes.decode("utf-8"))


def encrypt_dict_to_file(data: dict, password: str, output_path: Path) -> None:
    """يشفّر قاموس بيانات JSON ويكتبه كملف مشفر على القرص."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(encrypt_dict_to_bytes(data, password))


def decrypt_dict_from_file(encrypted_path: Path, password: str) -> dict:
    """يفك تشفير ملف البيانات المشفر ويعيد قاموس JSON."""
    return decrypt_dict_from_bytes(encrypted_path.read_bytes(), password)

def validate_new_password(old_password: str, new_password: str, min_length: int = 8) -> None:
    """يتحقق من صلاحية كلمة المرور الجديدة قبل إعادة التشفير."""
    if not new_password or len(new_password) < min_length:
        raise ValueError(f"كلمة المرور الجديدة يجب أن تكون {min_length} أحرف أو أكثر.")
    if new_password == old_password:
        raise ValueError("كلمة المرور الجديدة يجب أن تختلف عن كلمة المرور الحالية.")


def reencrypt_vault_file(
    vault_path: Path,
    old_password: str,
    new_password: str,
    min_length: int = 8,
) -> dict:
    """
    يفك تشفير ملف الخزنة بكلمة المرور القديمة ثم يعيد تشفيره بمفتاح جديد وملح عشوائي جديد
    عبر كتابة ذرية آمنة (Atomic Replace).
    """
    if not vault_path.exists():
        raise FileNotFoundError("ملف البيانات المشفر غير موجود.")

    # 1. فك التشفير والتحقق من كلمة المرور الحالية أولاً
    data = decrypt_dict_from_file(vault_path, old_password)

    # 2. التحقق من كلمة المرور الجديدة
    validate_new_password(old_password, new_password, min_length=min_length)

    # 3. تشفير البيانات بالمفتاح الجديد وملح عشوائي جديد في ملف مؤقت ثم الاستبدال الذري
    temp_path = vault_path.with_suffix(f"{vault_path.suffix}.tmp")
    try:
        encrypt_dict_to_file(data, new_password, temp_path)
        os.replace(temp_path, vault_path)
    except Exception:
        if temp_path.exists():
            temp_path.unlink(missing_ok=True)
        raise

    return data