import csv
import os
from pathlib import Path

from pymongo import MongoClient

DATA_DIR = Path(__file__).resolve().parent / "data"
BATCH_SIZE = 5000


def get_database():
    """Connecting to MongoDB and returning the database. This raises if it is unreachable."""
    uri = os.environ.get("MONGODB_URI", "mongodb://localhost:27017")
    client = MongoClient(uri, serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    return client[os.environ.get("MONGODB_DATABASE", "lego")]


def read_sets(path):
    """Provide one document per LEGO set. Here the set number becomes the _id."""
    with open(path, newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            yield {
                "_id": row["set_num"],
                "name": row["name"],
                "year": int(row["year"]),
                "theme_name": row["theme_name"],
                "parent_theme": row["parent_theme"],
                "num_parts": int(row["num_parts"]),
                "num_minifigs": int(row["num_minifigs"]),
                "num_unique_colors": int(row["num_unique_colors"]),
                "has_minifigs": row["has_minifigs"] == "True",
                "img_url": row["img_url"],
            }


def read_themes(path):
    """Provide one document per theme row. Theme names are NOT unique."""
    with open(path, newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            yield {
                "_id": int(row["id"]),
                "theme_name": row["theme_name"],
                "parent_theme": row["parent_theme"],
                "total_sets": int(row["total_sets"]),
            }


def read_minifigs(path):
    """Provide one document per minifigure design."""
    with open(path, newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            yield {
                "_id": row["fig_num"],
                "name": row["name"],
                "num_parts": int(row["num_parts"]),
                "img_url": row["img_url"],
                "total_sets_appeared": int(row["total_sets_appeared"]),
            }


def _insert_in_batches(collection, documents):
    batch, total = [], 0
    for document in documents:
        batch.append(document)
        if len(batch) == BATCH_SIZE:
            collection.insert_many(batch, ordered=False)
            total += len(batch)
            batch = []
    if batch:
        collection.insert_many(batch, ordered=False)
        total += len(batch)
    return total


def load_all(db, data_dir=DATA_DIR):
    """Replace the sets, themes and minifigs collections. Returns the counts.

    In this case, only these collections are ended up dropped and no secondary indexes are
    created here, so in this case the index lab in the app will start from a plain collection.
    """
    data_dir = Path(data_dir)
    plan = {
        "sets": read_sets(data_dir / "lego_sets_1975_2025.csv"),
        "themes": read_themes(data_dir / "lego_themes_1975_2025.csv"),
        "minifigs": read_minifigs(data_dir / "lego_minifigures_1975_2025.csv"),
    }
    counts = {}
    for name, documents in plan.items():
        db[name].drop()
        counts[name] = _insert_in_batches(db[name], documents)
    return counts
