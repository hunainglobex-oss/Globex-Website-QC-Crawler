# Globex Website QC Crawler

A Streamlit application for uploading website URL lists, discovering accessible internal pages, and reviewing crawl results.

## Current foundation

- Upload CSV or Excel URL lists, or paste URLs directly.
- Crawl publicly accessible internal HTML pages.
- Configure a maximum page count per website and request delay.
- Review discovered page URLs, HTTP status, page title, content type, and crawl errors.
- Export crawl results to CSV or Excel.
- Separate placeholder module for future QC rules.

## QC rules and scoring

No QC rules or scoring logic are included yet. Add them only after the user supplies the confirmed requirements.

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Deploy on Streamlit Community Cloud

1. Sign in at https://share.streamlit.io/ using the GitHub account that can access this repository.
2. Select **Create app**.
3. Choose repository `hunainglobex-oss/Globex-Website-QC-Crawler`.
4. Select branch `main` and file path `app.py`.
5. Deploy the app.

## Notes

- The crawler follows links found in the returned HTML. Pages that require JavaScript to reveal links may not be discovered by this initial lightweight crawler.
- The crawl is limited by the per-website page limit selected in the app.
- Current results are held in the running app session and can be exported. This first version does not promise permanent historical storage.
- Only crawl websites you are authorized to review. Respect website terms, robots guidance, and rate limits.
- Do not upload confidential website lists or credentials into the public GitHub repository.
