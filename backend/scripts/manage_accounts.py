"""Safe CLI utility for provisioning Admin accounts and rotating user passwords."""

import argparse
import getpass
import sys
from pathlib import Path

# Ensure `app` package is importable when running as `python scripts/manage_accounts.py`
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal
from app.services.auth_service import create_admin_account, reset_user_password


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Provision Admin accounts or rotate passwords in college_attendance_db."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_admin = sub.add_parser("create-admin", help="Create a new ADMIN user")
    p_admin.add_argument("--username", required=True)
    p_admin.add_argument("--email", required=True)
    p_admin.add_argument("--full-name", required=True)

    p_reset = sub.add_parser("reset-password", help="Rotate password for an existing user")
    p_reset.add_argument("--user", required=True, help="Username or email")

    args = parser.parse_args()
    password = getpass.getpass("Enter password (min 8 chars): ")
    confirm = getpass.getpass("Confirm password: ")
    if len(password) < 8 or password != confirm:
        print("Error: passwords must match and be at least 8 characters.", file=sys.stderr)
        sys.exit(1)

    with SessionLocal() as db:
        if args.command == "create-admin":
            user = create_admin_account(db, args.username, args.email, args.full_name, password)
            print(f"Created ADMIN user '{user.username}' (id={user.user_id}).")
        elif args.command == "reset-password":
            user = reset_user_password(db, args.user, password)
            print(f"Updated password hash for '{user.username}' (role={user.role}).")


if __name__ == "__main__":
    main()
