import os
import tempfile

import pytest

# Point the app at a throwaway database before it is imported.
_tmp = tempfile.mkdtemp()
os.environ["DASHBOARD_DB"] = os.path.join(_tmp, "test.db")

from app import auth, db  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db():
    import gc
    gc.collect()  # close connections left open by `with db.connect()` (Windows locks open files)
    path = os.environ["DASHBOARD_DB"]
    for suffix in ("", "-wal", "-shm"):
        if os.path.exists(path + suffix):
            os.remove(path + suffix)
    auth._failures.clear()
    import shutil
    for sub in ("photos", "thumbs"):
        shutil.rmtree(os.path.join(_tmp, sub), ignore_errors=True)
    db.migrate()
    yield


@pytest.fixture
def users():
    with db.get_conn() as conn:
        for name in ("Mom", "Dad"):
            conn.execute("INSERT INTO users (name, role, password_hash) VALUES (?, 'family', ?)",
                         (name, auth.hash_password("secret123")))
