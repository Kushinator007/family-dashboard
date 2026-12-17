"""Shared lists (groceries, to-dos, checklists), after FamilyFrame's lists. Tables from migration 010."""
import sqlite3

KINDS = {"shopping": "Shopping", "todo": "To-do", "checklist": "Checklist"}
COLORS = {"sage": "#2e9d4f", "sand": "#c9a227", "sky": "#2f80ed", "rose": "#e53935", "plum": "#8e44ad", "slate": "#6c757d"}
MAX_LISTS = 8
MAX_ITEMS = 60
_NOW = "strftime('%Y-%m-%dT%H:%M:%SZ', 'now')"


def all_lists(conn: sqlite3.Connection, display_only: bool = False) -> list[dict]:
    where = "WHERE on_display = 1" if display_only else ""
    out = []
    for l in conn.execute(f"SELECT * FROM lists {where} ORDER BY pinned DESC, position, id"):
        items = conn.execute("SELECT * FROM list_items WHERE list_id = ? ORDER BY done, position, id", (l["id"],)).fetchall()
        if l["hide_done"]:
            items = [i for i in items if not i["done"]]
        out.append({**dict(l), "items": items, "left": sum(1 for i in items if not i["done"]),
                    "hex": COLORS.get(l["color"], COLORS["sage"])})
    return out


def create_list(conn, name: str, kind: str, color: str) -> int | None:
    name = (name or "").strip()[:60]
    if not name or conn.execute("SELECT COUNT(*) FROM lists").fetchone()[0] >= MAX_LISTS:
        return None
    kind = kind if kind in KINDS else "todo"
    color = color if color in COLORS else "sage"
    pos = conn.execute("SELECT COALESCE(MAX(position), 0) + 1 FROM lists").fetchone()[0]
    return conn.execute(f"INSERT INTO lists (name, kind, color, position, created_at, updated_at) "
                        f"VALUES (?, ?, ?, ?, {_NOW}, {_NOW})", (name, kind, color, pos)).lastrowid


def update_list(conn, list_id: int, name: str, color: str, on_display: bool, hide_done: bool) -> None:
    name = (name or "").strip()[:60]
    if name:
        conn.execute(f"UPDATE lists SET name = ?, color = ?, on_display = ?, hide_done = ?, updated_at = {_NOW} WHERE id = ?",
                     (name, color if color in COLORS else "sage", int(on_display), int(hide_done), list_id))


def delete_list(conn, list_id: int) -> None:
    conn.execute("DELETE FROM list_items WHERE list_id = ?", (list_id,))
    conn.execute("DELETE FROM lists WHERE id = ?", (list_id,))


def add_item(conn, list_id: int, text: str) -> int | None:
    text = (text or "").strip()[:120]
    if not text or not conn.execute("SELECT 1 FROM lists WHERE id = ?", (list_id,)).fetchone():
        return None
    if conn.execute("SELECT COUNT(*) FROM list_items WHERE list_id = ?", (list_id,)).fetchone()[0] >= MAX_ITEMS:
        return None
    pos = conn.execute("SELECT COALESCE(MAX(position), 0) + 1 FROM list_items WHERE list_id = ?", (list_id,)).fetchone()[0]
    return conn.execute(f"INSERT INTO list_items (list_id, text, position, created_at) VALUES (?, ?, ?, {_NOW})",
                        (list_id, text, pos)).lastrowid


def toggle_item(conn, item_id: int) -> None:
    conn.execute(f"UPDATE list_items SET done = 1 - done, done_at = CASE WHEN done = 0 THEN {_NOW} END WHERE id = ?",
                 (item_id,))


def delete_item(conn, item_id: int) -> None:
    conn.execute("DELETE FROM list_items WHERE id = ?", (item_id,))


def clear_done(conn, list_id: int) -> None:
    conn.execute("DELETE FROM list_items WHERE list_id = ? AND done = 1", (list_id,))
