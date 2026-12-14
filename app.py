import time

import pandas as pd
import streamlit as st

import database
import queries

st.set_page_config(page_title="LEGO Explorer", layout="wide")
st.title("LEGO Explorer")
st.caption("Fifty years of LEGO sets (1975-2025), summarized by MongoDB aggregation pipelines.")


@st.cache_resource
def get_db():
    return database.get_database()


try:
    db = get_db()
    if db.sets.count_documents({}, limit=1) == 0:
        raise RuntimeError("The sets collection is empty. Run: python load_data.py")
except Exception as error:
    st.error(f"Cannot use MongoDB: {error}")
    st.stop()


def show_pipeline(pipeline):
    """Show the exact pipeline MongoDB ran, so the chart can be checked."""
    with st.expander("Pipeline sent to MongoDB"):
        st.json(pipeline, expanded=False)


# Filters shared by the Trends and Themes tabs
with st.sidebar:
    st.header("Filters")
    start_year, end_year = st.slider("Years", 1975, 2025, (1975, 2025))
    min_parts = st.number_input("Minimum pieces per set", min_value=0, value=0, step=50)
    parents = st.multiselect("Only these parent themes (empty = all)",
                             queries.parent_theme_names(db))

trends, themes, minifigs, lab, check = st.tabs(
    ["Trends", "Themes", "Minifigures", "Search & Index Lab", "Data check"])

# The Trends
with trends:
    pipeline = queries.build_year_summary(start_year, end_year, min_parts, parents)
    rows = queries.year_summary(db, start_year, end_year, min_parts, parents)
    if not rows:
        st.info("No sets match these filters.")
    else:
        frame = pd.DataFrame(rows).set_index("year")
        left, right = st.columns(2)
        left.subheader("Sets released per year")
        left.bar_chart(frame["sets"])
        right.subheader("Average pieces per set")
        right.line_chart(frame["avg_parts"])
        st.subheader("Share of sets that include minifigures (%)")
        st.line_chart(frame["pct_with_minifigs"])
        show_pipeline(pipeline)
        st.dataframe(frame, width="stretch")

    st.subheader("Set size and minifigures")
    buckets = pd.DataFrame(queries.piece_buckets(db)).set_index("piece_bucket")
    share = buckets["has_minifigs"] / (buckets["has_minifigs"] + buckets["no_minifigs"]) * 100
    st.caption(f"All years. The share of sets with minifigures is highest in the "
               f"{share.idxmax()}-piece bucket ({share.max():.0f}%) and lowest in the "
               f"{share.idxmin()}-piece bucket ({share.min():.0f}%).")
    st.bar_chart(buckets)
    show_pipeline(queries.build_piece_buckets())

# The Themes
with themes:
    c1, c2, c3, c4 = st.columns(4)
    group_by = c1.radio("Group by", ["theme_name", "parent_theme"],
                        format_func=lambda v: "Theme" if v == "theme_name" else "Parent theme")
    sort_by = c2.selectbox("Rank by", ["sets", "avg_parts", "max_parts", "avg_minifigs"])
    min_sets = c3.number_input("Minimum sets in a theme", min_value=1, value=10)
    limit = c4.slider("How many", 5, 40, 15)
    pipeline = queries.build_theme_summary(start_year, end_year, min_parts, parents,
                                           group_by, sort_by, int(min_sets), limit)
    rows = queries.theme_summary(db, start_year, end_year, min_parts, parents,
                                 group_by, sort_by, int(min_sets), limit)
    if rows:
        frame = pd.DataFrame(rows).set_index("theme")
        st.bar_chart(frame.reset_index(), x="theme", y=sort_by, horizontal=True,
                     sort=f"-{sort_by}")
        show_pipeline(pipeline)
        st.dataframe(frame, width="stretch")
    else:
        st.info("No themes match these filters. Try lowering the minimum sets.")

    st.subheader("Top themes in each year")
    st.caption("Ranked by sets released, using the group / sort / $push / $slice pattern "
               "(MongoDB's version of a SQL window function).")
    top_n = st.slider("Themes per year", 1, 10, 5)
    ranking = queries.top_themes_per_year(db, start_year, end_year, top_n)
    table = [{"Year": row["year"],
              **{f"#{i}": f"{t['theme']} ({t['sets']})" for i, t in enumerate(row["top"], 1)}}
             for row in ranking]
    st.dataframe(pd.DataFrame(table), hide_index=True, width="stretch")
    show_pipeline(queries.build_top_themes_per_year(start_year, end_year, top_n))

# The Minifigures
with minifigs:
    st.caption("The minifigure data lists each design and how many sets it appears in. "
               "It has no set numbers, so it cannot be joined to individual sets.")
    c1, c2 = st.columns(2)
    fig_min = c1.number_input("Minimum parts in a figure", min_value=0, value=0)
    fig_limit = c2.slider("How many figures", 5, 50, 20)
    figures = queries.top_minifigs(db, int(fig_min), fig_limit)
    st.subheader("Figures that appear in the most sets")
    st.dataframe(
        pd.DataFrame([{"Image": f["img_url"], "Name": f["name"], "Parts": f["num_parts"],
                       "Sets": f["total_sets_appeared"]} for f in figures]),
        hide_index=True, width="stretch",
        column_config={"Image": st.column_config.ImageColumn("Image")})
    st.subheader("How many parts make up a figure?")
    parts = pd.DataFrame(queries.minifig_part_counts(db)).set_index("parts")
    st.bar_chart(parts)
    show_pipeline(queries.build_minifig_part_counts())

# The Lab
with lab:
    st.write("Search the sets, then see the work MongoDB did. Create an index and search again: "
             "the plan should change from a full collection scan to an index scan.")
    present = queries.existing_indexes(db)
    for name in queries.INDEXES:
        keys = ", ".join(f"{field} ({'asc' if d == 1 else 'desc'})" for field, d in queries.INDEXES[name])
        a, b = st.columns([4, 1])
        a.write(f"**{name}** on {keys}: {'exists' if name in present else 'not created'}")
        if name in present:
            if b.button("Drop", key=f"drop_{name}"):
                queries.drop_index(db, name)
                st.rerun()
        elif b.button("Create", key=f"create_{name}"):
            with st.spinner("Building the index"):
                queries.create_index(db, name)
            st.rerun()

    with st.form("search"):
        c1, c2, c3, c4 = st.columns(4)
        name = c1.text_input("Exact set name", placeholder="Death Star")
        year = c2.number_input("Year (0 = any)", min_value=0, max_value=2100, value=0)
        pieces = c3.number_input("Minimum pieces", min_value=0, value=0)
        theme = c4.text_input("Exact theme name", placeholder="Star Wars")
        submitted = st.form_submit_button("Search")
    if submitted:
        query = queries.build_filter(name, year, pieces, theme)
        if not query:
            st.info("Enter at least one condition.")
        else:
            try:
                rows, work = queries.search(db, query)
            except Exception as error:
                st.error(f"The search could not run: {error}")
            else:
                st.subheader("The work MongoDB did")
                a, b, c, d = st.columns(4)
                a.metric("Plan", work["plan"])
                b.metric("Documents examined", f"{work['docs_examined']:,}")
                c.metric("Returned", f"{work['returned']:,}")
                d.metric("Server time (ms)", work["millis"])
                st.json(query, expanded=False)
                st.subheader("Results (first 20)")
                st.dataframe(
                    pd.DataFrame([{"Image": r["img_url"], "Set": r["_id"], "Name": r["name"],
                                   "Year": r["year"], "Theme": r["theme_name"],
                                   "Pieces": r["num_parts"]} for r in rows]),
                    hide_index=True, width="stretch",
                    column_config={"Image": st.column_config.ImageColumn("Image")})

# Data check
with check:
    st.write("The sets data names each set's theme but gives no theme id, and theme names repeat. "
             "This check joins the theme rows to the sets by name with `$lookup` and compares totals.")
    st.caption("This is the slowest query in the app, so it runs only when you ask. "
               "Create the idx_sets_theme_name index in the Index Lab first and compare the time.")
    if st.button("Run the check"):
        started = time.perf_counter()
        rows = queries.theme_reconciliation(db)
        st.session_state["reconciliation"] = (rows, time.perf_counter() - started)
    if "reconciliation" in st.session_state:
        rows, seconds = st.session_state["reconciliation"]
        rec = pd.DataFrame(rows)
        rec["parents"] = rec["parents"].apply(lambda names: ", ".join(sorted(names)))
        rec["matches"] = rec["declared_sets"] == rec["actual_sets"]
        a, b = st.columns(2)
        a.metric("Theme names whose totals reconcile", f"{int(rec['matches'].sum())} of {len(rec)}")
        b.metric("Time to run", f"{seconds:.2f} s")
        st.subheader("Names used by more than one theme row")
        st.dataframe(rec[rec["theme_rows"] > 1], hide_index=True, width="stretch")
    show_pipeline(queries.build_theme_reconciliation())
