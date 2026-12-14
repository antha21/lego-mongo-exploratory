# LEGO Explorer

A Streamlit app that queries 50 years of LEGO data (1975-2025) with **MongoDB aggregation pipelines**.
Built for the Advanced Database course, using techniques from Chapter 14 (indexes and `explain`),
Chapter 16 (Streamlit on MongoDB) and Chapter 17 (aggregation pipelines).

The paper is in [PAPER.md](PAPER.md).

## What it does

| Tab | Question it answers | MongoDB feature |
|---|---|---|
| Trends | How did sets per year, pieces per set and minifigure share change? | `$match`, `$group`, `$project`, `$bucket` |
| Themes | Which themes are biggest? Top themes in each year? | `$group`, `$sort`, `$limit`, `$push` + `$slice` (the pipeline version of a SQL window function) |
| Minifigures | Which figures appear in the most sets? | `find`, `sort`, `$group` |
| Search & Index Lab | What work does MongoDB do for a search, with and without an index? | `explain("executionStats")`, `create_index`, `drop_index` |
| Data check | Can sets be joined to themes by name? | `$lookup`, `$addToSet` |

Every chart has a **Pipeline sent to MongoDB** expander that shows the exact pipeline behind it.

## Run it

You need Python 3.10+ and a MongoDB server.

1. **Start MongoDB.** In a GitHub Codespace, follow the course's Chapter 16 steps
   (`install.sh`, then `python server.py start`, then create your account). Atlas also works.
2. **Install and configure.**

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate          # Windows: .venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   export MONGODB_URI="mongodb://..."  # your connection string; never commit it
   ```

   `MONGODB_URI` defaults to `mongodb://localhost:27017`. `MONGODB_DATABASE` defaults to `lego`.
3. **Load the data** (replaces the `sets`, `themes` and `minifigs` collections in the `lego` database, so use a disposable database):

   ```bash
   python load_data.py
   ```

   Expected: 18,540 sets, 464 themes, 15,790 minifigs.
4. **Start the app** and open port 8501:

   ```bash
   python -m streamlit run app.py
   ```

## Test it

```bash
python -m pip install -r requirements-test.txt
python -m pytest tests
```

The tests use `mongomock` (an in-memory stand-in), so they need no server. They check the pipelines against
the numbers in the course's `lego_summary` workbook (`tests/expected/`), which was computed separately.
`mongomock` has no `explain` and does not model index speed, so the **Search & Index Lab** and the
`$lookup` timing must be tried by hand against a real server.

## Files

```
app.py          Streamlit pages
queries.py      Pipeline builders (pure functions) and query helpers
database.py     Connection and CSV loading
load_data.py    Command-line loader
data/           The three CSV files
tests/          pytest suite and expected numbers from lego_summary.xlsx
```

## Data

The CSV files are `lego_sets_1975_2025.csv`, `lego_themes_1975_2025.csv` and `lego_minifigures_1975_2025.csv`.
Image links point to `cdn.rebrickable.com`, so the data appears to come from Rebrickable.
**Confirm the original source and its license before publishing this repo, and credit it here.**
This project is unofficial and not affiliated with the LEGO Group.

Data notes found while building this: theme names are not unique (400 names across 464 theme rows),
the sets file has no theme id, and the minifigure file has no set numbers, so figures cannot be joined to sets.
Use the CSV files, not Excel copies: Excel turned 6,199 set numbers like `9-1` into dates.
