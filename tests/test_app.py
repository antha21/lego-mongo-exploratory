from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest
import database
import queries

APP = str(Path(__file__).resolve().parents[1] / "app.py")

@pytest.fixture
def app(db, monkeypatch):
    monkeypatch.setattr(database, "get_database", lambda: db)
    monkeypatch.setattr(queries, "search", lambda database_, query, limit=20: (
        list(db.sets.find(query).limit(limit)),
        {"plan": "COLLSCAN", "keys_examined": 0, "docs_examined": 18540,
         "returned": 1, "millis": 3}))
    return AppTest.from_file(APP, default_timeout=120)


def test_app_renders_without_exceptions(app):
    app.run()
    assert not app.exception
    assert [t.label for t in app.tabs] == [
        "Trends", "Themes", "Minifigures", "Search & Index Lab", "Data check"]


def test_filters_change_the_trend_table(app):
    app.run()
    app.sidebar.slider[0].set_value((2000, 2002)).run()
    assert not app.exception
    years = app.dataframe[0].value.index.tolist()
    assert years == [2000, 2001, 2002]


def test_data_check_runs_on_demand(app):
    app.run()
    assert "Time to run" not in [m.label for m in app.metric]
    next(b for b in app.button if b.label == "Run the check").click().run()
    assert not app.exception
    metrics = {m.label: m.value for m in app.metric}
    assert metrics["Theme names whose totals reconcile"] == "400 of 400"


def test_search_form_shows_work_metrics(app):
    app.run()
    app.text_input[0].set_value("Death Star")
    next(b for b in app.button if b.label == "Search").click().run()
    assert not app.exception
    labels = [m.label for m in app.metric]
    assert "Documents examined" in labels
