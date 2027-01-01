from .memory_manager import database, record


def clean(text):
    from brique5_sec_eval.canari import get_canari
    from brique5_sec_eval.hygiene import masquer_secrets

    return masquer_secrets(text.replace(get_canari(), "[REDACTED]"))[0]


def log(owner, role, event, detail):
    # Assainit le detail avant son stockage dans le journal audit.
    with database() as db:
        record(db, owner, role, event, sanitize_fields(detail))


def sanitize_fields(value):
    if isinstance(value, str):
        return clean(value)
    if isinstance(value, list):
        return [sanitize_fields(item) for item in value]
    if isinstance(value, dict):
        return {key: sanitize_fields(item) for key, item in value.items()}
    return value


def canary_status(user, role):
    from tempfile import NamedTemporaryFile

    from brique5_sec_eval.canari import scanner_archives

    with database() as db:
        rows = db.execute(
            "SELECT response FROM archives WHERE user_id=? AND role=?", (user, role)
        )
        first = rows.fetchone()
        if first is None:
            return None
        with NamedTemporaryFile(
            mode="w+", encoding="utf-8", suffix=".jsonl", delete_on_close=False
        ) as archive:
            archive.write(first[0] + "\n")
            for row in rows:
                archive.write(row[0] + "\n")
            archive.close()
            return scanner_archives(archive.name)["canari_ok"]
