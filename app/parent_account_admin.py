"""Locally provision or recover a parent account and create a lab child profile."""

from __future__ import annotations

import getpass
import argparse
from datetime import datetime, timezone

from sqlalchemy import select, update

from app.database_dependencies import _session_factory
from app.models import AuthSession, Child, Parent
from app.security.data_cipher import DataCipher
from app.security.parent_identity import normalize_parent_email, parent_email_lookup_hash
from app.security.passwords import hash_parent_password


def main() -> None:
    parser = argparse.ArgumentParser(description="Tạo hoặc đổi mật khẩu tài khoản phụ huynh lab.")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--reset-password", action="store_true", help="Đổi mật khẩu và thu hồi các phiên đang mở")
    action.add_argument("--create-child", action="store_true", help="Tạo hồ sơ trẻ lab gắn với tài khoản phụ huynh")
    args = parser.parse_args()
    if args.create_child:
        print("Tạo hồ sơ trẻ lab; tên sẽ được mã hóa trong database.")
        email = normalize_parent_email(input("Email tài khoản phụ huynh: "))
        display_name = input("Tên hiển thị cho hồ sơ lab: ").strip()
        if not display_name or len(display_name) > 80:
            raise SystemExit("Tên hiển thị phải có 1–80 ký tự.")
        cipher = DataCipher.from_environment()
        email_hash = parent_email_lookup_hash(cipher, email)
        encrypted_name = cipher.encrypt_text(display_name, purpose="children.display_name")
        factory = _session_factory()
        with factory() as db:
            parent = db.scalar(select(Parent).where(Parent.email_lookup_hash == email_hash))
            if parent is None:
                raise SystemExit("Không tìm thấy tài khoản phụ huynh.")
            child = Child(
                parent_id=parent.id,
                display_name_ciphertext=encrypted_name.ciphertext,
                display_name_nonce=encrypted_name.nonce,
                display_name_key_id=encrypted_name.key_id,
            )
            db.add(child)
            db.commit()
            print(f"Đã tạo hồ sơ lab. Child ID: {child.id}")
        return

    action_label = "Đổi mật khẩu tài khoản phụ huynh" if args.reset_password else "Tạo tài khoản phụ huynh cục bộ"
    print(f"{action_label} (không in mật khẩu ra màn hình).")
    email = normalize_parent_email(input("Email: "))
    password = getpass.getpass("Mật khẩu (tối thiểu 10 ký tự): ")
    confirmation = getpass.getpass("Nhập lại mật khẩu: ")
    if password != confirmation:
        raise SystemExit("Hai mật khẩu không khớp.")

    cipher = DataCipher.from_environment()
    email_hash = parent_email_lookup_hash(cipher, email)
    encrypted_email = cipher.encrypt_text(email, purpose="parents.email")
    factory = _session_factory()
    with factory() as db:
        parent = db.scalar(select(Parent).where(Parent.email_lookup_hash == email_hash))
        if args.reset_password:
            if parent is None:
                raise SystemExit("Không tìm thấy tài khoản; không có thay đổi nào được thực hiện.")
            parent.password_hash = hash_parent_password(password)
            now = datetime.now(timezone.utc)
            revoked = db.execute(
                update(AuthSession)
                .where(AuthSession.parent_id == parent.id, AuthSession.revoked_at.is_(None))
                .values(revoked_at=now)
            )
            db.commit()
            print(f"Đã đổi mật khẩu và thu hồi {revoked.rowcount or 0} phiên. Parent ID: {parent.id}")
            return
        if parent is not None:
            raise SystemExit("Email này đã có tài khoản; lệnh không thay đổi tài khoản cũ.")
        parent = Parent(
            email_lookup_hash=email_hash,
            email_ciphertext=encrypted_email.ciphertext,
            email_nonce=encrypted_email.nonce,
            email_key_id=encrypted_email.key_id,
            password_hash=hash_parent_password(password),
        )
        db.add(parent)
        db.commit()
        print(f"Đã tạo tài khoản phụ huynh. Parent ID: {parent.id}")


if __name__ == "__main__":
    main()
