import streamlit as st
import plotly.express as px
import pandas as pd
from datetime import date, timedelta
from data.db import get_conn
from data.queries import get_cms_kpis, get_top_channels, get_revenue_pareto

st.set_page_config(page_title="Revenue Intelligence", layout="wide")
st.title("Revenue Intelligence")

today = date.today()
c1, c2 = st.columns(2)
df_from = str(c1.date_input("From", today - timedelta(30)))
df_to   = str(c2.date_input("To", today))

conn = get_conn()
kpis       = get_cms_kpis(conn, df_from, df_to)
rev        = kpis.get("total_revenue") or 0
views      = kpis.get("total_views") or 1
mon_plays  = kpis.get("total_monetized_playbacks") or 0

# YouTube RPM = revenue / total_views * 1000 (not monetized_playbacks)
rpm_val  = rev / views * 1000
rpm_note = "revenue per 1,000 total views (YouTube Studio definition)"

k1, k2, k3 = st.columns(3)
k1.metric("Total Revenue", f"${rev:,.2f}")
k2.metric("RPM", f"${rpm_val:.2f}", help=rpm_note)
k3.metric("Monetized Playbacks", f"{int(mon_plays):,}" if mon_plays else "—")

pareto = get_revenue_pareto(conn, df_from, df_to)
if pareto:
    df_p = pd.DataFrame(pareto)
    df_p["pct_of_total"]    = df_p["revenue"] / df_p["revenue"].sum() * 100
    df_p["cumulative_pct"]  = df_p["pct_of_total"].cumsum()
    top20_count    = int(len(df_p) * 0.2) or 1
    top20_rev_pct  = df_p.head(top20_count)["pct_of_total"].sum()
    st.info(f"Top 20% of channels ({top20_count}) generate {top20_rev_pct:.1f}% of revenue")
    fig = px.bar(df_p.head(30), x="channel_name", y="revenue",
                 title="Revenue by Channel (Top 30)")
    st.plotly_chart(fig, use_container_width=True)
conn.close()
