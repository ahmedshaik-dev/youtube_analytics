import streamlit as st
import json, io
import pandas as pd
from pathlib import Path
from data.db import get_conn
from data.sync import run_sync

st.set_page_config(page_title="Settings", layout="wide")
st.title("Sync & Settings")

conn = get_conn()

# ── Sync Status ──────────────────────────────────────────────────────────────
st.subheader("Sync Status")
last = conn.execute(
    "SELECT synced_at, rows_loaded FROM sync_log WHERE status='success' ORDER BY id DESC LIMIT 1"
).fetchone()
st.write(f"Last sync: {last[0] if last else 'Never'}" + (f" ({last[1]:,} rows)" if last else ""))

if st.button("▶ Run Manual Sync Now"):
    bar = st.progress(0, text="Starting...")
    def _cb(msg, pct):
        bar.progress(min(pct, 100), text=msg)
    result = run_sync(progress_cb=_cb)
    st.success(f"Done — {result['rows_loaded']:,} rows loaded")
    st.rerun()

st.subheader("Sync Log (last 30)")
log_rows = conn.execute(
    "SELECT synced_at, sync_type, rows_loaded, status, error_msg FROM sync_log ORDER BY id DESC LIMIT 30"
).fetchall()
st.dataframe(pd.DataFrame([dict(r) for r in log_rows]), use_container_width=True)

# ── Promo Keywords ────────────────────────────────────────────────────────────
st.subheader("Promo Keywords")
kw_path  = Path(__file__).parent.parent / "config" / "promo_keywords.json"
keywords = json.loads(kw_path.read_text())
new_kw   = st.text_area("Keywords (one per line)", "\n".join(keywords))
if st.button("Save Keywords"):
    updated = [k.strip() for k in new_kw.splitlines() if k.strip()]
    kw_path.write_text(json.dumps(updated, indent=2))
    st.success("Saved.")

# ── Channel Group Manager ─────────────────────────────────────────────────────
st.subheader("Channel Group Manager")
groups      = conn.execute("SELECT group_id, group_name FROM channel_groups ORDER BY group_name").fetchall()
group_names = ["(none)"] + [g[1] for g in groups]
group_id_map = {"(none)": None, **{g[1]: g[0] for g in groups}}

new_group = st.text_input("New group name")
if st.button("Add Group") and new_group:
    conn.execute("INSERT OR IGNORE INTO channel_groups (group_name) VALUES (?)", (new_group,))
    conn.commit()
    st.rerun()

uploaded = st.file_uploader("Import channel_id,category CSV", type="csv")
if uploaded:
    df_csv = pd.read_csv(io.StringIO(uploaded.read().decode("utf-8")))
    for _, row in df_csv.iterrows():
        if str(row.get("category", "")).strip() not in group_id_map:
            conn.execute("INSERT OR IGNORE INTO channel_groups (group_name) VALUES (?)",
                         (str(row["category"]).strip(),))
    conn.commit()
    groups       = conn.execute("SELECT group_id, group_name FROM channel_groups").fetchall()
    group_id_map = {"(none)": None, **{g[1]: g[0] for g in groups}}
    for _, row in df_csv.iterrows():
        gid = group_id_map.get(str(row.get("category", "")).strip())
        conn.execute("UPDATE channels SET group_id=? WHERE channel_id=?",
                     (gid, str(row["channel_id"])))
    conn.commit()
    st.success(f"Imported {len(df_csv)} channel assignments.")

# ── Channel Name Manager ──────────────────────────────────────────────────────
st.subheader("Channel Name Manager")

all_channels = conn.execute(
    "SELECT channel_id, COALESCE(channel_name, '') AS channel_name FROM channels ORDER BY channel_name"
).fetchall()
df_ch = pd.DataFrame([{"channel_id": r[0], "channel_name": r[1]} for r in all_channels])

st.caption(f"{len(df_ch)} channels — edit names inline, then click Save.")
edited = st.data_editor(
    df_ch,
    use_container_width=True,
    num_rows="fixed",
    disabled=["channel_id"],
    column_config={
        "channel_id":   st.column_config.TextColumn("Channel ID", width="medium"),
        "channel_name": st.column_config.TextColumn("Display Name", width="large"),
    },
    key="ch_name_editor",
)
if st.button("💾 Save Channel Names"):
    for _, row in edited.iterrows():
        conn.execute(
            "UPDATE channels SET channel_name=? WHERE channel_id=?",
            (row["channel_name"].strip() or None, row["channel_id"]),
        )
    conn.commit()
    st.success("Channel names saved.")
    st.rerun()

st.markdown("**Add New Channel**")
with st.form("add_channel_form"):
    new_ch_id   = st.text_input("Channel ID (e.g. UCxxxxxxxx)")
    new_ch_name = st.text_input("Display Name")
    if st.form_submit_button("Add Channel"):
        if new_ch_id.strip():
            conn.execute(
                "INSERT INTO channels (channel_id, channel_name) VALUES (?, ?) "
                "ON CONFLICT(channel_id) DO UPDATE SET channel_name=excluded.channel_name",
                (new_ch_id.strip(), new_ch_name.strip() or None),
            )
            conn.commit()
            st.success(f"Added / updated: {new_ch_id.strip()}")
            st.rerun()
        else:
            st.error("Channel ID is required.")

# ── Anchor Video Manager ──────────────────────────────────────────────────────
st.subheader("Anchor Video Manager")
anchors = conn.execute("""
    SELECT v.video_id, v.title, COALESCE(c.channel_name, c.channel_id) AS channel_name, v.anchor_label
    FROM videos v JOIN channels c ON c.channel_id=v.channel_id WHERE v.is_anchor=1
""").fetchall()
st.write(f"{len(anchors)} anchor videos tagged")
if anchors:
    df_anchors = pd.DataFrame([dict(r) for r in anchors])
    st.dataframe(df_anchors[["title","channel_name","anchor_label","video_id"]], use_container_width=True)

# Import from Excel/CSV by anchor name
st.markdown("**Import anchors from Excel/CSV**")
st.caption("One column with anchor person names (e.g. 'Nirupama'). Searches 6 title formats per name.")

def _anchor_variants(name: str) -> list:
    """Generate 6 SumanTV title format variants for an anchor name."""
    return [
        f"SumanTV {name}",
        f"{name}",
        f"Sumantv anchor {name}",
        f"Suman TV {name}",
        f"SumanTV anchor {name}",
        f"Suman tv anchor {name}",
    ]

anchor_file = st.file_uploader("Upload anchor list (.xlsx or .csv)", type=["xlsx","csv"], key="anchor_upload")

if anchor_file:
    import openpyxl, re

    anchor_names = []  # list of anchor person names

    if anchor_file.name.endswith(".xlsx"):
        wb = openpyxl.load_workbook(anchor_file)
        for sheet in wb.sheetnames:
            ws = wb[sheet]
            rows = list(ws.iter_rows(values_only=True))
            if not rows:
                continue
            headers = [str(h).lower().strip() if h else "" for h in rows[0]]
            name_col = next((i for i, h in enumerate(headers) if "name" in h or "anchor" in h or "title" in h), 0)
            for row in rows[1:]:
                val = row[name_col] if row else None
                if val:
                    anchor_names.append(str(val).strip())
    else:
        df_up = pd.read_csv(anchor_file)
        col = next((c for c in df_up.columns if "name" in c.lower() or "anchor" in c.lower()), df_up.columns[0])
        anchor_names = [str(v).strip() for v in df_up[col].dropna()]

    # Deduplicate
    anchor_names = list(dict.fromkeys(anchor_names))

    if anchor_names:
        st.caption(f"Loaded {len(anchor_names)} anchor names. Generating 6 format variants each.")

        matched, unmatched = [], []
        seen_video_ids = set()

        for anchor_name in anchor_names:
            variants = _anchor_variants(anchor_name)
            found_any = False
            for variant in variants:
                # LIKE for broad candidate fetch, then word-boundary check in Python
                # so "Jaya" does NOT match inside "Vijaya" or "JAYANTHI"
                candidates = conn.execute(
                    "SELECT v.video_id, v.title, COALESCE(c.channel_name,c.channel_id) AS channel_name "
                    "FROM videos v JOIN channels c ON c.channel_id=v.channel_id "
                    "WHERE LOWER(v.title) LIKE LOWER(?)",
                    (f"%{variant}%",)
                ).fetchall()
                wb_pattern = re.compile(r'\b' + re.escape(variant) + r'\b', re.IGNORECASE)
                for row in candidates:
                    if wb_pattern.search(row[1]) and row[0] not in seen_video_ids:
                        seen_video_ids.add(row[0])
                        matched.append({"video_id": row[0], "title": row[1],
                                        "channel_name": row[2], "anchor_name": anchor_name,
                                        "matched_variant": variant})
                        found_any = True
            if not found_any:
                unmatched.append(anchor_name)

        st.write(f"**{len(matched)} videos matched** across {len(anchor_names) - len(unmatched)} anchors / {len(unmatched)} anchors not found")

        if matched:
            st.dataframe(
                pd.DataFrame(matched)[["anchor_name", "matched_variant", "title", "channel_name"]],
                use_container_width=True
            )
            if st.button("✅ Tag All Matched as Anchors"):
                for m in matched:
                    conn.execute(
                        "UPDATE videos SET is_anchor=1, anchor_label=? WHERE video_id=?",
                        (m["anchor_name"], m["video_id"])
                    )
                conn.commit()
                st.success(f"Tagged {len(matched)} videos across {len(anchor_names) - len(unmatched)} anchors.")
                st.rerun()

        if unmatched:
            st.warning(f"{len(unmatched)} anchor names not found in any title variant:")
            st.write(unmatched)

# Manual add by video ID
st.markdown("**Manual add by Video ID**")
new_anchor_id = st.text_input("Video ID")
anchor_label  = st.text_input("Label (e.g. 'Top performer Q1')")
if st.button("Tag as Anchor") and new_anchor_id:
    conn.execute("UPDATE videos SET is_anchor=1, anchor_label=? WHERE video_id=?",
                 (anchor_label, new_anchor_id))
    conn.commit()
    st.success("Anchor tagged.")
    st.rerun()

conn.close()
