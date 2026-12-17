from pwdlib import PasswordHash

# 비밀번호 해시 도구. 권장 설정(Argon2)을 쓴다 (FastAPI 공식 튜토리얼과 같음)
password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """비밀번호 원문을 되돌릴 수 없는 해시로 바꾼다. DB에는 이 값만 저장한다."""
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    """입력한 비밀번호가 저장된 해시와 맞는지 확인한다."""
    return password_hash.verify(password, hashed)