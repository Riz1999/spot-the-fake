# Spot the Fake — Local Streamlit Prototype (Full)

This repo contains a local-only prototype that renders webpages with Playwright, extracts multi-modal features (URL/NLP/Vision), fuses them into a risk score, detects bot-protection challenges, and displays full artifacts (screenshot, visible text, HTML, redirects, network summary) in Streamlit.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt
python -m playwright install chromium

# Optional: headful often gets fewer bot challenges during testing
export SPOTFAKE_HEADLESS=0
export PYTHONPATH=$(pwd)

streamlit run ui/streamlit_local.py
```

Paste any URL and review the tabs for Screenshot, Visible Text, HTML, Network & Redirects, and Raw JSON. Evidence cards explain the decision. Challenge walls (e.g., reCAPTCHA) are detected and shown.

## Notes
- Vision brand assets are placeholders (assets/brands/*). Replace with real screenshots to improve similarity.
- `backend/models/inference.py` uses a stub tabular probability. Swap with trained models later.
- Toggle headless/headful: `SPOTFAKE_HEADLESS=0|1`.
