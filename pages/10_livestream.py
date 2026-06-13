import streamlit as st
import plotly.express as px
import pandas as pd
from datetime import date, timedelta
from data.db import get_conn
from data.queries import get_channel_list

st.set_page_config(page_title="Livestream", layout="wide")
st.title("Livestream Analytics")

today = date.today()
c1, c2 = st.columns(2)
df_from = str(c1.date_input("From", today - timedelta(30)))
df_to   = str(c2.date_input("To", today))

conn     = get_conn()
channels = get_channel_list(conn)
names    = ["All"] + [c["channel_name"] for c in channels]
id_map   = {"All": None, **{c["channel_name"]: c["channel_id"] for c in channels}}
selected   = st.selectbox("Channel", names)
channel_id = id_map[selected]

query = """
    SELECT v.video_id, v.title, c.channel_name, v.published_at,
           SUM(vm.views) AS views, SUM(vm.revenue) AS revenue,
           MAX(vm.peak_concurrent_viewers) AS peak_viewers,
           AVG(vm.avg_concurrent_viewers) AS avg_viewers
    FROM videos v
    JOIN video_metrics vm ON vm.video_id=v.video_id
    JOIN channels c ON c.channel_id=v.channel_id
    WHERE v.is_live=1 AND vm.date_from>=? AND vm.date_to<=?
"""
params = [df_from, df_to]
if channel_id:
    query  += " AND v.channel_id=?"
    params.append(channel_id)
query += " GROUP BY v.video_id ORDER BY peak_viewers DESC LIMIT 50"

live_vids = conn.execute(query, params).fetchall()
conn.close()

if live_vids:
    df_l = pd.DataFrame([dict(r) for r in live_vids])
    fig  = px.bar(df_l.head(20), x="title", y="peak_viewers",
                  title="Peak Concurrent Viewers per Livestream")
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(
        df_l[["title", "channel_name", "published_at", "views", "revenue",
              "peak_viewers", "avg_viewers"]],
        use_container_width=True,
    )
else:
    st.info("No livestream data for selected range.")
