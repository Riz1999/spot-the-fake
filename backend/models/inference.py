from backend.config import LLM_JUDGE_ENABLED, LLM_BAND_LOW, LLM_BAND_HIGH, LLM_MAX_TEXT_LEN
from backend.models.llm_judge import judge_with_llm

def infer_all(feats: dict, page: dict = None):
    tabular = 0.5  # placeholder until you load a trained model
    challenge = bool((page or {}).get("meta", {}).get("challenge", {}).get("is_challenge", False))

    nlp_hits = feats.get("nlp_hit_count", 0)
    ui_sim   = feats.get("ui_sim_top", 0.0)

    if challenge:
        nlp_component    = 0.0
        vision_component = 0.0
    else:
        nlp_component    = min(1.0, 0.2 * nlp_hits)
        vision_component = ui_sim * 0.3

    meta_boost = 0.1 if feats.get("tld_risky", 0) else 0.0
    final = 0.45*tabular + 0.30*nlp_component + 0.20*vision_component + meta_boost*0.05

    llm_info = None
    if (not challenge) and LLM_JUDGE_ENABLED and LLM_BAND_LOW <= final <= LLM_BAND_HIGH and page is not None:
        llm_info = judge_with_llm(page.get("visible_text","")[:LLM_MAX_TEXT_LEN], feats)
        bump_map = {"benign": -0.05, "suspicious": 0.05, "phishing": 0.12, "scam": 0.12}
        bump = bump_map.get(llm_info.get("risk_vote","benign"), 0.0) * float(llm_info.get("confidence", 0.7))
        final = min(max(final + bump, 0.0), 1.0)

    label = "phishing" if final >= 0.70 else ("suspicious" if final >= 0.60 else "benign")

    out = {
        "label": label,
        "score": round(float(final), 2),
        "per_mod": {"tab": tabular, "nlp": nlp_component, "vision": vision_component}
    }
    if llm_info:
        out["llm"] = llm_info
    return out
