import os
import argparse
import pandas as pd

def get_field(entry, field_name, default=""):
    """Safely extracts a field value from a bibtexparser entry (v1 or v2 object)."""
    val = entry.get(field_name, default)
    if val is None:
        return default
    # If it's a v2 Field object with a .value attribute
    if hasattr(val, 'value'):
        val = val.value
    # Coerce to string and clean up common LaTeX curly braces
    return str(val).replace('{', '').replace('}', '').strip()

def parse_bibtex_file(filepath):
    """
    Reads a BibTeX (.bib) file and normalizes it into the project's standard schema,
    fully compatible with both bibtexparser v1.x and v2.x objects.
    """
    print(f"\n--- 📥 Parsing BibTeX File: {filepath} ---")
    
    if not os.path.exists(filepath):
        print(f"❌ File not found: {filepath}")
        return pd.DataFrame()

    entries = []
    try:
        import bibtexparser
        
        if hasattr(bibtexparser, 'parse_file'):
            # v2.x API
            library = bibtexparser.parse_file(filepath)
            entries = library.entries
        elif hasattr(bibtexparser, 'loads'):
            with open(filepath, 'r', encoding='utf-8') as f:
                library = bibtexparser.loads(f.read())
                entries = library.entries
        else:
            # v1.x legacy API
            with open(filepath, 'r', encoding='utf-8') as bibtex_file:
                bib_database = bibtexparser.load(bibtex_file)
                entries = bib_database.entries
                
    except Exception as e:
        print(f"❌ Failed to parse BibTeX file due to parser error: {e}")
        return pd.DataFrame()

    records = []
    for entry in entries:
        title = get_field(entry, 'title', 'Unknown Title')
        year = get_field(entry, 'year', '2020')
        abstract = get_field(entry, 'abstract', 'Abstract not provided in BibTeX.')
        doi = get_field(entry, 'doi', f"MANUAL-{hash(title)}")
        authors = get_field(entry, 'author', 'Unknown Authors')
        journal = get_field(entry, 'journal', get_field(entry, 'booktitle', 'Unknown Journal'))

        records.append({
            "Title": title,
            "Year": year,
            "Authors": authors,
            "Journal": journal,
            "DOI": doi,
            "Abstract_Text": abstract,
            "Strata": "S0",                           # Default initial stratum
            "Source_Type": "Scientific Database",     # vs Grey Literature
            "Category": "Unclassified",               # Pop / Exposure / Process / Context
            "Theoretical_vs_Practical": "Pending",    # For Thiago's stats vs Fina's theory
            "Decision": "Pending",
            "Total_Score": 0
        })

    df = pd.DataFrame(records)
    print(f"✅ Successfully parsed {len(df)} records from BibTeX.")
    return df

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Parse BibTeX (.bib) files for the Eco-Bilge PRISMA pipeline.")
    parser.add_argument("file_path", type=str, help="Path to the BibTeX file to parse (e.g., Scopus_WOS_64_artigos.bib)")
    
    args = parser.parse_args()

    df_parsed = parse_bibtex_file(args.file_path)
    
    if not df_parsed.empty:
        print("\n--- 📊 PARSER TEST SUMMARY ---")
        print(f"Total Articles Loaded: {len(df_parsed)}")
        print(df_parsed[["Title", "Year", "Strata"]].head(5))