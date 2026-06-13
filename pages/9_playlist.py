import streamlit as st
import plotly.express as px
import pandas as pd
from datetime import date, timedelta
from data.db import get_conn
from data.queries import get_channel_list, get_playlist_metrics

st.set_page_config(page_title="Playlist Performance", layout="wide")
st.title("Playlist Performance")

today = date.today()
c1, c2 = st.columns(2)
df_from = str(c1.date_input("From", today - timedelta(30)))
df_to   = str(c2.date_input("To", today))

conn     = get_conn()
channels = get_channel_list(conn)
names    = ["All"] + [c["channel_name"] for c in channels]
id_map   = {"All": None, **{c["channel_name"]: c["channel_id"] for c in channels}}
selected = st.selectbox("Channel", names)
channel_id = id_map[selected]

playlists = get_playlist_metrics(conn, channel_id, df_from, df_to)
conn.close()

if playlists:
    df_p = pd.DataFrame(playlists)
    fig  = px.bar(df_p.head(20), x="views", y="playlist_id",
                  orientation="h", title="Top Playlists by Views")
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(df_p, use_container_width=True)
else:
    st.info("No playlist data. Create playlist job in Settings and run sync.")
