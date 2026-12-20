"""Admin command line. Run ON THE PI as the service user, e.g.:

  sudo -u dashboard /opt/family-dashboard/.venv/bin/python -m app.manage add-user Mom
  sudo -u dashboard /opt/family-dashboard/.venv/bin/python -m app.manage list-users
  sudo -u dashboard /opt/family-dashboard/.venv/bin/python -m app.manage set-password Mom
  sudo -u dashboard /opt/family-dashboard/.venv/bin/python -m app.manage remove-user Mom
  sudo -u dashboard /opt/family-dashboard/.venv/bin/python -m app.manage household-password
  sudo -u dashboard /opt/family-dashboard/.venv/bin/python -m app.manage household-sign-out-all

(run from /opt/family-dashboard). Passwords are prompted, never passed as arguments.
"""
import argparse
import getpass
import re
import sys

from app import auth, db, tasks

COLORS = ["#8e44ad", "#f08c00", "#2e9d4f", "#2f80ed", "#6c757d"]   # purple, orange, green, blue, grey


def _prompt_password(minimum: int = 6) -> str:
    while True:
        pw = getpass.getpass(f"New password (min {minimum} characters): ")
        if len(pw) < minimum:
            print("Too short.")
            continue
        if pw != getpass.getpass("Repeat: "):
            print("Didn't match.")
            continue
        return pw


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m app.manage")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add-user"); a.add_argument("name"); a.add_argument("--admin", action="store_true")
    a.add_argument("--color", help="hex colour like #4f8cc9")
    sub.add_parser("list-users")
    s = sub.add_parser("set-password"); s.add_argument("name")
    r = sub.add_parser("remove-user"); r.add_argument("name")
    sc = sub.add_parser("set-color"); sc.add_argument("name"); sc.add_argument("color", help="purple, orange, green, blue, grey or #rrggbb")
    sr = sub.add_parser("set-role"); sr.add_argument("name"); sr.add_argument("role", choices=["admin", "family"])
    sub.add_parser("household-password", help="set or change the home Wi-Fi household password (signs out household phones)")
    sub.add_parser("household-sign-out-all", help="sign out every household phone")
    sub.add_parser("household-password-off", help="remove the household password and sign out household phones")
    args = p.parse_args(argv)

    db.migrate()
    with db.get_conn() as conn:
        if args.cmd == "list-users":
            for u in conn.execute("SELECT name, role, color FROM users ORDER BY name"):
                print(f"{u['name']:<20} {u['role']:<7} {u['color']}")
            return 0
        if args.cmd == "household-password":
            uid = auth.household_user_id(conn)
            n = auth.set_household_password(conn, uid, _prompt_password(auth.HOUSEHOLD_MIN_LENGTH))
            tasks.audit(conn, None, "cli", "household-password", str(n))
            print(f"Household password set; {n} household phone session(s) signed out.")
            return 0
        if args.cmd == "household-password-off":
            uid = auth.household_user_id(conn)
            conn.execute("UPDATE users SET password_hash = '!' WHERE id = ?", (uid,))
            n = auth.revoke_user_sessions(conn, uid)
            tasks.audit(conn, None, "cli", "household-password-off", str(n))
            print(f"Household password removed; {n} household phone session(s) signed out. "
                  "The home-Wi-Fi site shows the per-person form again.")
            return 0
        if args.cmd == "household-sign-out-all":
            n = auth.revoke_user_sessions(conn, auth.household_user_id(conn))
            tasks.audit(conn, None, "cli", "household-sign-out-all", str(n))
            print(f"Signed out {n} household phone session(s).")
            return 0
        if args.cmd == "add-user":
            name = args.name.strip()
            if not name or len(name) > 40:
                print("Name must be 1-40 characters."); return 1
            if name == auth.HOUSEHOLD_NAME or conn.execute("SELECT 1 FROM users WHERE name = ?", (name,)).fetchone():
                print("That name already exists."); return 1
            count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            color = args.color or COLORS[count % len(COLORS)]
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
                print("Colour must look like #4f8cc9."); return 1
            conn.execute("INSERT INTO users (name, role, color, password_hash) VALUES (?, ?, ?, ?)",
                         (name, "admin" if args.admin else "family", color,
                          auth.hash_password(_prompt_password())))
            tasks.audit(conn, None, "cli", "add-user", name)
            print(f"Added {name}.")
            return 0
        if args.name == auth.HOUSEHOLD_NAME:
            print("Household is the shared phone person. Use household-password or household-sign-out-all."); return 1
        user = conn.execute("SELECT id FROM users WHERE name = ?", (args.name,)).fetchone()
        if user is None:
            print("No such user."); return 1
        if args.cmd == "set-password":
            conn.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                         (auth.hash_password(_prompt_password()), user["id"]))
            conn.execute("DELETE FROM sessions WHERE user_id = ?", (user["id"],))
            tasks.audit(conn, None, "cli", "set-password", args.name)
            print("Password changed; that person's phones must log in again.")
        elif args.cmd == "set-color":
            named = {"purple": "#8e44ad", "orange": "#f08c00", "green": "#2e9d4f", "blue": "#2f80ed", "grey": "#6c757d"}
            color = named.get(args.color.lower(), args.color)
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
                print("Colour must be purple, orange, green, blue, grey or look like #4f8cc9."); return 1
            conn.execute("UPDATE users SET color = ? WHERE id = ?", (color, user["id"]))
            tasks.audit(conn, None, "cli", "set-color", f"{args.name}={color}")
            print(f"{args.name} is now {color}.")
        elif args.cmd == "set-role":
            conn.execute("UPDATE users SET role = ? WHERE id = ?", (args.role, user["id"]))
            tasks.audit(conn, None, "cli", "set-role", f"{args.name}={args.role}")
            print(f"{args.name} is now {args.role}.")
        elif args.cmd == "remove-user":
            conn.execute("DELETE FROM users WHERE id = ?", (user["id"],))
            tasks.audit(conn, None, "cli", "remove-user", args.name)
            print("Removed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
