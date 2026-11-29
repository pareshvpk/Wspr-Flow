"""Local database operator workflow for qualified safety reviewers."""
import argparse
import json
import os
import getpass
import hashlib
import hmac
import re
import secrets
import sqlite3

from backend import main


def create_reviewer(username, secret):
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", username) or not 32 <= len(secret) <= 1024:
        raise ValueError("Use a 1-100 character username and a 32-1024 character secret")
    salt = secrets.token_bytes(16)
    secret_hash = hashlib.scrypt(secret.encode(), salt=salt, n=16384, r=8, p=1)
    try:
        with main.db() as connection:
            connection.execute("INSERT INTO reviewers(username,salt,secret_hash) VALUES (?,?,?)", (username, salt, secret_hash))
    except sqlite3.IntegrityError as exc:
        raise ValueError("Reviewer already exists") from exc


def authenticate(username, secret):
    if len(username) > 100 or not 32 <= len(secret) <= 1024:
        return False
    with main.db() as connection:
        row = connection.execute("SELECT salt, secret_hash FROM reviewers WHERE username=? AND active=1", (username,)).fetchone()
    if row is None:
        return False
    candidate = hashlib.scrypt(secret.encode(), salt=row["salt"], n=16384, r=8, p=1)
    return hmac.compare_digest(candidate, row["secret_hash"])


def show(knowledge_id):
    with main.db() as connection:
        row = connection.execute(
            "SELECT k.*, c.name AS contributor_name, m.* FROM knowledge k "
            "JOIN sessions s ON s.id=k.session_id JOIN contributors c ON c.id=s.contributor_id "
            "LEFT JOIN knowledge_metadata m ON m.knowledge_id=k.id WHERE k.id=? AND k.status='approved'",
            (knowledge_id,),
        ).fetchone()
        if row is None:
            raise ValueError("Contributor-approved record not found")
        return dict(row)


def decide(knowledge_id, decision, reviewer, rationale):
    if decision not in ("approve", "restrict") or not reviewer.strip() or not rationale.strip():
        raise ValueError("A decision, reviewer and rationale are required")
    with main.db() as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute("SELECT status FROM knowledge WHERE id=?", (knowledge_id,)).fetchone()
        if row is None or row["status"] != "approved":
            raise ValueError("Contributor-approved record not found")
        if decision == "restrict":
            from backend.translation import invalidate_source
            invalidate_source(connection, knowledge_id)
        connection.execute("UPDATE knowledge SET safety_restricted=? WHERE id=?", (decision == "restrict", knowledge_id))
        connection.execute(
            "INSERT INTO safety_reviews(knowledge_id,decision,reviewer,rationale) VALUES (?,?,?,?)",
            (knowledge_id, decision, reviewer.strip(), rationale.strip()),
        )


def cli():
    parser = argparse.ArgumentParser(description="Manage reviewer accounts and review contributor-approved records locally.")
    parser.add_argument("action", choices=("create-reviewer", "disable-reviewer", "show", "approve", "restrict", "translation-show", "translation-approve"))
    parser.add_argument("target", help="Reviewer username for account management; otherwise knowledge ID")
    parser.add_argument("--reviewer")
    parser.add_argument("--rationale")
    args = parser.parse_args()
    if not os.path.isfile(main.DB_PATH):
        parser.error("Database does not exist; start the application first")
    try:
        if args.action == "disable-reviewer":
            with main.db() as connection:
                if not connection.execute("UPDATE reviewers SET active=0 WHERE username=? AND active=1", (args.target,)).rowcount:
                    raise ValueError("Active reviewer not found")
            print("Reviewer disabled.")
            return
        if args.action == "create-reviewer":
            secret = getpass.getpass("Reviewer secret: ")
            if secret != getpass.getpass("Confirm reviewer secret: "):
                raise ValueError("Secrets do not match")
            create_reviewer(args.target, secret)
            print("Reviewer created.")
            return
        if not args.reviewer:
            parser.error("--reviewer is required")
        if not authenticate(args.reviewer, getpass.getpass("Reviewer secret: ")):
            raise ValueError("Invalid reviewer credentials")
        knowledge_id = int(args.target)
        if args.action == "translation-show":
            from backend.translation import get_candidate
            candidate = get_candidate(knowledge_id)
            if candidate is None:
                raise ValueError("Translation not found")
            print(json.dumps(candidate, ensure_ascii=False, indent=2))
        elif args.action == "translation-approve":
            from backend.translation import approve_reviewer
            if not args.rationale or not approve_reviewer(knowledge_id, args.reviewer, args.rationale):
                raise ValueError("Valid translation and review rationale are required")
            print("Translation review recorded.")
        elif args.action == "show":
            print(json.dumps(show(knowledge_id), ensure_ascii=False, indent=2))
        else:
            if not args.rationale:
                parser.error("--rationale is required for decisions")
            decide(knowledge_id, args.action, args.reviewer, args.rationale)
            print("Safety review recorded.")
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    cli()
