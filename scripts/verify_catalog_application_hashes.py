"""Synthetic catalogue bindings, precedence, renamed execution and group accounting."""

from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.application_identity import identify_executable, sha256_file
from app.category_filter import CATALOG_HASHES, catalog_applications, category_application_rules
from app.database import create_store
from app.models import Child, Parent
from app.schemas.applications import ApplicationPolicy, ApplicationRule, CatalogApplicationHash
from app.security.data_cipher import DataCipher
from app.services.policies import decode_policy_payload, save_application_policy_version, save_policy_version
from app.windows_app_controller import HASHES
from scripts.verify_task077_managed import open_runtime


def main():
    app = next(name for name, category in catalog_applications().items() if category == "GAMES")
    with TemporaryDirectory() as folder:
        root = Path(folder)
        original = root / app
        original.write_bytes(b"Synthetic application version for catalogue test")
        digest = sha256_file(original)
        renamed = original.rename(root / "different-name.exe")
        asset = CatalogApplicationHash(process_name=app, sha256=digest.upper())
        now = datetime.now(timezone.utc)
        signer = Ed25519PrivateKey.generate()
        cipher = DataCipher(b"c" * 32, "catalog-test")
        engine, sessions = create_store(root / "server.sqlite3")
        try:
            with sessions() as db:
                parent = Parent(email_lookup_hash=b"x" * 32, email_ciphertext=b"test", email_nonce=b"x" * 12,
                                email_key_id=cipher.key_id, password_hash="test")
                db.add(parent)
                db.flush()
                child = Child(parent_id=parent.id, display_name_ciphertext=b"test",
                              display_name_nonce=b"x" * 12, display_name_key_id=cipher.key_id)
                db.add(child)
                db.flush()
                options = dict(parent_id=parent.id, child_id=child.id, data_cipher=cipher,
                               signing_key=signer, signing_key_id="catalog-test")
                save_policy_version(db, payload={"category_filter": {}, "daily_quota": {
                    "weekday_minutes": 30, "weekend_minutes": 30,
                }}, **options)
                save_application_policy_version(db, application_policy=ApplicationPolicy(),
                                                catalog_hashes=[asset], **options)
                version = save_application_policy_version(db, application_policy=ApplicationPolicy(), **options)
                payload = decode_policy_payload(version, data_cipher=cipher)
                assert payload[CATALOG_HASHES] == [{"process_name": app, "sha256": digest}]
        finally:
            engine.dispose()

        generated, categories = category_application_rules(payload, [])
        assert identify_executable(renamed, ApplicationPolicy(rules=generated))["reason"] == "sha256_match"
        assert identify_executable(renamed, ApplicationPolicy(rules=category_application_rules(
            {key: value for key, value in payload.items() if key != CATALOG_HASHES}, [],
        )[0]))["action"] == "unknown"
        identity = identify_executable(renamed, ApplicationPolicy(rules=generated))
        assert identity["renamed"] and categories[identity["app_id"]] == "GAMES"
        unrelated = root / "unrelated.exe"
        unrelated.write_bytes(b"A different synthetic file")
        assert not identify_executable(unrelated, ApplicationPolicy(rules=generated))["recognized"]

        override = ApplicationRule(app_id="parent-choice", process_name=app, sha256=digest, action="allow")
        extras, _ = category_application_rules(payload, [override])
        assert all(rule.sha256 != digest for rule in extras)
        assert identify_executable(renamed, ApplicationPolicy(rules=[override, *extras]))["app_id"] == override.app_id

        runtime = open_runtime(root / "agent", payload, now)
        rules, groups = runtime._application_rules("catalog-test", payload)
        matched = next(rule for rule in rules.rules if rule.app_id == identity["app_id"])
        assert runtime._application_block(matched, rules, groups, payload, now, None) is None
        assert runtime._application_block(matched, rules, groups, payload, now, "outside schedule")
        HASHES.sha256(renamed)
        day = now.astimezone().date()
        runtime._count_group(renamed, "catalog-test", payload, 3, day)
        assert runtime.store.application_group_usage(day.isoformat(), "games")["used_seconds"] == 3
        assert category_application_rules({}, []) == ([], {})
    print("PASS: signed catalogue binding, rename, explicit override, time policy and group accounting.")


if __name__ == "__main__":
    main()
