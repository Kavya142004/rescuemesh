"""Command line tasks: ``python -m app.cli create-admin``, ``seed`` and ``stations``."""

import argparse
import csv
import getpass
import os
import secrets

from sqlalchemy import select

from app.core.security import hash_password
from app.db.models import Station, User
from app.db.session import get_sessionmaker
from app.services.audit import add_audit_log


def create_admin(email: str, name: str) -> None:
    password = os.environ.get("ADMIN_PASSWORD") or getpass.getpass("Password (10+ characters): ")
    if len(password) < 10:
        raise SystemExit("The password must have at least 10 characters.")
    with get_sessionmaker()() as db:
        user = db.scalar(select(User).where(User.email == email.lower()))
        if user is None:
            user = User(email=email.lower(), full_name=name)
            db.add(user)
        user.password_hash = hash_password(password)
        user.role, user.is_active = "admin", True
        db.flush()
        add_audit_log(db, user, "user.admin_created", user.email)
        db.commit()
    print(f"Administrator {email.lower()} is ready.")


def seed() -> None:
    from app.seed import run

    password = os.environ.get("DEMO_PASSWORD") or secrets.token_urlsafe(12)
    with get_sessionmaker()() as db:
        already_seeded = db.scalar(select(User.id).limit(1)) is not None
        accounts = [] if already_seeded else run(db, password)
    print("Demo accounts:", ", ".join(accounts) or "already seeded, nothing changed")
    if accounts:
        print("Password for all of them:", password)


def load_stations(path: str) -> None:
    """A CSV file with number,name,x,y,center: metres from the left and from the top, center is yes or empty."""
    with open(path, encoding="utf-8") as file, get_sessionmaker()() as db:
        rows = list(csv.DictReader(file))
        if sum(row["center"] == "yes" for row in rows) != 1:
            raise SystemExit("Exactly one station has to be the center.")
        for row in rows:
            db.merge(Station(id=int(row["number"]), name=row["name"], x=float(row["x"]), y=float(row["y"]),
                             is_center=row["center"] == "yes", is_on=True))  # fmt: skip
        db.commit()
    print(f"{len(rows)} stations are saved. Restart the application to use them.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    admin = commands.add_parser("create-admin", help="create or reset an administrator")
    admin.add_argument("--email", required=True)
    admin.add_argument("--name", default="Administrator")
    commands.add_parser("seed", help="load demo data into an empty database")
    stations = commands.add_parser("stations", help="load your own stations from a CSV file")
    stations.add_argument("file")
    args = parser.parse_args()
    if args.command == "create-admin":
        create_admin(args.email, args.name)
    elif args.command == "stations":
        load_stations(args.file)
    else:
        seed()


if __name__ == "__main__":
    main()
