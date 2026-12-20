import csv
import json

import pytest
from streamlit.runtime.media_file_manager import MediaFileManager
from streamlit.testing.v1 import AppTest

from src import database as db
from src.pipeline import ROOT, replay
from src.validation import variants


@pytest.fixture(autouse=True)
def local(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB", tmp_path / "test.sqlite3")


def test_guard():
    for row in replay():
        if row["is_superseded"] or not row["draft_reply"]:
            with pytest.raises(ValueError):
                db.save(row, "Approved", row["draft_reply"] or "ok")
    assert not db.history()


def test_review():
    r = next(r for r in replay() if db.eligible(r, {}))
    with pytest.raises(ValueError):
        db.save(r, "Approved", "Refund approved")
    db.save(r, "Corrected", correction="GENERAL_COMPLAINT", reason="New context")
    replay()
    assert db.history()[-1]["correction"] == "GENERAL_COMPLAINT"
    with pytest.raises(ValueError):
        db.save(r, "Approved", r["draft_reply"], version=1)
    db.save(r, "Pending", version=1)
    db.save(r, "Rejected", version=2)
    with pytest.raises(ValueError):
        db.save(r, "Reviewed", version=2)
    assert len(db.history()) == 3


def test_dashboard():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run()

    def go(page):
        app.radio[0].set_value(page).run()
        assert not app.exception

    def click(label):
        next(x for x in app.button if x.label == label).click().run()
        assert not app.exception

    assert not app.exception and app.metric[0].value == "24"
    go("Inbox")
    app.multiselect[0].set_value(["CRITICAL"]).run()
    assert len(app.dataframe[0].value) == 1
    assert not any(x.label == "Approve draft" for x in app.button)
    go("Review Queue")
    app.selectbox(key="selectReview Queue").set_value("m05").run()
    text = variants(replay()[4])[1]
    app.text_area[0].set_value(text).run()
    click("Save edit")
    assert db.history()[-1]["edited_reply"] == text
    click("Approve draft")
    go("Settings")
    click("Rerun processing")
    assert db.history()[-1]["status"] == "Approved"
    go("Escalations")
    click("Escalate")
    assert db.history()[-1]["status"] == "Escalated"
    go("Analytics")
    go("Audit History")
    assert len(app.dataframe[0].value) == 3


def test_correction_and_reset_across_sessions():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run()
    app.radio[0].set_value("Inbox").run()
    app.text_input[0].set_value("SR-40087").run()
    assert len(app.dataframe[0].value) == 1
    next(x for x in app.selectbox if x.label == "Corrected intent").set_value(
        "PRODUCT_SAFETY"
    ).run()
    next(x for x in app.button if x.label == "Save correction").click().run()
    assert not app.exception and db.history()[-1]["correction"] == "PRODUCT_SAFETY"
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run()
    assert app.metric[3].value == "2" and app.metric[1].value == "9"
    app.radio[0].set_value("Escalations").run()
    app.selectbox(key="selectEscalations").set_value("m05").run()
    assert not any(x.label == "Approve draft" for x in app.button)
    next(x for x in app.button if x.label == "Reset review decision").click().run()
    assert not app.exception and db.history()[-1]["status"] == "Pending"
    app.radio[0].set_value("Overview").run()
    assert app.metric[3].value == "1" and app.metric[1].value == "10"


def test_reviewed_metrics():
    r = next(r for r in replay() if r["automation_candidate"])
    with pytest.raises(ValueError):
        db.save(r, "Edited", r["draft_reply"])
    db.save(r, "Edited", variants(r)[1])
    db.save(r, "Pending", version=1)
    db.save(r, "Rejected", version=2)
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run()
    app.radio[0].set_value("Analytics").run()
    assert not app.exception
    assert [m.value for m in app.metric] == ["0%", "0%", "21%", "25%"]


def test_invalid_edit_cannot_be_approved():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run()
    app.radio[0].set_value("Review Queue").run()
    app.selectbox(key="selectReview Queue").set_value("m05").run()
    app.text_area[0].set_value("I guarantee the technician will arrive.").run()
    assert next(x for x in app.button if x.label == "Approve draft").disabled
    assert next(x for x in app.button if x.label == "Save edit").disabled
    assert not db.history()


def test_search_retains_filters_until_clear():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run()
    app.radio[0].set_value("Inbox").run()
    app.multiselect(key="filter_risk_level").set_value(["HIGH", "CRITICAL"]).run()
    assert len(app.dataframe[0].value) == 5
    app.text_input[0].set_value("refund").run()
    assert app.dataframe[0].value.empty
    assert app.multiselect(key="filter_risk_level").value == ["HIGH", "CRITICAL"]
    next(b for b in app.button if b.label == "Clear search and filters").click().run()
    assert len(app.dataframe[0].value) == 24 and not app.text_input[0].value
    app.text_input[0].set_value(" SR40133 ").run()
    assert app.selectbox(key="selectInbox").value == "m24"


def test_priority_change_keeps_selection():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run()
    app.radio[0].set_value("Escalations").run()
    app.selectbox(key="selectEscalations").set_value("m02").run()

    def button(label):
        return next(b for b in app.button if b.label == label)

    assert button("Save correction").disabled
    next(s for s in app.selectbox if s.label == "Corrected intent").set_value(
        "PRODUCT_SAFETY"
    ).run()
    button("Save correction").click().run()
    assert app.selectbox(key="selectEscalations").value == "m02"
    button("Reset review decision").click().run()
    assert app.selectbox(key="selectEscalations").value == "m02"
    button("Escalate").click().run()
    assert button("Escalate").disabled and not app.exception
    button("Mark reviewed").click().run()
    assert button("Mark reviewed").disabled


def test_download_payloads_and_local_copy(monkeypatch, tmp_path):
    from ui import pages

    monkeypatch.setattr(pages, "ROOT", tmp_path)
    original = MediaFileManager.add
    downloads = {}

    def capture(manager, data, *args, **kwargs):
        if kwargs.get("is_for_static_download"):
            downloads[kwargs["file_name"]] = data
        return original(manager, data, *args, **kwargs)

    monkeypatch.setattr(MediaFileManager, "add", capture)
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run()
    app.radio[0].set_value("Settings").run()
    next(b for b in app.button if b.label == "Rerun processing").click().run()
    assert "Reprocessed 24" in app.success[0].value
    next(b for b in app.button if b.label == "Save both files locally").click().run()
    assert not app.exception and set(downloads) == {"reviews.json", "reviews.csv"}
    folder = next((tmp_path / "local_exports").iterdir())
    for name, payload in downloads.items():
        assert (folder / name).read_bytes() == payload
    rows = json.loads(downloads["reviews.json"])
    assert len(rows) == 24 and all(not row["external_send_allowed"] for row in rows)
    with (folder / "reviews.csv").open(encoding="utf-8-sig", newline="") as file:
        assert [row["message_id"] for row in csv.DictReader(file)] == [
            row["message_id"] for row in rows
        ]


def test_public_sessions_do_not_share_reviews(monkeypatch):
    from src import llm_adapter

    monkeypatch.setattr(llm_adapter, "ENABLED", True)

    def demo():
        session = AppTest.from_file(
            str(ROOT / "public_demo.py"), default_timeout=25
        ).run()
        assert not session.exception
        return session

    first = demo()
    first.radio[0].set_value("Review Queue").run()
    next(b for b in first.button if b.label == "Escalate").click().run()
    first.radio[0].set_value("Audit History").run()
    assert len(first.dataframe[0].value) == 1
    other = demo()
    other.radio[0].set_value("Audit History").run()
    assert other.dataframe[0].value.empty
    other.radio[0].set_value("Settings").run()
    assert not {"Save both files locally", "Check local availability"}.intersection(
        b.label for b in other.button
    )
    assert not db.DB.exists()
