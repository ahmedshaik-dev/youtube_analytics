import streamlit as st
import pandas as pd
from data.db import get_conn
from data.queries import get_channel_health

st.set_page_config(page_title="Network Health", layout="wide")
st.title("Network Health Monitor")

conn = get_conn()
health = get_channel_health(conn)
conn.close()


def _status(row):
    cur_ctr  = row["ctr_7d"]  or 0
    prev_ctr = row["ctr_prev_7d"] or 0
    cur_rev  = row["rev_7d"]  or 0
    prev_rev = row["rev_prev_7d"] or 0
    # Only flag drop if there is a valid prior period to compare against
    if prev_ctr > 0 and cur_ctr < prev_ctr * 0.8:
        return "🔴"
    if prev_rev > 0 and cur_rev < prev_rev * 0.85:
        return "🔴"
    if prev_ctr > 0 and cur_ctr < prev_ctr * 0.95:
        return "🟡"
    return "🟢"


if health:
    df = pd.DataFrame(health)
    df["status"] = df.apply(_status, axis=1)
    df["ctr_7d"] = df["ctr_7d"].fillna(0).round(3)
    df["rev_7d"] = df["rev_7d"].fillna(0).round(2)

    red_count = (df["status"] == "🔴").sum()
    if red_count:
        st.error(f"🔴 {red_count} channels need attention")

    st.dataframe(
        df[["status", "channel_name", "ctr_7d", "rev_7d", "last_upload_date"]]
        .sort_values("status"),
        use_container_width=True,
    )
else:
    st.info("No health data yet. Run a sync first.")
