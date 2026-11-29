"""Admin commands for the portal.

  python manage.py init-db
  python manage.py add-user USERNAME --name "Full Name" --role student --group 1
  python manage.py add-user lecturer1 --name "Dr. X" --role lecturer
  python manage.py import-csv students.csv      (columns: username,name,group[,password])
  python manage.py set-password USERNAME
  python manage.py list-users
"""
import argparse
import csv
import getpass
import secrets
import string
import sys

from werkzeug.security import generate_password_hash

import db

ALPHABET = string.ascii_letters + string.digits


def gen_password(n=10):
    return "".join(secrets.choice(ALPHABET) for _ in range(n))


def add_user(conn, username, name, role, group, password):
    if role == "student" and not group:
        sys.exit("Students need --group")
    if group and not (1 <= group <= db.NUM_GROUPS):
        sys.exit(f"Group must be between 1 and {db.NUM_GROUPS}")
    conn.execute(
        "INSERT INTO users (username, full_name, password_hash, role, group_id) VALUES (?,?,?,?,?)",
        (username, name, generate_password_hash(password), role,
         group if role == "student" else None))


def main():
    p = argparse.ArgumentParser(description="Cyber range portal admin")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init-db")
    a = sub.add_parser("add-user")
    a.add_argument("username")
    a.add_argument("--name", required=True)
    a.add_argument("--role", choices=["student", "lecturer"], required=True)
    a.add_argument("--group", type=int)
    i = sub.add_parser("import-csv")
    i.add_argument("path")
    s = sub.add_parser("set-password")
    s.add_argument("username")
    sub.add_parser("list-users")
    args = p.parse_args()

    db.init_db()
    with db.connect() as conn:
        if args.cmd == "init-db":
            print(f"Database ready at {db.DB_PATH} with {db.NUM_GROUPS} groups")
        elif args.cmd == "add-user":
            pw = getpass.getpass(f"Password for {args.username}: ")
            if len(pw) < 8:
                sys.exit("Password must be at least 8 characters")
            add_user(conn, args.username, args.name, args.role, args.group, pw)
            print(f"Added {args.role} {args.username}")
        elif args.cmd == "import-csv":
            with open(args.path, newline="") as f:
                for row in csv.DictReader(f):
                    pw = (row.get("password") or "").strip() or gen_password()
                    add_user(conn, row["username"].strip(), row["name"].strip(),
                             "student", int(row["group"]), pw)
                    print(f"{row['username'].strip():<15} group {row['group']}  password: {pw}")
            print("Give each student their password; it is stored only as a hash.")
        elif args.cmd == "set-password":
            pw = getpass.getpass(f"New password for {args.username}: ")
            if len(pw) < 8:
                sys.exit("Password must be at least 8 characters")
            cur = conn.execute("UPDATE users SET password_hash = ? WHERE username = ?",
                               (generate_password_hash(pw), args.username))
            print("Updated" if cur.rowcount else "No such user")
        elif args.cmd == "list-users":
            for r in conn.execute("SELECT username, full_name, role, group_id FROM users "
                                  "ORDER BY role, group_id, username"):
                print(f"{r['username']:<15} {r['role']:<9} group {r['group_id'] or '-':<3} {r['full_name']}")


if __name__ == "__main__":
    main()
