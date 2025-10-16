def make_explanation(pred: dict, feats: dict, page: dict):
    ev = []

    # Challenge
    if (page or {}).get("meta", {}).get("challenge", {}).get("is_challenge"):
        ev.append({"type":"collector","reason":"Bot-protection challenge detected",
                   "detail": (page.get("meta", {}).get("challenge", {}).get("provider") or "")})

    # NLP
    if feats.get("nlp_hit_count", 0) > 0:
        ev.append({"type":"text","reason":"Suspicious phrasing","detail":feats.get("nlp_hits","")})

    # URL/meta
    if feats.get("tld_risky", 0):
        ev.append({"type":"meta","reason":"Risky TLD"})

    # Vision
    sim = feats.get("ui_sim_top", 0.0)
    if sim > 0.30:
        ev.append({"type":"vision","reason":f"UI similarity ~{sim:.2f}","detail":feats.get("ui_sim_brand","")})

    # LLM rationale
    llm = pred.get("llm")
    if llm:
        ev.append({"type":"llm","reason":f"LLM vote: {llm.get('risk_vote')}",
                   "detail":"; ".join(llm.get('reasons', []))})

    # Summary
    pm = pred.get("per_mod", {})
    ev.append({"type":"summary","reason":"Model contributions",
               "detail": f"tab={pm.get('tab',0):.2f}, nlp={pm.get('nlp',0):.2f}, vision={pm.get('vision',0):.2f}"})

    return ev[:6]
