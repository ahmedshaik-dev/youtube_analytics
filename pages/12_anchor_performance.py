import streamlit as st
import plotly.express as px
import pandas as pd
from datetime import date, timedelta
from data.db import get_conn

st.set_page_config(page_title="Anchor Performance", layout="wide")
st.title("Anchor Performance")

conn = get_conn()

# Check if any anchors are tagged
total = conn.execute("SELECT COUNT(*) FROM videos WHERE is_anchor=1").fetchone()[0]
if total == 0:
    st.info("No anchor videos tagged yet. Go to Settings → Anchor Video Manager and upload anchor names.")
    conn.close()
    st.stop()

col1, _ = st.columns([3, 1])
with col1:
    preset = st.radio("Range", ["7d", "30d", "90d", "All time"], horizontal=True)

today = date.today()
if preset == "7d":
    df_from, df_to = str(today - timedelta(7)), str(today)
elif preset == "30d":
    df_from, df_to = str(today - timedelta(30)), str(today)
elif preset == "90d":
    df_from, df_to = str(today - timedelta(90)), str(today)
else:
    df_from, df_to = "2000-01-01", str(today)

# ── Per-anchor aggregation ────────────────────────────────────────────────────
rows = conn.execute("""
    SELECT v.anchor_label,
           COUNT(DISTINCT v.video_id)               AS video_count,
           SUM(vm.views)                            AS views,
           SUM(vm.revenue)                          AS revenue,
           SUM(vm.watch_time_mins)                  AS watch_mins,
           AVG(vm.ctr_pct)                          AS avg_ctr,
           AVG(vm.retention_pct)                    AS avg_retention,
           CASE WHEN SUM(vm.views) > 0
                THEN SUM(vm.revenue) / SUM(vm.views) * 1000
                ELSE 0 END                          AS rpm
    FROM videos v
    JOIN video_metrics vm ON vm.video_id = v.video_id
    WHERE v.is_anchor = 1
      AND v.anchor_label IS NOT NULL
      AND vm.date_from >= ? AND vm.date_from <= ?
    GROUP BY v.anchor_label
    ORDER BY revenue DESC
""", (df_from, df_to)).fetchall()

if not rows:
    st.warning("No data for selected range.")
    conn.close()
    st.stop()

df = pd.DataFrame([dict(r) for r in rows])
df["watch_hours"]    = (df["watch_mins"] / 60).round(0).astype(int)
df["revenue"]        = df["revenue"].round(2)
df["rpm"]            = df["rpm"].round(3)
df["avg_ctr"]        = df["avg_ctr"].round(2)
df["avg_retention"]  = df["avg_retention"].round(1)

# ── KPI summary ───────────────────────────────────────────────────────────────
k1, k2, k3, k4 = st.columns(4)
k1.metric("Anchors",       len(df))
k2.metric("Total Views",   f"{int(df['views'].sum()):,}")
k3.metric("Total Revenue", f"${df['revenue'].sum():,.2f}")
k4.metric("Avg RPM",       f"${df['rpm'].mean():.3f}")

st.divider()

# ── Charts ────────────────────────────────────────────────────────────────────
c1, c2 = st.columns(2)

with c1:
    fig = px.bar(df, x="anchor_label", y="views",
                 title="Views by Anchor",
                 labels={"anchor_label": "Anchor", "views": "Views"},
                 color="views", color_continuous_scale="Blues")
    fig.update_layout(xaxis_tickangle=-45, coloraxis_showscale=False)
    st.plotly_chart(fig, use_container_width=True)

with c2:
    fig = px.bar(df, x="anchor_label", y="revenue",
                 title="Revenue by Anchor ($)",
                 labels={"anchor_label": "Anchor", "revenue": "Revenue ($)"},
                 color="revenue", color_continuous_scale="Greens")
    fig.update_layout(xaxis_tickangle=-45, coloraxis_showscale=False)
    st.plotly_chart(fig, use_container_width=True)

c3, c4 = st.columns(2)

with c3:
    fig = px.bar(df, x="anchor_label", y="rpm",
                 title="RPM by Anchor ($/1k views)",
                 labels={"anchor_label": "Anchor", "rpm": "RPM ($)"},
                 color="rpm", color_continuous_scale="Oranges")
    fig.update_layout(xaxis_tickangle=-45, coloraxis_showscale=False)
    st.plotly_chart(fig, use_container_width=True)

with c4:
    fig = px.bar(df, x="anchor_label", y="watch_hours",
                 title="Watch Hours by Anchor",
                 labels={"anchor_label": "Anchor", "watch_hours": "Watch Hours"},
                 color="watch_hours", color_continuous_scale="Purples")
    fig.update_layout(xaxis_tickangle=-45, coloraxis_showscale=False)
    st.plotly_chart(fig, use_container_width=True)

# ── Scatter: Views vs Revenue ─────────────────────────────────────────────────
st.subheader("Views vs Revenue per Anchor")
fig = px.scatter(df, x="views", y="revenue", text="anchor_label",
                 size="video_count", color="rpm",
                 color_continuous_scale="RdYlGn",
                 labels={"views": "Total Views", "revenue": "Revenue ($)", "rpm": "RPM"},
                 title="Views vs Revenue (bubble = video count, color = RPM)")
fig.update_traces(textposition="top center")
st.plotly_chart(fig, use_container_width=True)

# ── Full table ────────────────────────────────────────────────────────────────
st.subheader("Full Anchor Metrics Table")
st.dataframe(
    df[["anchor_label", "video_count", "views", "revenue", "rpm", "watch_hours", "avg_ctr", "avg_retention"]].rename(columns={
        "anchor_label":  "Anchor",
        "video_count":   "Videos",
        "views":         "Views",
        "revenue":       "Revenue ($)",
        "rpm":           "RPM ($)",
        "watch_hours":   "Watch Hours",
        "avg_ctr":       "Avg CTR (%)",
        "avg_retention": "Avg Retention (%)",
    }),
    use_container_width=True
)

conn.close()
