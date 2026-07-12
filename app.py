import streamlit as st
import datetime
from flights_nlp import parse
from flights_nlp.parser import _detect_language, _get_nlp

# Setup page config
st.set_page_config(
    page_title="flights-nlp Dashboard",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom premium styling
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;800&family=Space+Grotesk:wght@400;700&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Outfit', sans-serif;
    }
    
    h1, h2, h3 {
        font-family: 'Space Grotesk', sans-serif;
        font-weight: 700;
        background: linear-gradient(135deg, #00FFCC 0%, #0077FF 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }
    
    .stTextArea textarea {
        font-size: 1.15rem !important;
        border-radius: 12px !important;
        border: 2px solid #334466 !important;
        background-color: #0E1626 !important;
        color: #E2E8F0 !important;
        transition: all 0.3s ease;
    }
    .stTextArea textarea:focus {
        border-color: #00FFCC !important;
        box-shadow: 0 0 10px rgba(0, 255, 204, 0.2) !important;
    }
    
    .metric-card {
        background: linear-gradient(135deg, #111A2E 0%, #0A101D 100%);
        border: 1px solid #1E2D4A;
        border-radius: 16px;
        padding: 20px;
        margin-bottom: 16px;
        box-shadow: 0 4px 20px rgba(0,0,0,0.15);
        transition: transform 0.2s ease, border-color 0.2s ease;
    }
    .metric-card:hover {
        transform: translateY(-2px);
        border-color: #00FFCC;
    }
    .metric-title {
        color: #94A3B8;
        font-size: 0.85rem;
        text-transform: uppercase;
        letter-spacing: 1.5px;
        font-weight: 600;
        margin-bottom: 8px;
    }
    .metric-value {
        color: #F8FAFC;
        font-size: 1.6rem;
        font-weight: 700;
    }
    .metric-sub {
        color: #00FFCC;
        font-size: 0.9rem;
        margin-top: 4px;
        font-weight: 500;
    }
    
    .badge-label {
        display: inline-block;
        padding: 4px 8px;
        border-radius: 6px;
        font-size: 0.75rem;
        font-weight: 600;
        margin-right: 6px;
    }
    .badge-gpe { background-color: rgba(0, 255, 204, 0.15); color: #00FFCC; border: 1px solid rgba(0, 255, 204, 0.3); }
    .badge-date { background-color: rgba(255, 170, 0, 0.15); color: #FFAA00; border: 1px solid rgba(255, 170, 0, 0.3); }
    .badge-quantity { background-color: rgba(0, 119, 255, 0.15); color: #0077FF; border: 1px solid rgba(0, 119, 255, 0.3); }
</style>
""", unsafe_allow_html=True)

# Predefined bulk test cases dictionary
BULK_TEST_CASES = {
    "Custom Sandbox": "",
    "Case 1: Specific airports (EN)": "I want to fly from Tokyo Haneda to Sapporo Chitose tomorrow and come back next Monday for 2 adults and 1 kid",
    "Case 2: Reverse route (EN)": "Any flights leaving London for New York on July 20?",
    "Case 3: Spaceless words (EN)": "Tokyo Sapporo round trip tomorrow returning July 18",
    "Case 4: Passengers first (EN)": "flight for 3 people tomorrow to Osaka from Tokyo",
    "Case 5: Dash separators (EN)": "HND - CTS next Tuesday",
    "Case 6: Japanese particles (JA)": "東京羽田から新千歳まで来週の月曜発、帰りはその2日後、大人2名と幼児1名",
    "Case 7: Parentheses (JA)": "大阪(伊丹)から福岡へ明日片道",
    "Case 8: Conversational (JA)": "来週月曜に東京から札幌へ行く便を大人2名分予約したいです",
    "Case 9: Kanji numbers (JA)": "東京から大阪まで、大人が一人、子供が二人で、7/20から一週間の予定です",
    "Case 10: Multi-sentences (JA)": "7月20日に東京を出発して札幌に向かいます。帰りは7月25日です。",
    "Case 11: Route 'to X from Y' (EN)": "Book a flight to Osaka from London next Friday, returning two weeks later for 2 adults",
    "Case 12: Specific airport name (EN)": "I need to get from JFK to Heathrow tomorrow",
    "Case 13: Between route (EN)": "flights between Tokyo and Osaka tomorrow",
    "Case 14: Flying out of (EN)": "flying out of HND to CTS",
    "Case 15: Destination first (EN)": "one way ticket to New York from Paris tomorrow",
    "Case 16: Japanese relative return (JA)": "札幌から東京へ7月20日に行って、1週間後に戻ります",
    "Case 17: Airport suffix (JA)": "羽田空港から新千歳空港まで、大人一名と子供二名で、明日片道の便を探してください",
    "Case 18: Relative offset '再来週' (JA)": "関西国際空港から福岡まで来週金曜日出発。帰りは再来週の月曜日。",
    "Case 19: Date with year slash (EN)": "CTS to HND on 2026/07/20",
    "Case 20: Split sentence return (EN)": "I want to fly from Tokyo to Sapporo tomorrow. Return date is 7/25",
    "Case 21: Multiple dates/sentences (EN)": "Departing London on July 15 and arriving in Tokyo. Returning on August 1st. 1 adult 1 infant.",
    "Case 22: Minimal Japanese (JA)": "東京 札幌 往復 7/20 7/27",
    "Case 23: Transit via keyword (JA)": "大阪発、羽田経由、新千歳行き。明日出発。大人1人。",
    "Case 24: Dashed MAC codes (EN)": "TYO-OSA tomorrow",
    "Case 25: Continuous passenger (JA)": "東京から大阪明日大人二人",
}

# Sidebar Setup
st.sidebar.markdown("## ⚙️ Configuration")

# Selection of Reference Date
ref_date = st.sidebar.date_input(
    "Reference Date (Today)",
    value=datetime.date(2026, 7, 11),
    help="Relative dates like 'tomorrow' will be computed relative to this date."
)


# Load a bulk test case
selected_test = st.sidebar.selectbox(
    "Predefined Test Selector",
    options=list(BULK_TEST_CASES.keys()),
    index=0,
    help="Select a predefined query from our test suite to populate the sandbox."
)

# Populate input text
query_val = BULK_TEST_CASES[selected_test]

# Main Area Header
st.markdown("# ✈️ flights-nlp Playground")
st.markdown("Analyze natural-language flight search strings in English and Japanese into structured API parameters.")
st.write("---")

# Sandbox text input
query_input = st.text_area(
    "Enter flight query:",
    value=query_val if query_val else "Tokyo to Sapporo next week 3 adults",
    placeholder="e.g., Tokyo to Osaka next Monday 2 adults...",
    height=100
)

# Run Query Action
if query_input:
    try:
        # Run parsing engine
        ref_d = datetime.date(ref_date.year, ref_date.month, ref_date.day)
        result = parse(query_input, reference_date=ref_d)
        
        st.markdown("### 📊 Resolution Results")
        
        # Display cards
        c1, c2, c3 = st.columns(3)
        
        with c1:
            origin_display = f"{result.origin}"
            if result.origin_city_code:
                origin_display += f" ({result.origin_city_code})"
            dest_display = f"{result.destination}"
            if result.destination_city_code:
                dest_display += f" ({result.destination_city_code})"
                
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-title">✈️ Route</div>
                <div class="metric-value">{origin_display} → {dest_display}</div>
                <div class="metric-sub">
                    Origin IATAs: {', '.join(result.origin_iata) if result.origin_iata else '—'}<br/>
                    Dest IATAs: {', '.join(result.destination_iata) if result.destination_iata else '—'}
                </div>
            </div>
            """, unsafe_allow_html=True)
            
        with c2:
            dep_date_str = result.departure_date.strftime("%Y-%m-%d") if result.departure_date else "—"
            ret_date_str = result.return_date.strftime("%Y-%m-%d") if result.return_date else "—"
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-title">📅 Schedule ({result.trip_type.replace('_', ' ').title()})</div>
                <div class="metric-value">{dep_date_str}</div>
                <div class="metric-sub">Return: {ret_date_str}</div>
            </div>
            """, unsafe_allow_html=True)
            
        with c3:
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-title">👥 Passengers</div>
                <div class="metric-value">{result.adults} Adults</div>
                <div class="metric-sub">Children: {result.children} | Infants: {result.infants}</div>
            </div>
            """, unsafe_allow_html=True)
            
        # JSON and details tabs
        t1, t2 = st.tabs(["📄 Serialized Output", "🔍 Pipeline Inspector (spaCy)"])
        
        with t1:
            st.json(result.to_dict())
            
        with t2:
            # Language details
            detected_lang = _detect_language(query_input)
            nlp = _get_nlp(detected_lang)
            doc = nlp(query_input)
            
            st.markdown(f"**Detected Pipeline Language:** `{detected_lang.upper()}`")
            
            # NER Entities
            st.markdown("##### Detected Entities (NER)")
            if doc.ents:
                cols = st.columns(len(doc.ents) if len(doc.ents) < 5 else 4)
                for index, ent in enumerate(doc.ents):
                    badge_class = "badge-gpe"
                    if ent.label_ in ["DATE", "TIME"]:
                        badge_class = "badge-date"
                    elif ent.label_ in ["CARDINAL", "QUANTITY"]:
                        badge_class = "badge-quantity"
                    
                    with cols[index % 4]:
                        st.markdown(f"""
                        <div style="background-color: #111A2E; border: 1px solid #1E2D4A; border-radius: 8px; padding: 10px; margin-bottom: 8px;">
                            <span class="badge-label {badge_class}">{ent.label_}</span>
                            <strong>{ent.text}</strong>
                        </div>
                        """, unsafe_allow_html=True)
            else:
                st.info("No entities detected directly by spaCy NER.")
                
            # Tokens table
            st.markdown("##### Dependency & POS Tokens")
            html_rows = []
            for t in doc:
                html_rows.append(
                    f"<tr style='border-bottom: 1px solid #1E2D4A;'>"
                    f"<td style='padding: 8px;'><strong>{t.text}</strong></td>"
                    f"<td style='padding: 8px;'><span style='background-color: rgba(0, 255, 204, 0.15); color: #00FFCC; padding: 2px 6px; border-radius: 4px; font-size: 0.8rem;'>{t.pos_}</span></td>"
                    f"<td style='padding: 8px;'><code>{t.tag_}</code></td>"
                    f"<td style='padding: 8px;'>{t.head.text}</td>"
                    f"<td style='padding: 8px;'><code>{t.dep_}</code></td>"
                    f"</tr>"
                )
            
            st.markdown(f"""
            <table style="width: 100%; border-collapse: collapse; margin-top: 10px; background-color: #0E1626; border: 1px solid #1E2D4A; border-radius: 8px;">
                <thead>
                    <tr style="background-color: #111A2E; border-bottom: 2px solid #1E2D4A; text-align: left;">
                        <th style="padding: 10px; color: #94A3B8; font-size: 0.85rem; text-transform: uppercase;">Token</th>
                        <th style="padding: 10px; color: #94A3B8; font-size: 0.85rem; text-transform: uppercase;">POS Tag</th>
                        <th style="padding: 10px; color: #94A3B8; font-size: 0.85rem; text-transform: uppercase;">Detailed Tag</th>
                        <th style="padding: 10px; color: #94A3B8; font-size: 0.85rem; text-transform: uppercase;">Dep Head</th>
                        <th style="padding: 10px; color: #94A3B8; font-size: 0.85rem; text-transform: uppercase;">Relation</th>
                    </tr>
                </thead>
                <tbody>
                    {"".join(html_rows)}
                </tbody>
            </table>
            """, unsafe_allow_html=True)
            
    except Exception as e:
        st.error(f"❌ Failed to parse query: {type(e).__name__} — {e}")
else:
    st.info("Please enter a query above or choose a case study in the sidebar to run analysis.")
