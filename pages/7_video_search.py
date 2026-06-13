import streamlit as st
import pandas as pd
from data.db import get_conn
from data.queries import search_videos_fts

st.set_page_config(page_title="Video Search", layout="wide")
st.title("Video Search")

query = st.text_input("Search titles", placeholder="e.g. cricket highlights")
conn  = get_conn()

if query:
    results = search_videos_fts(conn, query, limit=200)
    if results:
        df = pd.DataFrame(results)
        st.write(f"{len(df)} results")
        clicked = st.dataframe(
            df[["title", "channel_name", "published_at", "is_promotional", "is_anchor", "anchor_score"]],
            use_container_width=True,
            selection_mode="single-row",
            on_select="rerun",
        )
        if clicked and clicked.selection.rows:
            vid = df.iloc[clicked.selection.rows[0]]["video_id"]
            st.query_params["video_id"] = vid
            st.switch_page("pages/8_video_detail.py")
    else:
        st.info("No results found.")
conn.close()
