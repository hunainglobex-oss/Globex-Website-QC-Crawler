import io
from datetime import datetime
import pandas as pd
import streamlit as st
from crawler import crawl_website

st.set_page_config(page_title="Globex Website QC Crawler", page_icon="🌐", layout="wide")

st.markdown("""
<style>
    .block-container {padding-top: 1.6rem; padding-bottom: 2rem; max-width: 1500px;}
    [data-testid="stMetric"] {background: #f7f9fc; border: 1px solid #e5e9f0; padding: 14px 16px; border-radius: 10px;}
    div[data-testid="stFileUploader"] {border: 1px dashed #9aa8bb; border-radius: 10px; padding: 8px;}
    .hero {padding: 20px 24px; border: 1px solid #e5e9f0; border-radius: 12px; background: linear-gradient(110deg,#f7f9fc,#ffffff);}
    .muted {color: #64748b; font-size: 0.9rem;}
</style>
""", unsafe_allow_html=True)

if "crawl_results" not in st.session_state:
    st.session_state.crawl_results = []
if "crawl_history" not in st.session_state:
    st.session_state.crawl_history = []
if "crawl_runs" not in st.session_state:
    st.session_state.crawl_runs = []

with st.sidebar:
    st.markdown("## 🌐 Globex QC")
    st.caption("Website crawling workspace")
    st.divider()
    st.markdown("**Workspace status**")
    st.success("Application foundation ready")
    st.info("QC checks are intentionally not configured yet.")
    st.caption("Your actual checks will be added when you provide them.")

st.markdown('<div class="hero"><h1 style="margin:0">Website Quality Control Crawler</h1><p class="muted" style="margin:8px 0 0">Upload website URLs, crawl their accessible internal pages, and review crawl results.</p></div>', unsafe_allow_html=True)
st.write("")

tab_dashboard, tab_upload, tab_results, tab_history, tab_checks = st.tabs(
    ["Dashboard", "Upload & Crawl", "Crawl Results", "Crawl History", "QC Checks"]
)

with tab_dashboard:
    results = st.session_state.crawl_results
    sites = len({r["website"] for r in results})
    pages = len(results)
    successful = sum(1 for r in results if r["http_status"] and 200 <= r["http_status"] < 400)
    errors = pages - successful
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Websites crawled", sites)
    c2.metric("Pages discovered", pages)
    c3.metric("Pages responding", successful)
    c4.metric("Page errors", errors)
    st.subheader("Recent crawl activity")
    if st.session_state.crawl_history:
        st.dataframe(pd.DataFrame(st.session_state.crawl_history), use_container_width=True, hide_index=True)
    else:
        st.info("No crawl activity yet. Open **Upload & Crawl** to add your first website list.")
    st.caption("This dashboard currently reports crawling information only. It does not run QC checks or calculate scores.")

with tab_upload:
    st.subheader("Add websites")
    st.write("Upload a CSV or Excel file containing website URLs, or paste URLs below.")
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

    pasted = st.text_area("Or paste website URLs (one per line)", height=130, placeholder="https://example.com\nhttps://another-example.com")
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

    st.caption(f"{len(normalized)} unique URL(s) ready.")
    max_pages = st.number_input("Maximum pages to crawl per website", min_value=1, max_value=2000, value=300, step=50,
                                help="The crawler follows accessible internal links. Increase this limit for larger websites.")
    delay = st.slider("Pause between page requests (seconds)", min_value=0.0, max_value=2.0, value=0.2, step=0.1)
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
                    "Pages with errors": sum(1 for x in rows if not x["http_status"] or x["http_status"] >= 400),
                    "Status": "Completed"
                })
            except Exception as exc:
                st.session_state.crawl_history.insert(0, {
                    "Website": website, "Pages visited": 0, "Pages with errors": 1, "Status": f"Failed: {exc}"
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
        status.success(f"Crawl finished. {len(all_rows)} page record(s) collected.")
        st.rerun()

with tab_results:
    st.subheader("Discovered pages")
    if st.session_state.crawl_results:
        df = pd.DataFrame(st.session_state.crawl_results)
        st.dataframe(df, use_container_width=True, hide_index=True)
        csv_bytes = df.to_csv(index=False).encode("utf-8-sig")
        st.download_button("Download crawl results (CSV)", csv_bytes, "globex_crawl_results.csv", "text/csv")
        xlsx_buffer = io.BytesIO()
        with pd.ExcelWriter(xlsx_buffer, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="Crawl Results")
        st.download_button("Download crawl results (Excel)", xlsx_buffer.getvalue(), "globex_crawl_results.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    else:
        st.info("Crawl results will appear here after the first crawl.")


with tab_history:
    st.subheader("Previous crawl runs")
    st.caption("Review and download results from earlier crawls in this active app session.")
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
    st.markdown("- Checks will be configurable here.\n- The checking logic will be kept separate from the crawler.\n- Your criteria will be added only after you provide them.")

st.divider()
st.caption("Globex Website QC Crawler • Foundation build • QC rules pending user specification")
