import streamlit as st
import plotly.express as px
import pandas as pd
from datetime import date, timedelta
from data.db import get_conn
from data.queries import get_content_matrix

st.set_page_config(page_title="Content Intelligence", layout="wide")
st.title("Content Intelligence")

today = date.today()
c1, c2 = st.columns(2)
df_from = str(c1.date_input("From", today - timedelta(30)))
df_to   = str(c2.date_input("To", today))

conn = get_conn()
matrix = get_content_matrix(conn, df_from, df_to)
conn.close()

if matrix:
    df_m = pd.DataFrame(matrix)
    df_m["title"] = df_m["title"].fillna(df_m["video_id"])
    df_m["channel_name"] = df_m["channel_name"].fillna(df_m["channel_id"] if "channel_id" in df_m.columns else "Unknown")
    df_m["quadrant"] = df_m.apply(lambda r:
        "Hero"         if r["ctr"] >= 4 and r["avd"] >= 40 else
        "Hidden Gem"   if r["ctr"] < 4  and r["avd"] >= 40 else
        "Clickbait"    if r["ctr"] >= 4 and r["avd"] < 40  else
        "Underperformer", axis=1)

    fig = px.scatter(df_m, x="ctr", y="avd", color="quadrant", size="views",
                     hover_name="title", hover_data=["channel_name", "revenue"],
                     title="CTR vs Avg View Duration — Performance Matrix",
                     labels={"ctr": "CTR %", "avd": "Avg View Duration %"})
    fig.add_vline(x=4,  line_dash="dash", line_color="gray")
    fig.add_hline(y=40, line_dash="dash", line_color="gray")
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(
        df_m[["title", "channel_name", "ctr", "avd", "views", "revenue", "quadrant"]]
        .sort_values("views", ascending=False),
        use_container_width=True,
    )
else:
    st.info("No data for selected range.")
