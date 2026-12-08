import io
from datetime import datetime

import pandas as pd
import streamlit as st
from crawler import crawl_website

st.set_page_config(page_title="Globex Website QC Crawler", page_icon="🌐", layout="wide")

st.markdown("""
<style>
    .block-container {padding-top: 1rem; padding-bottom: 1.5rem; max-width: 1450px;}
    [data-testid="stMetric"] {background: #f7f9fc; border: 1px solid #e5e9f0; padding: 10px 14px; border-radius: 9px;}
    div[data-testid="stFileUploader"] {border: 1px dashed #9aa8bb; border-radius: 9px; padding: 6px;}
    .hero {padding: 14px 20px; border: 1px solid #e5e9f0; border-radius: 10px; background: #f8fafc;}
    .muted {color: #64748b; font-size: 0.88rem;}
    div.stButton > button {border: 1px solid #dbe2ea; border-radius: 9px; min-height: 76px; text-align: left; background: #ffffff; font-weight: 600;}
    div.stButton > button:hover {border-color: #64748b; color: #0f172a;}
</style>
""", unsafe_allow_html=True)

for key, default in {
    "crawl_results": [],
    "crawl_history": [],
    "crawl_runs": [],
    "dashboard_detail": None
}.items():
    if key not in st.session_state:
        st.session_state[key] = default

with st.sidebar:
    st.markdown("## 🌐 Globex QC")
    st.caption("Website crawling workspace")
    st.divider()
    st.success("Crawler foundation ready")
    st.caption("QC rules will be added only after you provide them.")

st.markdown(
    '<div class="hero"><h2 style="margin:0">Website Quality Control Crawler</h2>'
    '<p class="muted" style="margin:5px 0 0">Crawl websites, review page responses, and inspect crawl history.</p></div>',
    unsafe_allow_html=True
)

tab_dashboard, tab_crawl, tab_history, tab_checks = st.tabs(
    ["Dashboard", "Crawl Websites", "Crawl History", "QC Checks"]
)

with tab_dashboard:
    results = st.session_state.crawl_results
    sites = len({row["website"] for row in results})
    pages = len(results)
    successful_rows = [
        row for row in results
        if row["http_status"] is not None and 200 <= row["http_status"] < 400
    ]
    error_rows = [
        row for row in results
        if row["http_status"] is None or row["http_status"] >= 400
    ]
    successful = len(successful_rows)
    errors = len(error_rows)

    st.subheader("Crawl overview")
    card_columns = st.columns(4)
    cards = [
        ("Websites crawled", sites, "websites"),
        ("Pages discovered", pages, "all"),
        ("Pages responding", successful, "responding"),
        ("Page errors", errors, "errors")
    ]
    for column, (label, count, filter_name) in zip(card_columns, cards):
        if column.button(f"{label}\n{count:,}", key=f"dashboard_card_{filter_name}", use_container_width=True):
            st.session_state.dashboard_detail = filter_name

    selected = st.session_state.dashboard_detail
    if selected:
        detail_titles = {
            "websites": "Crawled website summary",
            "all": "All discovered pages",
            "responding": "Pages responding successfully",
            "errors": "Pages with crawl errors"
        }
        st.markdown(f"#### {detail_titles[selected]}")
        if selected == "websites":
            if results:
                summary = []
                for website in sorted({row["website"] for row in results}):
                    site_rows = [row for row in results if row["website"] == website]
                    site_errors = sum(
                        1 for row in site_rows
                        if row["http_status"] is None or row["http_status"] >= 400
                    )
                    summary.append({
                        "Website": website,
                        "Pages visited": len(site_rows),
                        "Page errors": site_errors
                    })
                st.dataframe(pd.DataFrame(summary), use_container_width=True, hide_index=True)
            else:
                st.info("No crawl results yet.")
        else:
            filtered = (
                results if selected == "all"
                else successful_rows if selected == "responding"
                else error_rows
            )
            if filtered:
                detail_df = pd.DataFrame(filtered)
                st.dataframe(detail_df, use_container_width=True, hide_index=True)
                st.download_button(
                    "Download this view (CSV)",
                    detail_df.to_csv(index=False).encode("utf-8-sig"),
                    f"globex_{selected}_results.csv",
                    "text/csv",
                    key=f"dashboard_download_{selected}"
                )
            else:
                st.info("There are no records in this category.")
        if st.button("Close details", key="close_dashboard_detail"):
            st.session_state.dashboard_detail = None
            st.rerun()

    with st.expander("Recent crawl activity", expanded=False):
        if st.session_state.crawl_history:
            st.dataframe(pd.DataFrame(st.session_state.crawl_history), use_container_width=True, hide_index=True)
        else:
            st.info("No crawl activity yet.")
    st.caption("Page errors shown here are HTTP/request crawl errors only. No QC rules or quality scores are applied.")

with tab_crawl:
    st.subheader("Crawl websites")
    with st.expander("Add website URLs", expanded=True):
        st.write("Upload a CSV/Excel URL list or paste one or more URLs.")
        uploaded = st.file_uploader("Upload URL list", type=["csv", "xlsx", "xls"], key="url_file")
        file_urls = []
        if uploaded is not None:
            try:
                if uploaded.name.lower().endswith(".csv"):
                    data = pd.read_csv(uploaded, header=None)
                else:
                    data = pd.read_excel(uploaded, header=None)
                file_urls = data.iloc[:, 0].dropna().astype(str).tolist()
                st.caption(f"Loaded {len(file_urls)} entries from the first column.")
            except Exception as exc:
                st.error(f"Could not read this file: {exc}")

        pasted = st.text_area(
            "Paste website URLs (one per line)",
            height=100,
            placeholder="https://example.com\nhttps://another-example.com"
        )

    raw_urls = file_urls + pasted.splitlines()
    normalized = []
    for item in raw_urls:
        item = str(item).strip()
        if not item:
            continue
        if not item.startswith(("http://", "https://")):
            item = "https://" + item
        if item not in normalized:
            normalized.append(item)

    st.caption(f"{len(normalized)} unique website URL(s) ready.")
    with st.expander("Crawl settings", expanded=False):
        settings_col1, settings_col2 = st.columns(2)
        max_pages = settings_col1.number_input(
            "Maximum pages per website",
            min_value=1, max_value=2000, value=300, step=50
        )
        delay = settings_col2.slider(
            "Pause between page requests (seconds)",
            min_value=0.0, max_value=2.0, value=0.2, step=0.1
        )

    if st.button("Start crawling", type="primary", disabled=not normalized, use_container_width=True):
        all_rows = []
        progress = st.progress(0)
        status = st.empty()
        for index, website in enumerate(normalized):
            status.info(f"Preparing website {index + 1} of {len(normalized)}: {website}")

            def update_page_progress(page_number, page_limit, page_url, completed):
                fraction = page_number / page_limit if completed else (page_number - 1) / page_limit
                progress.progress(min(fraction, 1.0))
                phase = "Completed" if completed else "Fetching"
                status.info(
                    f"Website {index + 1} of {len(normalized)} · "
                    f"{phase} page {page_number} of up to {page_limit}\n\n{page_url}"
                )

            try:
                rows = crawl_website(
                    website, int(max_pages), float(delay),
                    progress_callback=update_page_progress
                )
                all_rows.extend(rows)
                progress.progress(1.0)
                status.info(f"Finished website {index + 1} of {len(normalized)}: {website}")
                st.session_state.crawl_history.insert(0, {
                    "Website": website,
                    "Pages visited": len(rows),
                    "Pages with errors": sum(
                        1 for row in rows
                        if not row["http_status"] or row["http_status"] >= 400
                    ),
                    "Status": "Completed"
                })
            except Exception as exc:
                st.session_state.crawl_history.insert(0, {
                    "Website": website,
                    "Pages visited": 0,
                    "Pages with errors": 1,
                    "Status": f"Failed: {exc}"
                })
            progress.progress((index + 1) / len(normalized))

        st.session_state.crawl_results = all_rows
        run_time = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
        st.session_state.crawl_runs.insert(0, {
            "run_time": run_time,
            "websites": list(normalized),
            "max_pages": int(max_pages),
            "page_count": len(all_rows),
            "results": all_rows.copy()
        })
        st.session_state.dashboard_detail = None
        status.success(f"Crawl finished. {len(all_rows)} page record(s) collected.")
        st.rerun()

    with st.expander("Latest crawl results", expanded=False):
        if st.session_state.crawl_results:
            latest_df = pd.DataFrame(st.session_state.crawl_results)
            st.dataframe(latest_df, use_container_width=True, hide_index=True)
            st.download_button(
                "Download latest results (CSV)",
                latest_df.to_csv(index=False).encode("utf-8-sig"),
                "globex_crawl_results.csv",
                "text/csv"
            )
            latest_xlsx = io.BytesIO()
            with pd.ExcelWriter(latest_xlsx, engine="openpyxl") as writer:
                latest_df.to_excel(writer, index=False, sheet_name="Crawl Results")
            st.download_button(
                "Download latest results (Excel)",
                latest_xlsx.getvalue(),
                "globex_crawl_results.xlsx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
        else:
            st.info("Crawl results will appear here after the first crawl.")

with tab_history:
    st.subheader("Previous crawl runs")
    st.caption("History is currently kept in the active app session.")
    if st.session_state.crawl_runs:
        history_rows = []
        for run_number, run in enumerate(st.session_state.crawl_runs, start=1):
            history_rows.append({
                "Run": run_number,
                "Date & time": run["run_time"],
                "Websites": len(run["websites"]),
                "Pages collected": run["page_count"],
                "Page limit per website": run["max_pages"]
            })
        st.dataframe(pd.DataFrame(history_rows), use_container_width=True, hide_index=True)

        run_options = {
            f'{run["run_time"]} · {len(run["websites"])} website(s) · {run["page_count"]} page(s)': index
            for index, run in enumerate(st.session_state.crawl_runs)
        }
        selected_label = st.selectbox("Select a previous crawl", list(run_options.keys()))
        selected_run = st.session_state.crawl_runs[run_options[selected_label]]
        with st.expander("Selected crawl details", expanded=True):
            st.write("**Websites included:**")
            for site in selected_run["websites"]:
                st.write(f"- {site}")

            if selected_run["results"]:
                history_df = pd.DataFrame(selected_run["results"])
                st.dataframe(history_df, use_container_width=True, hide_index=True)
                st.download_button(
                    "Download this run (CSV)",
                    history_df.to_csv(index=False).encode("utf-8-sig"),
                    "globex_crawl_history.csv",
                    "text/csv",
                    key="history_csv_download"
                )
                history_xlsx = io.BytesIO()
                with pd.ExcelWriter(history_xlsx, engine="openpyxl") as writer:
                    history_df.to_excel(writer, index=False, sheet_name="Crawl Results")
                st.download_button(
                    "Download this run (Excel)",
                    history_xlsx.getvalue(),
                    "globex_crawl_history.xlsx",
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key="history_excel_download"
                )
            else:
                st.info("This crawl run did not collect any page records.")
    else:
        st.info("No previous crawl runs yet. Completed crawls will appear here.")

with tab_checks:
    st.subheader("QC checks configuration")
    st.info("Reserved for your actual QC checks. No checks, pass/fail rules, or scoring calculations have been added.")
    st.markdown(
        "- Checks will be configurable here.\n"
        "- The checking logic will be kept separate from the crawler.\n"
        "- Your criteria will be added only after you provide them."
    )

st.divider()
st.caption("Globex Website QC Crawler • Foundation build • QC rules pending user specification")
