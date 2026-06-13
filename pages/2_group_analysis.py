import streamlit as st
import plotly.express as px
import pandas as pd
from datetime import date, timedelta
from data.db import get_conn
from data.queries import get_group_comparison, get_video_list

st.set_page_config(page_title="Group Analysis", layout="wide")
st.title("Group Analysis")

today = date.today()
c1, c2 = st.columns(2)
df_from = str(c1.date_input("From", today - timedelta(30)))
df_to   = str(c2.date_input("To", today))

conn = get_conn()
groups = get_group_comparison(conn, df_from, df_to)

if groups:
    df_g = pd.DataFrame(groups)
    c1, c2 = st.columns(2)
    with c1:
        fig = px.bar(df_g, x="group_name", y="revenue", title="Revenue by Group")
        st.plotly_chart(fig, use_container_width=True)
    with c2:
        fig = px.bar(df_g, x="group_name", y="views", title="Views by Group")
        st.plotly_chart(fig, use_container_width=True)
    st.subheader("Group Metrics")
    st.dataframe(df_g, use_container_width=True)
else:
    st.info("No group data. Assign channels to groups in Settings.")
conn.close()
