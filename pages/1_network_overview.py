import streamlit as st
import plotly.express as px
import pandas as pd
from datetime import date, timedelta
from data.db import get_conn
from data.queries import get_cms_kpis, get_top_channels, get_cms_daily_trend, get_anchor_videos, get_revenue_pareto, get_channel_rpm

st.set_page_config(page_title="Network Overview", layout="wide")
st.title("Network Overview")

col1, _ = st.columns([3, 1])
with col1:
    preset = st.radio("Range", ["7d", "30d", "90d", "Custom"], horizontal=True)
today = date.today()
if preset == "7d":
    df_from, df_to = str(today - timedelta(7)), str(today)
elif preset == "30d":
    df_from, df_to = str(today - timedelta(30)), str(today)
elif preset == "90d":
    df_from, df_to = str(today - timedelta(90)), str(today)
else:
    c1, c2 = st.columns(2)
    df_from = str(c1.date_input("From", today - timedelta(30)))
    df_to   = str(c2.date_input("To", today))


@st.cache_data(ttl=300, show_spinner=False)
def _kpis(df_from, df_to):
    conn = get_conn()
    return get_cms_kpis(conn, df_from, df_to)

@st.cache_data(ttl=300, show_spinner=False)
def _top(df_from, df_to, metric, limit=10):
    conn = get_conn()
    return get_top_channels(conn, df_from, df_to, metric=metric, limit=limit)

@st.cache_data(ttl=300, show_spinner=False)
def _trend(df_from, df_to):
    conn = get_conn()
    return get_cms_daily_trend(conn, df_from, df_to)

@st.cache_data(ttl=300, show_spinner=False)
def _pareto(df_from, df_to):
    conn = get_conn()
    return get_revenue_pareto(conn, df_from, df_to)

@st.cache_data(ttl=300, show_spinner=False)
def _anchors():
    conn = get_conn()
    return get_anchor_videos(conn)

@st.cache_data(ttl=300, show_spinner=False)
def _rpm_top(df_from, df_to):
    conn = get_conn()
    return get_channel_rpm(conn, df_from, df_to, limit=20, order="DESC")

@st.cache_data(ttl=300, show_spinner=False)
def _rpm_low(df_from, df_to):
    conn = get_conn()
    return get_channel_rpm(conn, df_from, df_to, limit=40, order="ASC")


kpis = _kpis(df_from, df_to)
k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Views",       f"{int(kpis.get('total_views', 0) or 0):,}")
k2.metric("Revenue",     f"${kpis.get('total_revenue', 0) or 0:,.2f}")
k3.metric("Watch Hours", f"{int((kpis.get('total_watch_mins', 0) or 0) // 60):,}")
k4.metric("Impressions", f"{int(kpis.get('total_impressions', 0) or 0):,}")
k5.metric("Subs +",      "—")
k6.metric("Subs -",      "—")

trend = _trend(df_from, df_to)
if trend:
    df_trend = pd.DataFrame(trend)
    fig = px.line(df_trend, x="summary_date", y="total_views", title="Daily Views")
    st.plotly_chart(fig, use_container_width=True)

c1, c2 = st.columns(2)
with c1:
    top_rev = _top(df_from, df_to, "revenue")
    if top_rev:
        fig = px.bar(pd.DataFrame(top_rev), x="revenue", y="channel_name",
                     orientation="h", title="Top 10 by Revenue")
        st.plotly_chart(fig, use_container_width=True)
with c2:
    top_views = _top(df_from, df_to, "views")
    if top_views:
        fig = px.bar(pd.DataFrame(top_views), x="views", y="channel_name",
                     orientation="h", title="Top 10 by Views")
        st.plotly_chart(fig, use_container_width=True)

pareto = _pareto(df_from, df_to)
if pareto:
    df_p = pd.DataFrame(pareto)
    df_p["cumulative_pct"] = df_p["revenue"].cumsum() / df_p["revenue"].sum() * 100
    fig = px.bar(df_p.head(30), x="channel_name", y="revenue",
                 title="Revenue Concentration (Top 30 Channels)")
    st.plotly_chart(fig, use_container_width=True)

st.subheader("RPM by Channel")
rpm_c1, rpm_c2 = st.columns(2)
with rpm_c1:
    st.markdown("**Top 20 — Highest RPM**")
    top_rpm = _rpm_top(df_from, df_to)
    if top_rpm:
        df_rpm = pd.DataFrame(top_rpm)
        df_rpm["rpm"] = df_rpm["rpm"].round(2)
        df_rpm["revenue"] = df_rpm["revenue"].round(2)
        fig = px.bar(df_rpm, x="rpm", y="channel_name", orientation="h",
                     title="Top 20 by RPM", labels={"rpm": "RPM ($)", "channel_name": ""})
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(df_rpm[["channel_name", "rpm", "views", "revenue"]], use_container_width=True)
with rpm_c2:
    st.markdown("**Bottom 40 — Lowest RPM**")
    low_rpm = _rpm_low(df_from, df_to)
    if low_rpm:
        df_low = pd.DataFrame(low_rpm)
        df_low["rpm"] = df_low["rpm"].round(2)
        df_low["revenue"] = df_low["revenue"].round(2)
        fig = px.bar(df_low, x="rpm", y="channel_name", orientation="h",
                     title="Bottom 40 by RPM", labels={"rpm": "RPM ($)", "channel_name": ""},
                     color_discrete_sequence=["#ef553b"])
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(df_low[["channel_name", "rpm", "views", "revenue"]], use_container_width=True)

st.subheader("Anchor Videos")
anchors = _anchors()
if anchors:
    st.dataframe(
        pd.DataFrame(anchors)[["title", "channel_name", "anchor_label", "anchor_type", "views", "revenue"]],
        use_container_width=True,
    )
else:
    st.info("No anchor videos tagged yet. Go to Settings → Anchor Video Manager.")
