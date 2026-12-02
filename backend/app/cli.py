"""Account management. Run from backend/:

python -m app.cli create-user alice
python -m app.cli set-password alice
python -m app.cli list-users
"""

import argparse
import getpass
import sys

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.user import User
from app.services.auth_service import hash_password

MIN_PASSWORD_LENGTH = 10


def _ask_password() -> str:
    if not sys.stdin.isatty():  # e.g. piped in: echo secret | python -m app.cli create-user bob
        return sys.stdin.readline().rstrip("\n")
    while True:
        password = getpass.getpass("Password: ")
        if len(password) < MIN_PASSWORD_LENGTH:
            print(f"Use at least {MIN_PASSWORD_LENGTH} characters.")
            continue
        if getpass.getpass("Repeat password: ") == password:
            return password
        print("Passwords don't match, try again.")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("create-user", "set-password"):
        sub.add_parser(name).add_argument("username")
    sub.add_parser("list-users")
    args = parser.parse_args()

    with SessionLocal() as db:
        if args.command == "list-users":
            for user in db.scalars(select(User).order_by(User.username)):
                print(user.username)
            return
        user = db.scalar(select(User).where(User.username == args.username))
        if args.command == "create-user" and user is not None:
            sys.exit(f"User '{args.username}' already exists. Use set-password to change it.")
        if args.command == "set-password" and user is None:
            sys.exit(f"No user '{args.username}'.")
        password = _ask_password()
        if len(password) < MIN_PASSWORD_LENGTH:
            sys.exit(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
        if user is None:
            db.add(User(username=args.username, password_hash=hash_password(password)))
        else:
            user.password_hash = hash_password(password)
            user.sessions.clear()  # sign out everywhere after a password change
        db.commit()
        print(f"{'Created' if args.command == 'create-user' else 'Updated'} user '{args.username}'.")


if __name__ == "__main__":
    main()
