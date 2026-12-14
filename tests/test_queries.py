import csv
import pytest
import database
import queries
from conftest import EXPECTED

def read_expected(name):
    with open(EXPECTED / f"{name}.csv", newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))

# Load
def test_load_counts(db):
    assert db.sets.count_documents({}) == 18540
    assert db.themes.count_documents({}) == 464
    assert db.minifigs.count_documents({}) == 15790


def test_set_documents_have_expected_types(db):
    doc = db.sets.find_one({"_id": "75419-1"})
    assert doc["name"] == "Death Star"
    assert doc["year"] == 2025 and doc["num_parts"] == 9031
    assert doc["has_minifigs"] is True


def test_reload_replaces_instead_of_duplicating(db):
    counts = database.load_all(db)
    assert counts == {"sets": 18540, "themes": 464, "minifigs": 15790}
    assert db.sets.count_documents({}) == 18540


# The Summary of the Year

def test_year_summary_matches_workbook(db):
    rows = {r["year"]: r for r in queries.year_summary(db)}
    expected = read_expected("by_year")
    assert len(rows) == len(expected) == 51
    for want in expected:
        got = rows[int(want["year"])]
        assert got["sets"] == int(want["sets"])
        assert got["avg_parts"] == pytest.approx(float(want["avg_parts"]), abs=0.01)
        # The workbook rounds this share to a whole percent; ours keeps one decimal.
        assert got["pct_with_minifigs"] == pytest.approx(float(want["pct_with_minifigs"]), abs=0.5)

def test_year_summary_respects_filters(db):
    rows = queries.year_summary(db, 2000, 2002, min_parts=100)
    assert [r["year"] for r in rows] == [2000, 2001, 2002]
    full = {r["year"]: r["sets"] for r in queries.year_summary(db, 2000, 2002)}
    assert all(r["sets"] < full[r["year"]] for r in rows)

def test_year_summary_parent_theme_filter(db):
    rows = queries.year_summary(db, 1975, 2025, parent_themes=["Star Wars"])
    assert sum(r["sets"] for r in rows) == db.sets.count_documents({"parent_theme": "Star Wars"})


# The themes

def test_theme_summary_matches_workbook(db):
    expected = read_expected("by_theme")[:10]
    by_name = {r["theme"]: r for r in queries.theme_summary(db, limit=400)}
    for want in expected:
        got = by_name[want["theme_name"]]
        assert got["sets"] == int(want["sets"])
        assert got["max_parts"] == int(want["max_parts"])
        assert got["avg_parts"] == pytest.approx(float(want["avg_parts"]), abs=0.01)
        assert got["avg_minifigs"] == pytest.approx(float(want["avg_minifigs"]), abs=0.01)


def test_theme_summary_is_sorted_and_limited(db):
    rows = queries.theme_summary(db, limit=5)
    assert len(rows) == 5
    assert rows[0]["theme"] == "Star Wars" and rows[0]["sets"] == 936
    assert [r["sets"] for r in rows] == sorted((r["sets"] for r in rows), reverse=True)


def test_min_sets_removes_tiny_themes(db):
    rows = queries.theme_summary(db, sort_by="avg_parts", min_sets=20, limit=400)
    assert rows and all(r["sets"] >= 20 for r in rows)


def test_parent_theme_grouping_rolls_up(db):
    parents = {r["theme"]: r for r in queries.theme_summary(db, group_by="parent_theme", limit=400)}
    assert parents["Star Wars"]["sets"] == db.sets.count_documents({"parent_theme": "Star Wars"})


def test_top_themes_per_year(db):
    rows = queries.top_themes_per_year(db, 2020, 2022, top_n=3)
    assert [r["year"] for r in rows] == [2020, 2021, 2022]
    for row in rows:
        assert len(row["top"]) == 3
        counts = [t["sets"] for t in row["top"]]
        assert counts == sorted(counts, reverse=True)


# Piece buckets
def test_piece_buckets_match_workbook(db):
    rows = queries.piece_buckets(db)
    expected = read_expected("pieces_vs_minifigs")
    assert [r["piece_bucket"] for r in rows] == [e["piece_bucket"] for e in expected]
    for got, want in zip(rows, expected):
        assert got["no_minifigs"] == int(want["No minifigs"])
        assert got["has_minifigs"] == int(want["Has minifigs"])
    assert sum(r["no_minifigs"] + r["has_minifigs"] for r in rows) == 18540


# Overall quality of data -> joining by the theme name

def test_theme_names_are_not_unique(db):
    rows = {r["theme_name"]: r for r in queries.theme_reconciliation(db)}
    star_wars = rows["Star Wars"]
    assert star_wars["theme_rows"] == 4
    assert sorted(star_wars["parents"]) == ["Mindstorms", "Seasonal", "Star Wars", "Technic"]


def test_joining_by_name_reconciles_exactly(db):
    rows = queries.theme_reconciliation(db)
    assert len(rows) == 400
    assert all(r["declared_sets"] == r["actual_sets"] for r in rows)
    assert sum(r["actual_sets"] for r in rows) == 18540


# The minifigs

def test_top_minifigs(db):
    rows = queries.top_minifigs(db, limit=3)
    assert [r["total_sets_appeared"] for r in rows] == [41, 37, 34]


def test_minifig_part_counts_total(db):
    assert sum(r["figures"] for r in queries.minifig_part_counts(db)) == 15790


# Search filter and validation

def test_build_filter_ignores_empty_fields():
    assert queries.build_filter() == {}
    assert queries.build_filter(name=" Death Star ", year=2025, min_parts=100) == {
        "name": "Death Star", "year": 2025, "num_parts": {"$gte": 100}}


def test_search_filter_finds_the_set(db):
    assert [d["_id"] for d in db.sets.find(queries.build_filter(name="Death Star", year=2025))] == ["75419-1"]


@pytest.mark.parametrize("builder, args", [
    (queries.build_year_summary, (2000, 1990)),
    (queries.build_year_summary, (1975, 2025, -1)),
    (queries.build_theme_summary, (1975, 2025, 0, None, "bogus")),
    (queries.build_top_themes_per_year, (2025, 2015)),
])
def test_bad_arguments_are_rejected(builder, args):
    with pytest.raises(ValueError):
        builder(*args)

def test_pipelines_never_write():
    """No pipeline may modify the data (no $out or $merge stages)."""
    pipelines = [queries.build_year_summary(), queries.build_theme_summary(),
                 queries.build_top_themes_per_year(), queries.build_piece_buckets(),
                 queries.build_theme_reconciliation(), queries.build_minifig_part_counts()]
    for pipeline in pipelines:
        assert not any(set(stage) & {"$out", "$merge"} for stage in pipeline)