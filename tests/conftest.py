import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import pytest
import pytest_asyncio
import db
import handlers
import helpers

_TITLES = {}
_CONFIG = None


def _humanize(name: str) -> str:
    if name.startswith("test_"):
        name = name[5:]
    m = re.match(r"^(\d+(?:_\d+)*)_(.*)$", name)
    if m:
        num = m.group(1).replace("_", ".")
        rest = m.group(2).replace("_", " ")
        return f"{num} {rest[:1].upper()}{rest[1:]}"
    return name.replace("_", " ").capitalize()


def pytest_configure(config):
    global _CONFIG
    _CONFIG = config


def pytest_collection_modifyitems(items):
    for item in items:
        doc = getattr(item.function, "__doc__", None)
        if doc:
            _TITLES[item.nodeid] = doc.strip().splitlines()[0]
        else:
            _TITLES[item.nodeid] = _humanize(item.name)


def pytest_runtest_logreport(report):
    if _CONFIG is None:
        return

    tr = _CONFIG.pluginmanager.get_plugin("terminalreporter")
    if not tr:
        return

    title = _TITLES.get(report.nodeid, report.nodeid.split("::")[-1])

    if report.when == "setup" and report.skipped:
        tr.write_line(f"[ SKIP ] {title}")
        return

    if report.when != "call":
        return

    if report.passed:
        status = "XPASS" if hasattr(report, "wasxfail") else " PASS "
    elif report.failed:
        status = " FAIL "
    elif report.skipped:
        status = "XFAIL" if hasattr(report, "wasxfail") else " SKIP "
    else:
        status = " ???? "

    tr.write_line(f"[{status}] {title}")


@pytest_asyncio.fixture
async def app(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    await db.init_db()

    # Стартовая игра только для изолированной тестовой БД
    await helpers.insert_game(
        "Catan",
        "Классическая стратегия о колонизации острова. 3–4 игрока, 60–90 минут.",
    )

    disp = helpers.FakeStateDispenser()
    fake_bot = helpers.FakeBot(disp, helpers.FakeAPI())
    monkeypatch.setattr(handlers, "bot", fake_bot)
    monkeypatch.setattr(handlers, "ADMIN_IDS", [helpers.ADMIN_ID])

    return helpers.Harness(disp)