import os
import json
import time
import requests
import pandas as pd
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

# ==========================================
# 🎛️ DEMO CONTROL TOGGLES
# ==========================================
RUN_REAL_QUERIES = True  # Toggle True to hit live OpenAlex & Gemini APIs
SAVE_TO_DISK = True       # Toggle True to export results to /demo/output/
# ==========================================

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "demo_config.json")
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output")

def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

def reconstruct_abstract(inverted_index):
    """Rebuilds OpenAlex inverted abstract index into readable text."""
    if not inverted_index: 
        return "Abstract not provided or index missing."
    try:
        word_index = {}
        for word, positions in inverted_index.items():
            for pos in positions: 
                word_index[pos] = word
        return " ".join([word_index[i] for i in sorted(word_index.keys())])
    except Exception:
        return "Failed to reconstruct abstract from inverted index."

def fetch_live_openalex(keywords, limit=3):
    """Fetches real papers from OpenAlex using config keywords."""
    base_url = "https://api.openalex.org/works"
    email = os.getenv("OPEN_ALEX_EMAIL", "researcher@university.edu")
    
    query = keywords[0] # Use first keyword bucket term
    params = {'filter': f'title_and_abstract.search:{query}', 'mailto': email, 'per_page': limit}
    
    print(f"   🌐 [HTTP GET] Endpoint: {base_url}")
    print(f"   📋 [Parameters] Query: '{query}' | Mailto: {email} | Per Page: {limit}")
    
    response = requests.get(base_url, params=params)
    print(f"   📡 [HTTP Status Code]: {response.status_code}")
    
    if response.status_code != 200:
        print(f"   ❌ API Error: {response.text}")
        return pd.DataFrame()
    
    results = response.json().get('results', [])
    records = []
    for work in results:
        records.append({
            "title": work.get("display_name"),
            "doi": work.get("doi", "N/A"),
            "abstract_text": reconstruct_abstract(work.get("abstract_inverted_index")),
            "source": "OpenAlex (Live API)"
        })
    return pd.DataFrame(records)

def screen_with_live_gemini(title, abstract):
    """Calls live Gemini 2.0 Flash API for PICO screening."""
    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
    prompt = f"""
    You are a senior research data extractor specializing in Marine Pollution (PICO framework).
    Analyze the TITLE and ABSTRACT. Return ONLY a JSON object with integer scores (0, 1, or 2):
    q1: Water body (2=Coastal/estuary/marina, 0=Deep sea/land)
    q2: Vessel source (2=Boats/bilge/vessels <400gt, 0=Land industry)
    q3: Quantitative data (2=Numbers/mg/L/ppm/volumes, 0=Qualitative only/Policy)
    q4: Substance (2=Oil/TPH/PAH/Bilge/Detergent, 0=Plastics/Noise)
    q5: Method (2=Empirical study, 0=Editorial/News)
    
    JSON Format: {{"q1": 0, "q2": 0, "q3": 0, "q4": 0, "q5": 0, "exclusion_reason": "string"}}
    
    TITLE: {title}
    ABSTRACT: {abstract}
    """
    
    response = client.models.generate_content(
        model='gemini-2.0-flash',
        contents=prompt,
        config=types.GenerateContentConfig(response_mime_type='application/json')
    )
    
    raw_json = json.loads(response.text)
    scores = [int(raw_json.get('q1', 0)), int(raw_json.get('q2', 0)), int(raw_json.get('q3', 0)), int(raw_json.get('q4', 0)), int(raw_json.get('q5', 0))]
    total = sum(scores)
    
    # Q3 Kill Switch Rule
    if scores[2] == 0:
        decision = "EXCLUDE"
        reason = "RULE Q3=0: Absolute exclusion (Qualitative/Policy study)."
    elif total >= 8:
        decision = "PASS"
        reason = "Meets inclusion criteria for Phase 2."
    elif total >= 5:
        decision = "DOUBT"
        reason = "Borderline score; human review required."
    else:
        decision = "EXCLUDE"
        reason = f"Low Score ({total}/10): Below threshold."
        
    return scores, total, decision, reason, raw_json.get('exclusion_reason', 'N/A')

def run_pipeline_demo():
    config = load_config()
    
    print("\n" + "="*70)
    print(" 🚢 ECO-BILGE RESEARCH OS: REPRODUCIBLE PRISMA DEMO")
    print("="*70)
    print(f" ⚙️  Mode Configured:")
    print(f"    - Live API Queries (Gemini/OpenAlex): {'🟢 ON (Live Execution)' if RUN_REAL_QUERIES else '🔴 OFF (Mock Safe Mode)'}")
    print(f"    - Save Artifacts to Disk:              {'🟢 ON' if SAVE_TO_DISK else '🔴 OFF'}")
    print("="*70)

    # 1. Load Parameters & Rules
    print("\n[STEP 1/4] Loading Protocol Parameters & Search Buckets...")
    print(f"   📋 Loaded PICO Buckets:")
    for bucket, terms in config["search_buckets"].items():
        print(f"      - {bucket.capitalize()}: {terms}")
    print(f"   ⚖️  Scoring Rules: Pass >= {config['scoring_thresholds']['pass_min']}, Exclude < 8")
    print(f"   🛑 Q3 Kill Switch: {'ENABLED' if config['rules']['q3_kill_switch_active'] else 'DISABLED'}")

    # 2. Ingestion Phase
    print("\n[STEP 2/4] Ingesting Bibliographic Records...")
    if RUN_REAL_QUERIES:
        print("   🌐 [Live Mode Active] Querying OpenAlex API...")
        pop_keywords = config["search_buckets"]["population"]
        df_records = fetch_live_openalex(pop_keywords, limit=3)
    else:
        print("   📦 [Mock Mode Active] Loading 3 curated baseline benchmark records...")
        df_records = pd.DataFrame([
            {"title": "Bilge water treatment systems for recreational vessels under 400 GT", "source": "Benchmark", "abstract": "Empirical study measuring TPH and oil-water separation efficiency in coastal marinas, yielding 12 mg/L discharge."},
            {"title": "Stakeholder perceptions of port environmental governance", "source": "Scopus", "abstract": "A qualitative policy review of port management without quantitative monitoring data."},
            {"title": "Hydrocarbon accumulation in small craft harbors and estuaries", "source": "Web of Science", "abstract": "Field measurements of diesel and surfactant concentrations across 50 recreational boats."}
        ])

    print(f"   ✅ Successfully ingested {len(df_records)} records for screening pipeline.")

    if len(df_records) == 0:
        print("   ⚠️ Warning: 0 records returned. Check your internet connection or API filters.")
        return

    # 3. Screening Phase
    print("\n[STEP 3/4] Executing Phase 1 Screening (PICO Framework)...")
    results = []
    for _, row in df_records.iterrows():
        print(f"\n   ------------------------------------------------------------")
        print(f"   🧐 Analyzing Title: {row['title']}")
        print(f"      Source Database: {row['source']}")
        
        if RUN_REAL_QUERIES:
            print(f"      🤖 [Calling Gemini 2.0 Flash API Live]...")
            scores_list, total, decision, reason, ai_note = screen_with_live_gemini(row['title'], row['abstract_text'])
            print(f"      📝 AI Extracted Note: {ai_note}")
        else:
            time.sleep(0.5)
            if "governance" in row['title'].lower():
                scores_list = [1, 0, 0, 1, 1]
                total = sum(scores_list)
                decision = "EXCLUDE"
                reason = "RULE Q3=0: Absolute exclusion (Qualitative/Policy study)."
            else:
                scores_list = [2, 2, 2, 2, 2]
                total = sum(scores_list)
                decision = "PASS"
                reason = "Meets all PICO inclusion criteria for Phase 2."

        q1, q2, q3, q4, q5 = scores_list
        print(f"      📊 PICO Scores -> Q1(Water):{q1} | Q2(Vessel):{q2} | Q3(Quant):{q3} | Q4(Oil):{q4} | Q5(Method):{q5}")
        print(f"      🧮 Cumulative Score: {total}/10")
        print(f"      🎯 Screening Verdict: {'🟢 PASS' if decision == 'PASS' else '🔴 EXCLUDE'}")
        print(f"      💡 Rationale: {reason}")

        results.append({
            "title": row['title'], "source": row['source'], 
            "q1": q1, "q2": q2, "q3": q3, "q4": q4, "q5": q5, 
            "total_score": total, "decision": decision, "reason": reason
        })

    df_results = pd.DataFrame(results)

    # 4. Save to Disk Phase
    print("\n[STEP 4/4] Finalizing Audit Trail & Artifacts...")
    if SAVE_TO_DISK:
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        out_path = os.path.join(OUTPUT_DIR, "demo_screening_results.csv")
        df_results.to_csv(out_path, index=False)
        print(f"   💾 [Disk Save Active] Report explicitly saved to:\n      `{out_path}`")
    else:
        print("   🔕 [Disk Save Disabled] Results kept in memory only.")

    print("\n" + "="*70)
    print(" 🎉 DEMO PIPELINE EXECUTION COMPLETED SUCCESSFULLY")
    print("="*70)

if __name__ == "__main__":
    run_pipeline_demo()