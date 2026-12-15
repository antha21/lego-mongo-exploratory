# LEGO Explorer

## Project Overview
This project queries 50 years of LEGO catalog history (1975–2025) by pushing analytical workloads that is directly onto a cloud-hosted **MongoDB Atlas** database through server side aggregation pipelines as well as empirically measuring how B-tree secondary indexes have impact query execution.

The dataset is organized into three MongoDB collections loaded in 5,000-document unordered batches:
- **`sets`:** 18,540 historical LEGO sets with release years, piece counts, minifigure counts, and theme names.
- **`themes`:** 464 theme and sub-theme records mapping product lines across eras.
- **`minifigs`:** 15,790 distinct minifigure designs across the 50-year catalog.

## Interactive Web Application
This repository contains a five-tab **Streamlit** web application that helps to connect directly to the MongoDB Atlas. In this case, users can now filter the historical trends by year range, minimum piece count, and parent theme from the sidebar, inspect the precise aggregation pipeline JSON right beneath every chart, and also to be able to create or drop indexes live to be able to observe execution plan changes in real time.

**[GitHub Repository](https://github.com/antha21/lego-mongo-exploratory)**

### The Architectural & Analytical Framework
Here, the codebase tends to separate the database logic, aggregation queries, UI rendering, and automated testing into four layers:
1. **Connection & Bulk Ingestion (`database.py`, `load_data.py`):** This helps to work the `PyMongo` client connection via environment variables and bulk-loads the Kaggle CSV files into MongoDB Atlas without secondary indexes so that the baseline scan performance can be measured first.
2. **Aggregation Pipeline Builders (`queries.py`):** This expresses six read-only analytical queries as pure Python functions by precisely using `$match`, `$group`, `$project`, `$bucket`, `$push` + `$slice`, and `$lookup` stages.
3. **Interactive Dashboard (`app.py`):** This is what helps to render the Streamlit interface, interactive charts, live index controls, and expandable **Pipeline sent to MongoDB** JSON viewers.
4. **Offline Verification (`tests/`):** This runs an automated `pytest` suite all against `mongomock` to help evaluate pipeline outputs against precomputed reference figures in `tests/expected/`.

### Dashboard Views & MongoDB Techniques
- **Trends:** This tracks annual set releases, average piece counts, and minifigure inclusion rates across 1975–2025 using `$match`, `$group`, `$project`, and a six-tier `$bucket` histogram.
- **Themes:** This ranks the largest overall themes and identifies top themes per year using `$group`, `$sort`, `$limit`, and `$push` + `$slice` (the pipeline equivalent of a SQL window function).
- **Minifigures:** This queries the most recurring minifigure designs using `find`, `sort`, and `$group` aggregations.
- **Search & Index Lab:** This runs exact-name set searches (`Death Star`) with `.explain("executionStats")` before and after creating `idx_sets_name` to compare `COLLSCAN` against `IXSCAN` metrics.
- **Data Check:** This executes a cross-collection `$lookup` reconciliation joining all 400 distinct theme names between `themes` and `sets` with and without `idx_sets_theme_name`.

## How to Run & Test

### 1. Environment Setup
You would need to clone the repository, activate a virtual environment, and then install the project dependencies (Python 3.10+):

```bash
git clone [https://github.com/antha21/lego-mongo-exploratory.git](https://github.com/antha21/lego-mongo-exploratory.git)
cd lego-mongo-exploratory

python -m venv .venv
# Windows Command Prompt:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

python -m pip install -r requirements.txt
```

### 2. Configure Database & Load Collections
Set your MongoDB Atlas (or local MongoDB) connection string via `MONGODB_URI` so credentials remain outside source control, then run the loader once:

```bash
# Windows Command Prompt:
set "MONGODB_URI=mongodb+srv://<user>:<password>@<cluster>.mongodb.net/"
# macOS / Linux:
export MONGODB_URI="mongodb+srv://<user>:<password>@<cluster>.mongodb.net/"

python load_data.py
```

*(Defaults to `mongodb://localhost:27017` and database `lego` if unset. Expected load counts: 18,540 sets, 464 themes, and 15,790 minifigs.)*

### 3. Launch the Streamlit App
```bash
python -m streamlit run app.py
```
Open `http://localhost:8501` in your browser.

### 4. Run Automated Tests
```bash
python -m pip install -r requirements-test.txt
python -m pytest tests
```

## Repository Structure
```text
app.py                  
queries.py              
database.py             
load_data.py            
requirements.txt        
requirements-test.txt   
data/                   The 3 CSV datasets (sets, themes, minifigures)
tests/                  The automated pytest suite and expected reference outputs
```

## Data Source & Notes
- **Dataset Source:** Sourced from Kaggle (*LEGO Sets, Themes & Minifigures*) which can be found on (https://www.kaggle.com/datasets/abdurrahmanhakanacar/lego-sets-themes-and-minifigures-1975-2025), covering catalog records from 1975 through 2025 (`lego_sets_1975_2025.csv`, `lego_themes_1975_2025.csv`, and `lego_minifigures_1975_2025.csv`). Note: this project is an independent academic tool and it is not affiliated with the LEGO Group.
