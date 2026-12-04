import re

def evaluate_article_offline(title, abstract, year):
    """
    Evaluates an article deterministically based on Cleber's PICO protocol rules,
    allowing full offline screening and calibration without API keys.
    """
    text = f"{title} {abstract}".lower()
    
    # 1. Date Filter (MARPOL rule: must be >= 1983)
    if year and int(year) < 1983:
        return [0, 0, 0, 0, 0], 0, "EXCLUDE", "MARPOL Rule: Published before 1983."

    # 2. Q1: Population / Water Body (Coastal, marina, estuary, bilge)
    q1 = 2 if any(w in text for w in ["coastal", "marina", "estuary", "port", "bilge", "harbor"]) else (1 if "marine" in text else 0)

    # 3. Q2: Vessel Type (<400 GT, small boats, yacht, recreational)
    q2 = 2 if any(w in text for w in ["vessel", "boat", "yacht", "recreational", "small craft", "400 gt"]) else (1 if "shipping" in text else 0)

    # 4. Q3: Quantitative Data (mg/L, ppm, volume, rates - crucial for Kill Switch)
    q3 = 2 if any(w in text for w in ["mg/l", "ppm", "volume", "rate", "concentration", "data", "measured"]) else (1 if "impact" in text else 0)

    # 5. Q4: Substance (Oil, TPH, PAH, hydrocarbon, detergent, surfactant)
    q4 = 2 if any(w in text for w in ["oil", "tph", "pah", "hydrocarbon", "diesel", "fuel", "detergent", "surfactant", "bilge"]) else (1 if "pollution" in text else 0)

    # 6. Q5: Method (Empirical study vs review)
    q5 = 2 if any(w in text for w in ["study", "evaluated", "measured", "sampled", "field", "experiment"]) else (1 if "review" in text else 0)

    scores = [q1, q2, q3, q4, q5]
    total = sum(scores)

    # Apply Q3 Kill Switch
    if q3 == 0:
        return scores, total, "EXCLUDE", "RULE Q3=0: No quantitative data / Qualitative study."

    # Apply Scoring Tiers
    if total >= 8:
        return scores, total, "PASS", "Meets inclusion criteria for Phase 2."
    elif total >= 5:
        return scores, total, "DOUBT", "Borderline score; human review required."
    else:
        return scores, total, "EXCLUDE", f"Low Score ({total}/10): Below threshold."