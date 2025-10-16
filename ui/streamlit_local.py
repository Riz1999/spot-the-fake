import os, sys
from pathlib import Path
import asyncio
import streamlit as st

# Robust project root bootstrap
CANDIDATES = [
    Path(__file__).resolve().parents[1],
    Path.cwd(),
    Path.cwd().parent
]
for cand in CANDIDATES:
    if (cand / "backend").exists():
        sys.path.insert(0, str(cand))
        break
else:
    raise RuntimeError("Project root not found. Run from repo root or set PYTHONPATH=.")

from backend.collector.fetch import render_page
from backend.features import url_meta, nlp_text, vision_ui
from backend.models.inference import infer_all
from backend.utils.explain import make_explanation

st.set_page_config(page_title="Spot the Fake — Local Streamlit", layout="wide")
st.title("Spot the Fake — Local Streamlit (no API)")

with st.expander("How it works", expanded=False):
    st.markdown(
        "- Renders with Playwright (JS executed), captures screenshot/HTML/text.
"
        "- Extracts URL/NLP/Vision features, fuses them, and optionally calls an LLM judge.
"
        "- Detects bot-protection challenges; down-weights content when present.
"
        "- Tabs show Screenshot, Visible Text, HTML, Network & Redirects, Raw JSON."
    )

url = st.text_input("Enter a URL to scan", placeholder="https://example.com/login")
run_btn = st.button("Scan")

async def analyze(u: str):
    page = await render_page(u)
    feats = {}
    feats.update(url_meta.extract(u, page))
    feats.update(nlp_text.extract(page.get("visible_text","")))
    feats.update(vision_ui.extract(page.get("screenshot_path","")))
    pred = infer_all(feats, page)
    why  = make_explanation(pred, feats, page)
    return {"analysis": {"url": u, **pred, "evidence": why}, "page": page}

if run_btn and url:
    with st.spinner("Rendering & analyzing…"):
        try:
            out = asyncio.run(analyze(url))
        except RuntimeError:
            loop = asyncio.new_event_loop()
            out = loop.run_until_complete(analyze(url))
            loop.close()
        except Exception as e:
            st.error(f"Analysis failed: {e}")
            st.stop()

    st.success("Done")
    analysis = out.get("analysis", {})
    page     = out.get("page", {})
    meta     = page.get("meta", {}) or {}

    col1, col2, col3 = st.columns([1,1,2])
    with col1:
        st.metric("Risk score", analysis.get("score"))
        st.write("**Label:**", analysis.get("label"))
        if analysis.get("llm"):
            st.caption(f"LLM Judge → {analysis['llm'].get('risk_vote')} (conf {analysis['llm'].get('confidence')})")
    with col2:
        ch = meta.get("challenge", {})
        if ch.get("is_challenge"):
            st.warning(f"Bot-protection challenge detected ({ch.get('provider') or 'unknown'})")
        st.caption(f"Render time ~ {meta.get('duration_ms','?')} ms")
    with col3:
        st.write("**Final URL:**", page.get("final_url", url))

    st.subheader("Evidence")
    for e in analysis.get("evidence", []):
        st.write(f"- **{e.get('type')}**: {e.get('reason')} — {e.get('detail','')}")

    st.subheader("Rendered Response")
    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(
        ["Summary", "Screenshot", "Visible Text", "HTML", "Network & Redirects", "Raw JSON"]
    )

    with tab1:
        st.write("**Page title:**", meta.get("title"))
        st.write("**User-Agent:**", meta.get("user_agent"))
        st.write("**HTML length:**", meta.get("html_len"), " | **Text length:**", meta.get("text_len"))

    with tab2:
        p = page.get("screenshot_path")
        if p and Path(p).exists():
            st.image(p, caption="Playwright Render", use_column_width=True)
            with open(p, "rb") as f:
                st.download_button("Download screenshot", f, file_name="render.png")
        else:
            st.info("No screenshot available")

    with tab3:
        st.text_area("Visible Text", value=page.get("visible_text",""), height=350)

    with tab4:
        html = page.get("html","")
        shown = html[:20000]
        st.code(shown, language="html")
        st.caption(f"Showing up to 20,000 characters; full length: {len(html)}")
        if html:
            st.download_button("Download full HTML", data=html, file_name="render.html")

    with tab5:
        rc = meta.get("redirect_chain", [])
        if rc:
            st.write("**Redirect chain:**")
            for i, hop in enumerate(rc):
                st.write(f"{i+1}. {hop}")
        else:
            st.write("No redirects recorded.")
        req = meta.get("requests", {}) or {}
        st.write(f"**Requests:** total={req.get('total',0)}, 3p hosts={req.get('third_party_count',0)}")
        if req.get("third_party_hosts"):
            st.write("**Top 3rd-party hosts:**", ", ".join(req["third_party_hosts"]))
        sample = req.get("sample") or []
        if sample:
            rows = []
            for r in sample:
                rows.append([r.get("status",""), r.get("type",""), r.get("time_ms",""), r.get("url","")[:120]])
            st.dataframe({"status":[r[0] for r in rows],
                          "type":[r[1] for r in rows],
                          "time_ms":[r[2] for r in rows],
                          "url":[r[3] for r in rows]}, hide_index=True, use_container_width=True)

    with tab6:
        st.json(out)

st.divider()
st.caption("Install Chromium via: `python -m playwright install chromium`. Set `SPOTFAKE_HEADLESS=0` for headful during testing.")
