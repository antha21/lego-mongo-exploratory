from pymongo import ASCENDING, DESCENDING

BUCKET_BOUNDARIES = [0, 101, 251, 501, 1001, 2501, 1_000_000]
BUCKET_LABELS = ["1-100", "101-250", "251-500", "501-1000", "1001-2500", "2500+"]

# The secondary will index the Index Lab as it can create and also drop.
INDEXES = {
    "idx_sets_name": [("name", ASCENDING)],
    "idx_sets_year_parts": [("year", ASCENDING), ("num_parts", DESCENDING)],
    "idx_sets_theme_name": [("theme_name", ASCENDING)],
}


def _check_years(start_year, end_year):
    if not (1900 <= start_year <= end_year <= 2100):
        raise ValueError("Choose an ordered year range between 1900 and 2100.")


def _match_stage(start_year, end_year, min_parts=0, parent_themes=None):
    """The shared $match used by the trend and theme pipelines."""
    _check_years(start_year, end_year)
    if min_parts < 0:
        raise ValueError("Minimum parts must not be negative.")
    conditions = {
        "year": {"$gte": start_year, "$lte": end_year},
        "num_parts": {"$gte": min_parts},
    }
    if parent_themes:
        conditions["parent_theme"] = {"$in": list(parent_themes)}
    return {"$match": conditions}
 
# The pipelines that are on the sets collection

def build_year_summary(start_year=1975, end_year=2025, min_parts=0, parent_themes=None):
    """Sets, average parts and minifigure share for each year."""
    return [
        _match_stage(start_year, end_year, min_parts, parent_themes),
        {"$group": {
            "_id": "$year",
            "sets": {"$sum": 1},
            "avg_parts": {"$avg": "$num_parts"},
            "with_minifigs": {"$sum": {"$cond": ["$has_minifigs", 1, 0]}},
        }},
        {"$sort": {"_id": 1}},
        {"$project": {
            "_id": 0,
            "year": "$_id",
            "sets": 1,
            "avg_parts": 1,
            "pct_with_minifigs": {"$multiply": [{"$divide": ["$with_minifigs", "$sets"]}, 100]},
        }},
    ]


def build_theme_summary(start_year=1975, end_year=2025, min_parts=0, parent_themes=None,
                        group_by="theme_name", sort_by="sets", min_sets=1, limit=15):
    if group_by not in ("theme_name", "parent_theme"):
        raise ValueError("group_by must be theme_name or parent_theme.")
    if sort_by not in ("sets", "avg_parts", "max_parts", "avg_minifigs"):
        raise ValueError("Unknown sort field.")
    if limit < 1 or min_sets < 1:
        raise ValueError("limit and min_sets must be at least 1.")
    return [
        _match_stage(start_year, end_year, min_parts, parent_themes),
        {"$group": {
            "_id": f"${group_by}",
            "sets": {"$sum": 1},
            "avg_parts": {"$avg": "$num_parts"},
            "max_parts": {"$max": "$num_parts"},
            "avg_minifigs": {"$avg": "$num_minifigs"},
        }},
        {"$match": {"sets": {"$gte": min_sets}}},
        {"$sort": {sort_by: -1, "_id": 1}},
        {"$limit": limit},
        {"$project": {
            "_id": 0,
            "theme": "$_id",
            "sets": 1,
            "avg_parts": 1,
            "max_parts": 1,
            "avg_minifigs": 1,
        }},
    ]


def build_top_themes_per_year(start_year=2015, end_year=2025, top_n=5, group_by="parent_theme"):
    _check_years(start_year, end_year)
    if group_by not in ("theme_name", "parent_theme"):
        raise ValueError("group_by must be theme_name or parent_theme.")
    if top_n < 1:
        raise ValueError("top_n must be at least 1.")
    return [
        {"$match": {"year": {"$gte": start_year, "$lte": end_year}}},
        {"$group": {"_id": {"year": "$year", "theme": f"${group_by}"}, "sets": {"$sum": 1}}},
        {"$sort": {"_id.year": 1, "sets": -1, "_id.theme": 1}},
        {"$group": {
            "_id": "$_id.year",
            "ranked": {"$push": {"theme": "$_id.theme", "sets": "$sets"}},
        }},
        {"$project": {"_id": 0, "year": "$_id", "top": {"$slice": ["$ranked", top_n]}}},
        {"$sort": {"year": 1}},
    ]


def build_piece_buckets():
    return [
        {"$bucket": {
            "groupBy": "$num_parts",
            "boundaries": BUCKET_BOUNDARIES,
            "output": {
                "no_minifigs": {"$sum": {"$cond": ["$has_minifigs", 0, 1]}},
                "has_minifigs": {"$sum": {"$cond": ["$has_minifigs", 1, 0]}},
            },
        }},
    ]

# Pipelines on the themes and minifigs collections

def build_theme_reconciliation():
    return [
        {"$group": {
            "_id": "$theme_name",
            "theme_rows": {"$sum": 1},
            "parents": {"$addToSet": "$parent_theme"},
            "declared_sets": {"$sum": "$total_sets"},
        }},
        {"$lookup": {"from": "sets", "localField": "_id",
                     "foreignField": "theme_name", "as": "matching_sets"}},
        {"$project": {
            "_id": 0,
            "theme_name": "$_id",
            "theme_rows": 1,
            "parents": 1,
            "declared_sets": 1,
            "actual_sets": {"$size": "$matching_sets"},
        }},
        {"$sort": {"theme_rows": -1, "theme_name": 1}},
    ]


def build_minifig_part_counts():
    return [
        {"$group": {"_id": "$num_parts", "figures": {"$sum": 1}}},
        {"$sort": {"_id": 1}},
        {"$project": {"_id": 0, "parts": "$_id", "figures": 1}},
    ]

# Runners

def run(db, collection, pipeline):
    return list(db[collection].aggregate(pipeline, maxTimeMS=30000, allowDiskUse=True))


def _round_fields(rows, digits_by_field):
    for row in rows:
        for field, digits in digits_by_field.items():
            row[field] = round(row[field], digits)
    return rows


def year_summary(db, *args, **kwargs):
    rows = run(db, "sets", build_year_summary(*args, **kwargs))
    return _round_fields(rows, {"avg_parts": 2, "pct_with_minifigs": 1})


def theme_summary(db, *args, **kwargs):
    rows = run(db, "sets", build_theme_summary(*args, **kwargs))
    return _round_fields(rows, {"avg_parts": 2, "avg_minifigs": 2})


def top_themes_per_year(db, *args, **kwargs):
    return run(db, "sets", build_top_themes_per_year(*args, **kwargs))


def piece_buckets(db):
    rows = {row["_id"]: row for row in run(db, "sets", build_piece_buckets())}
    return [
        {"piece_bucket": label,
         "no_minifigs": rows.get(lower, {}).get("no_minifigs", 0),
         "has_minifigs": rows.get(lower, {}).get("has_minifigs", 0)}
        for label, lower in zip(BUCKET_LABELS, BUCKET_BOUNDARIES[:-1])
    ]


def theme_reconciliation(db):
    return run(db, "themes", build_theme_reconciliation())


def minifig_part_counts(db):
    return run(db, "minifigs", build_minifig_part_counts())


def top_minifigs(db, min_parts=0, limit=20):
    """The minifigure designs that appear in the most sets."""
    return list(db.minifigs.find({"num_parts": {"$gte": min_parts}})
                .sort([("total_sets_appeared", DESCENDING), ("_id", ASCENDING)])
                .limit(limit))


def parent_theme_names(db):
    return sorted(db.sets.distinct("parent_theme"))


# Search and the Index Lab

def build_filter(name="", year=None, min_parts=0, theme_name=""):
    query = {}
    if name.strip():
        query["name"] = name.strip()
    if year:
        query["year"] = int(year)
    if min_parts:
        query["num_parts"] = {"$gte": int(min_parts)}
    if theme_name.strip():
        query["theme_name"] = theme_name.strip()
    return query


def stage_names(plan):
    plan = plan.get("queryPlan", plan)
    names = []
    while plan:
        names.append(plan["stage"])
        plan = plan.get("inputStage")
    return names


def explain_summary(report):
    stats = report["executionStats"]
    return {
        "plan": " > ".join(stage_names(report["queryPlanner"]["winningPlan"])),
        "keys_examined": stats["totalKeysExamined"],
        "docs_examined": stats["totalDocsExamined"],
        "returned": stats["nReturned"],
        "millis": stats["executionTimeMillis"],
    }


def search(db, query, limit=20):
    rows = list(db.sets.find(query).limit(limit))
    work = explain_summary(db.sets.find(query).limit(limit).explain())
    return rows, work


def existing_indexes(db):
    present = {index["name"] for index in db.sets.list_indexes()}
    return [name for name in INDEXES if name in present]


def create_index(db, name):
    db.sets.create_index(INDEXES[name], name=name)


def drop_index(db, name):
    if name in existing_indexes(db):
        db.sets.drop_index(name)
