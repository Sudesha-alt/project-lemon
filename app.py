import streamlit as st
import pandas as pd
import numpy as np

# ---------------- Streamlit page config ----------------
st.set_page_config(page_title="Lead Attempts Analysis", layout="wide")

st.title("📊 Lead Attempts, Interest & Talktime Analysis")

st.write(
    """
This app analyses your calling campaign data to compute:

1. **Overall average attempts per lead** (unique phone numbers)  
2. **Average attempts per connected lead** (using *Connection Status*)  
3. **Distribution of Interested / Not Interested / NA (unique leads)**  
4. **Talktime bucketing (only for *Connected* calls)**  
5. **Connectivity by attempt number** – for each attempt (1st, 2nd, 3rd...),  
   how many unique leads are in each *Call Status*: ANSWERED, PROCESSED, INVALID, NOT ANSWERED, RETRY, VALID, VOICEMAIL, etc.  
6. **Connectivity status of unique leads** – how many unique leads got connected at least once vs never connected  
7. **Campaign-level connectivity** – per campaign: unique leads, connected leads, connectivity %  

We assume your file has at least:

- **Phone number** (unique lead identifier)  
- **Interested STPL** (Interested / Yes / No / Not interested / blank)  
- **Connection Status** (Connected / Not Connected etc.)  
- **Call Status** (ANSWERED / PROCESSED / INVALID / NOT ANSWERED / RETRY / VALID / VOICEMAIL etc.)  
- **Call Time / Timestamp** (optional but good to have)  
- **Number of attempts** (for that row / campaign)  
- **Call Duration** (for talktime buckets; ideally in seconds or a time format)  
- **Campaign Name** (optional, for campaign-level connectivity)
"""
)

# ---------------- File uploader ----------------
uploaded_file = st.file_uploader("📁 Upload Excel file", type=["xlsx", "xls"])

# ---------------- Helper: auto-guess columns ----------------
def guess_column(possible_keywords, columns):
    """
    Try to guess a column based on keywords; returns the best match or None.
    Keywords are matched against lower-case column names.
    """
    cols_lower = {c.lower(): c for c in columns}
    for key in possible_keywords:
        key = key.lower()
        for col_lower, col_orig in cols_lower.items():
            if key in col_lower:
                return col_orig
    return None

# ---------------- Helper: categorize interest ----------------
def categorize_interest(responses: pd.Series) -> str:
    """
    For a single lead (one phone), look at all 'Interested STPL' values:
    - Interested if any is 'Interested' or 'Yes'
    - Not Interested if no Interested but any 'Not interested' or 'No'
    - NA otherwise (blank / no clear info)
    """
    vals = [str(x).strip().lower() for x in responses if pd.notna(x)]

    if any(v in ("interested", "yes") for v in vals):
        return "Interested"
    if any(v in ("not interested", "no") for v in vals):
        return "Not Interested"
    return "NA"


if uploaded_file is None:
    st.info("👆 Please upload an Excel file to begin.")
else:
    # Try reading the file
    try:
        df_raw = pd.read_excel(uploaded_file)
    except Exception as e:
        st.error(f"Error reading Excel file: {e}")
    else:
        st.subheader("📄 Raw Data Preview")
        st.dataframe(df_raw.head(20), use_container_width=True)

        st.markdown("### 🔗 Map your columns to standard fields")

        all_cols = list(df_raw.columns)

        # Auto-guesses
        guessed_phone = guess_column(["phone", "mobile"], all_cols)
        guessed_interested = guess_column(["interested stpl", "interested"], all_cols)
        guessed_conn_status = guess_column(["status"], all_cols)  # often named "Status"
        guessed_call_status = guess_column(
            ["call status", "call_status", "disposition", "outcome"],
            all_cols,
        )
        guessed_call_time = guess_column(["call_time", "call time", "datetime"], all_cols)
        guessed_attempts = guess_column(
            ["no.of attmepts", "no of attempts", "no. of attempts", "attempts"],
            all_cols,
        )
        guessed_call_duration = guess_column(
            ["call duration", "duration", "talktime", "talk time"],
            all_cols,
        )
        guessed_campaign = guess_column(
            ["campaign name", "camapign name", "campaign"],
            all_cols,
        )

        with st.form("column_mapping"):
            st.write("Select which columns correspond to each required field:")

            col1, col2 = st.columns(2)
            with col1:
                phone_col = st.selectbox(
                    "📞 Phone (unique lead identifier)",
                    options=["-- Select --"] + all_cols,
                    index=(all_cols.index(guessed_phone) + 1)
                    if guessed_phone in all_cols
                    else 0,
                )

                interested_col = st.selectbox(
                    "⭐ Interested STPL",
                    options=["-- Select --"] + all_cols,
                    index=(all_cols.index(guessed_interested) + 1)
                    if guessed_interested in all_cols
                    else 0,
                )

                attempts_col = st.selectbox(
                    "📈 Number of Attempts (for that row)",
                    options=["-- Select --"] + all_cols,
                    index=(all_cols.index(guessed_attempts) + 1)
                    if guessed_attempts in all_cols
                    else 0,
                )

                campaign_col = st.selectbox(
                    "📂 Campaign Name (optional, for campaign-level connectivity)",
                    options=["-- Select --"] + all_cols,
                    index=(all_cols.index(guessed_campaign) + 1)
                    if guessed_campaign in all_cols
                    else 0,
                )

            with col2:
                conn_status_col = st.selectbox(
                    "🔌 Connection Status (Connected / Not Connected etc.)",
                    options=["-- Select --"] + all_cols,
                    index=(all_cols.index(guessed_conn_status) + 1)
                    if guessed_conn_status in all_cols
                    else 0,
                )

                call_status_col = st.selectbox(
                    "📞 Call Status (ANSWERED / PROCESSED / INVALID / etc.)",
                    options=["-- Select --"] + all_cols,
                    index=(all_cols.index(guessed_call_status) + 1)
                    if guessed_call_status in all_cols
                    else 0,
                )

                call_time_col = st.selectbox(
                    "⏱️ Call Time / Timestamp (optional)",
                    options=["-- Select --"] + all_cols,
                    index=(all_cols.index(guessed_call_time) + 1)
                    if guessed_call_time in all_cols
                    else 0,
                )

                call_duration_col = st.selectbox(
                    "⏱️ Call Duration (for talktime buckets, recommended)",
                    options=["-- Select --"] + all_cols,
                    index=(all_cols.index(guessed_call_duration) + 1)
                    if guessed_call_duration in all_cols
                    else 0,
                )

            submitted = st.form_submit_button("▶️ Run Analysis")

        if submitted:
            # Validate required fields
            missing_mapping = []
            if phone_col == "-- Select --":
                missing_mapping.append("Phone")
            if interested_col == "-- Select --":
                missing_mapping.append("Interested STPL")
            if attempts_col == "-- Select --":
                missing_mapping.append("Number of Attempts")
            if conn_status_col == "-- Select --":
                missing_mapping.append("Connection Status")
            if call_status_col == "-- Select --":
                missing_mapping.append("Call Status")

            if missing_mapping:
                st.error(
                    "Please map all required fields before running analysis: "
                    + ", ".join(missing_mapping)
                )
            else:
                # ---------------- Build unified DataFrame ----------------
                df = df_raw.copy()

                # Rename mapped columns to internal names
                rename_dict = {
                    phone_col: "phone",
                    interested_col: "interested",
                    attempts_col: "attempts",
                    conn_status_col: "conn_status",   # Connected / Not Connected
                    call_status_col: "call_status",   # ANSWERED / NOT ANSWERED / etc.
                }
                if call_time_col != "-- Select --":
                    rename_dict[call_time_col] = "call_time"
                if call_duration_col != "-- Select --":
                    rename_dict[call_duration_col] = "call_duration"
                if campaign_col != "-- Select --":
                    rename_dict[campaign_col] = "campaign_name"

                df = df.rename(columns=rename_dict)

                # Basic cleaning
                df["interested"] = df["interested"].replace(
                    ["-", " - ", "", "NA", "na", "n/a"],
                    np.nan,
                )

                # Ensure attempts is numeric
                df["attempts"] = pd.to_numeric(df["attempts"], errors="coerce").fillna(0)

                # Normalize connection status early for reuse
                df["conn_status_norm"] = (
                    df["conn_status"].astype(str).str.strip().str.lower()
                )

                # ---------------- Metric 1: Overall avg attempts per lead ----------------
                attempts_per_phone = df.groupby("phone")["attempts"].sum()
                overall_avg_attempts = attempts_per_phone.mean()
                total_unique_leads = attempts_per_phone.index.nunique()

                # ---------------- Metric 2: Avg attempts per connected lead ----------------
                # A lead is "connected" if any row for that phone has conn_status == 'connected'
                connected_mask = df["conn_status_norm"].eq("connected")
                connected_phones = df.loc[connected_mask, "phone"].dropna().unique()

                attempts_connected = attempts_per_phone.loc[
                    attempts_per_phone.index.isin(connected_phones)
                ]

                if len(attempts_connected) > 0:
                    avg_attempts_connected = attempts_connected.mean()
                else:
                    avg_attempts_connected = float("nan")

                # ---------------- NEW Metric: Connectivity status of unique leads ----------------
                connected_unique_leads = len(connected_phones)
                never_connected_unique_leads = total_unique_leads - connected_unique_leads

                connectivity_unique_df = pd.DataFrame(
                    {
                        "Connectivity Status": [
                            "Connected at least once",
                            "Never connected",
                        ],
                        "Unique Leads": [
                            connected_unique_leads,
                            never_connected_unique_leads,
                        ],
                    }
                )

                # ---------------- Metric 3: Interest distribution ----------------
                interest_by_phone = (
                    df.groupby("phone")["interested"].apply(categorize_interest)
                )

                dist_counts = interest_by_phone.value_counts().reindex(
                    ["Interested", "Not Interested", "NA"],
                    fill_value=0,
                )

                dist_df = dist_counts.reset_index()
                dist_df.columns = ["Interest Category", "Lead Count"]

                # ---------------- Metric 4: Talktime bucketing (connected only) ----------------
                talk_bucket_df = None
                if "call_duration" in df.columns:
                    # Try to convert call_duration to seconds
                    dur_raw = df["call_duration"]
                    dur_num = pd.to_numeric(dur_raw, errors="coerce")

                    # If numeric conversion fails for most rows, try timedelta
                    if dur_num.notna().sum() < dur_raw.notna().sum() * 0.5:
                        dur_td = pd.to_timedelta(dur_raw, errors="coerce")
                        dur_num = dur_td.dt.total_seconds()

                    df["call_duration_sec"] = dur_num

                    # Use only connected calls, ignore not connected (even if they have voicemail duration)
                    connected_calls = df[connected_mask].copy()
                    connected_calls = connected_calls[
                        connected_calls["call_duration_sec"].notna()
                        & (connected_calls["call_duration_sec"] > 0)
                    ]

                    if not connected_calls.empty:
                        # Buckets with inclusive lower bound and exclusive upper bound
                        # 1–15 sec  => [1,15)
                        # 15–30 sec => [15,30)
                        # 30–45 sec => [30,45)
                        # 45–60 sec => [45,60)
                        # 1–2 min   => [60,120)
                        # 2–3 min   => [120,180)
                        # 3–4 min   => [180,240)
                        # 4+ min    => [240, ∞)
                        bins = [1, 15, 30, 45, 60, 120, 180, 240, np.inf]
                        labels = [
                            "1–15 sec",
                            "15–30 sec",
                            "30–45 sec",
                            "45–60 sec",
                            "1–2 min",
                            "2–3 min",
                            "3–4 min",
                            "4+ min",
                        ]

                        connected_calls["talk_bucket"] = pd.cut(
                            connected_calls["call_duration_sec"],
                            bins=bins,
                            labels=labels,
                            right=False,   # inclusive left, exclusive right
                        )

                        bucket_counts = (
                            connected_calls["talk_bucket"]
                            .value_counts()
                            .reindex(labels, fill_value=0)
                        )

                        talk_bucket_df = bucket_counts.reset_index()
                        talk_bucket_df.columns = ["Talktime Bucket", "Call Count"]

                # ---------------- Metric 5: Connectivity by attempt number (using Call Status) ----------------
                st.markdown("---")
                st.subheader("📞 Connectivity by Attempt Number (Unique Leads, Call Status)")

                # Sort rows within each phone by call_time if present, else by original order
                if "call_time" in df.columns:
                    df_attempt = df.sort_values(["phone", "call_time"]).copy()
                else:
                    df_attempt = df.sort_values(["phone"]).copy()

                df_attempt["attempt_index"] = (
                    df_attempt.groupby("phone").cumcount() + 1
                )

                df_attempt["call_status_norm"] = (
                    df_attempt["call_status"].astype(str).str.strip().str.upper()
                )

                attempt_status_counts = (
                    df_attempt.groupby(["attempt_index", "call_status_norm"])["phone"]
                    .nunique()
                    .reset_index(name="Unique Leads")
                )

                status_order = [
                    "ANSWERED",
                    "PROCESSED",
                    "INVALID",
                    "NOT ANSWERED",
                    "RETRY",
                    "VALID",
                    "VOICEMAIL",
                ]

                pivot_attempt_status = (
                    attempt_status_counts.pivot(
                        index="attempt_index",
                        columns="call_status_norm",
                        values="Unique Leads",
                    )
                    .fillna(0)
                )

                other_statuses = [
                    c for c in pivot_attempt_status.columns if c not in status_order
                ]
                pivot_attempt_status = pivot_attempt_status.reindex(
                    columns=status_order + other_statuses,
                    fill_value=0,
                )

                pivot_attempt_status = pivot_attempt_status.astype(int)
                pivot_attempt_status = pivot_attempt_status.rename_axis(
                    "Attempt Number"
                ).reset_index()

                st.dataframe(pivot_attempt_status, use_container_width=True)
                st.caption(
                    "Each cell = number of **unique leads** whose **Nth attempt** "
                    "had that particular *Call Status*."
                )

                # ---------------- Campaign-level connectivity ----------------
                st.markdown("---")
                st.subheader("📂 Campaign-Level Connectivity (Unique Leads)")

                if "campaign_name" in df.columns:
                    # For each campaign: unique leads and connected leads
                    campaign_unique = df.groupby("campaign_name")["phone"].nunique()

                    campaign_connected = (
                        df[df["conn_status_norm"].eq("connected")]
                        .groupby("campaign_name")["phone"]
                        .nunique()
                    )

                    campaign_conn_df = pd.DataFrame(
                        {
                            "Campaign Name": campaign_unique.index,
                            "Unique Leads": campaign_unique.values,
                            "Connected Leads": campaign_connected.reindex(
                                campaign_unique.index, fill_value=0
                            ).astype(int).values,
                        }
                    )
                    campaign_conn_df["Connectivity %"] = (
                        campaign_conn_df["Connected Leads"]
                        / campaign_conn_df["Unique Leads"]
                        * 100
                    ).round(2)

                    campaign_conn_df = campaign_conn_df.sort_values(
                        by="Connectivity %",
                        ascending=False,
                    )

                    st.dataframe(campaign_conn_df, use_container_width=True)
                    st.caption(
                        "Connectivity % = Connected leads / Unique leads per campaign."
                    )
                else:
                    st.info(
                        "Campaign Name column was not mapped, so campaign-level connectivity "
                        "cannot be shown. Map it next time to get this table."
                    )

                # ---------------- Display key metrics ----------------
                st.markdown("---")
                st.subheader("📌 Key Metrics")

                c1, c2, c3 = st.columns(3)
                with c1:
                    st.metric(
                        "Unique Leads (phone numbers)",
                        value=f"{total_unique_leads:,}",
                    )
                with c2:
                    st.metric(
                        "Overall Avg Attempts per Lead",
                        value=f"{overall_avg_attempts:.2f}",
                        help="Sum of attempts across all campaigns per phone, averaged over unique phones.",
                    )
                with c3:
                    if np.isnan(avg_attempts_connected):
                        st.metric(
                            "Avg Attempts per Connected Lead",
                            value="N/A",
                            delta="No connected leads found",
                            help="A lead is considered connected if any row has Connection Status = 'Connected'.",
                        )
                    else:
                        st.metric(
                            "Avg Attempts per Connected Lead",
                            value=f"{avg_attempts_connected:.2f}",
                            help="For phones that ever had Connection Status = 'Connected', "
                                 "sum of attempts per phone averaged over those phones.",
                        )

                st.markdown("---")
                st.subheader("📊 Connectivity Status of Unique Leads")
                st.dataframe(connectivity_unique_df, use_container_width=True)

                st.markdown("---")
                st.subheader("📊 Interested vs Not Interested (Unique Leads)")
                st.dataframe(dist_df, use_container_width=True)

                st.bar_chart(
                    data=dist_df.set_index("Interest Category")["Lead Count"],
                    use_container_width=True,
                )

                st.markdown("---")
                st.subheader("⏱️ Talktime Bucketing (Connected Calls Only)")

                if talk_bucket_df is not None:
                    st.dataframe(talk_bucket_df, use_container_width=True)
                    st.bar_chart(
                        data=talk_bucket_df.set_index("Talktime Bucket")["Call Count"],
                        use_container_width=True,
                    )
                    st.caption(
                        "Note: Only rows where **Connection Status = 'Connected'** are included. "
                        "Not-connected calls with voicemail durations are excluded."
                    )
                else:
                    st.info(
                        "No usable call duration data found for connected calls, "
                        "or Call Duration column was not mapped."
                    )

                with st.expander("🔍 Processed Data Preview (first 50 rows)"):
                    st.dataframe(df.head(50), use_container_width=True)

                st.success("✅ Analysis complete. You can upload another file or change mappings anytime.")
