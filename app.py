import base64
import html
import json
import os
import re
import time
from pathlib import Path

import streamlit as st

import llm
import loan_calc
import refresh
import rules
import voice
from rag import MIN_SCORE, NOTICE_PREFIXES, Retriever, chat_reply, loan_options, personalized_plan
from user_profile import Profile

st.set_page_config(page_title="GharSaathi", page_icon="🏠")
MANIFEST = Path("data/manifest.json")

try:  # Streamlit Cloud "Secrets" -> environment variables read by llm.py / voice.py
    for _k, _v in st.secrets.items():
        if isinstance(_v, str):
            os.environ.setdefault(_k, _v)
except Exception:
    pass

_stale = [f for f, ok in [("rag.py", hasattr(Retriever, "state_docs")), ("user_profile.py", hasattr(Profile, "state_queries"))] if not ok]
if _stale:
    st.error("Some project files are out of date: " + ", ".join(_stale) + ". Copy ALL files from the latest zip into your repo, push, and reboot the app.")
    st.stop()

st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans:wght@400;600;700;800&family=Noto+Sans+Devanagari:wght@400;600;700&display=swap');
.stApp, .stApp p, .stApp li, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp button, .stApp input, .stApp textarea {font-family: 'Noto Sans', 'Noto Sans Devanagari', system-ui, sans-serif !important;}
.stApp {background: #F6FAF9;}
.block-container {max-width: 780px; padding-top: 4rem; padding-bottom: 3rem;}
h2, h3 {color: #0B4F4A; letter-spacing: -0.2px;}
/* buttons */
div.stButton > button {border-radius: 12px; font-weight: 600; padding: 0.55rem 1.1rem; transition: box-shadow .15s, transform .05s;}
div.stButton > button:hover {box-shadow: 0 2px 8px rgba(15,118,110,.18);}
div.stButton > button:active {transform: translateY(1px);}
button[kind="primary"], button[data-testid="stBaseButton-primary"] {background: #0F766E !important; border-color: #0F766E !important; color: #fff !important;}
button[kind="primary"]:hover, button[data-testid="stBaseButton-primary"]:hover {background: #115E59 !important; border-color: #115E59 !important;}
/* big choice tiles */
[class*="st-key-tile_"] button {width: 100%; min-height: 4.2rem; font-size: 1.05rem; border-radius: 16px; justify-content: flex-start; padding-left: 1.1rem; text-align: left;}
[class*="st-key-tile_"] button[kind="secondary"], [class*="st-key-tile_"] button[data-testid="stBaseButton-secondary"] {background: #fff; border: 1.5px solid #D5E3E0; color: #1F2937;}
[class*="st-key-tile_"] button[kind="secondary"]:hover, [class*="st-key-tile_"] button[data-testid="stBaseButton-secondary"]:hover {border-color: #0F766E; color: #0F766E;}
/* make other controls follow the theme even if .streamlit/config.toml is missing */
button[role="tab"][aria-selected="true"] {color: #0F766E !important;}
div[data-baseweb="tab-highlight"] {background-color: #0F766E !important;}
button[data-testid="stBaseButton-pillsActive"], button[data-testid="stBaseButton-segmented_controlActive"] {background: #CCEBE6 !important; border-color: #0F766E !important; color: #0B4F4A !important;}
/* cards */
div[data-testid="stVerticalBlockBorderWrapper"] {border-radius: 16px; background: #fff; box-shadow: 0 1px 6px rgba(15, 118, 110, 0.09);}
.gs-card {background: #fff; border: 1px solid #E3ECEA; border-left: 6px solid var(--c); border-radius: 16px; padding: 0.9rem 1.1rem 0.7rem;
          margin: 0 0 0.85rem; box-shadow: 0 1px 6px rgba(15, 118, 110, 0.09); animation: gs-fade .35s ease both;}
.gs-card-h {display: flex; align-items: center; gap: 0.55rem; font-weight: 700; font-size: 1.05rem; color: #0B4F4A; margin-bottom: 0.35rem;}
.gs-ico {display: inline-flex; align-items: center; justify-content: center; width: 1.9rem; height: 1.9rem; border-radius: 50%; background: var(--bg);}
.gs-card ul, .gs-card ol {margin: 0.2rem 0 0.4rem 1.1rem; padding: 0;} .gs-card li {margin: 0.28rem 0; line-height: 1.5;} .gs-card p {margin: 0.3rem 0; line-height: 1.5;}
.gs-cite {color: #0F766E; font-size: 0.72rem; font-weight: 600; margin-left: 1px;}
.gs-opt {--c: #16A34A; --bg: #DCFCE7;} .gs-chk {--c: #D97706; --bg: #FEF3C7;} .gs-nxt {--c: #2563EB; --bg: #DBEAFE;} .gs-st {--c: #7C3AED; --bg: #EDE9FE;}
@keyframes gs-fade {from {opacity: 0; transform: translateY(6px);} to {opacity: 1; transform: none;}}
/* header */
.gs-hero {background: linear-gradient(135deg, #0B5F59 0%, #14B8A6 100%); color: #fff; border-radius: 22px; padding: 1.4rem 1.6rem; margin-bottom: 0.7rem;
          box-shadow: 0 6px 18px rgba(15, 118, 110, 0.28);}
.gs-hero-title {font-size: 2.1rem; font-weight: 800; line-height: 1.15;}
.gs-hero-sub {opacity: 0.96; margin-top: 0.3rem; font-size: 1.04rem;}
.gs-badges {display: flex; flex-wrap: wrap; gap: 0.4rem; padding-top: 0.35rem;}
.gs-badges span {background: #E6F4F1; color: #0B4F4A; border-radius: 999px; padding: 3px 11px; font-size: 0.8rem; font-weight: 600;}
.gs-marquee {background: #FEF3C7; border: 1px solid #F59E0B; color: #92400E; border-radius: 12px; overflow: hidden;
             white-space: nowrap; margin-bottom: 0.7rem; font-weight: 600; font-size: 0.92rem;}
.gs-marquee span {display: inline-block; padding: 0.45rem 0 0.45rem 100%; animation: gs-scroll 30s linear infinite;}
.gs-marquee:hover span {animation-play-state: paused;}
@keyframes gs-scroll {from {transform: translateX(0);} to {transform: translateX(-100%);}}
.gs-car {position: relative; height: 158px; border-radius: 18px; overflow: hidden; margin: 0.2rem 0 0.7rem; box-shadow: 0 4px 14px rgba(0,0,0,.14);}
.gs-slide {position: absolute; inset: 0; display: flex; align-items: center; justify-content: space-between; gap: 1rem; padding: 0.8rem 1.4rem 1.6rem;
           background: linear-gradient(120deg, var(--b1), var(--b2)); color: #fff; opacity: 0;
           animation-name: gs-slide; animation-iteration-count: infinite; animation-timing-function: ease-in-out;}
.gs-slide-h {font-size: 1.35rem; font-weight: 800; line-height: 1.2;}
.gs-slide-p {margin-top: 0.3rem; font-size: 0.95rem; max-width: 31rem; line-height: 1.4;}
.gs-slide-src {margin-top: 0.35rem; font-size: 0.72rem; opacity: 0.85; font-style: italic;}
.gs-slide-art {height: 104px; flex: none;}
.gs-dots {position: absolute; left: 0; right: 0; bottom: 9px; display: flex; justify-content: center; gap: 6px; z-index: 3;}
.gs-dots i {display: block; width: 8px; height: 8px; border-radius: 50%; background: rgba(255,255,255,.5); animation-name: gs-dot; animation-iteration-count: infinite; animation-timing-function: step-end;}
.gs-car:hover .gs-slide, .gs-car:hover .gs-dots i {animation-play-state: paused;}
.gs-latest {display: flex; align-items: center; gap: 0.7rem; background: #FEF3C7; border: 1px solid #F5D98B; border-radius: 12px; padding: 0.55rem 0.8rem;
            font-size: 0.9rem; color: #4B3A0B; margin-bottom: 0.9rem;}
.gs-tag {background: #DC2626; color: #fff; font-weight: 700; border-radius: 8px; padding: 0.25rem 0.6rem; font-size: 0.8rem; white-space: nowrap;}
.gs-hero {position: relative; overflow: hidden;}
.gs-hero-text {position: relative; z-index: 1; max-width: 62%;}
.gs-hero-art {position: absolute; right: 0.8rem; bottom: 0; height: 92%; z-index: 0; pointer-events: none;}
.gs-pill {display: inline-block; background: rgba(255,255,255,.18); border: 1px solid rgba(255,255,255,.55); color: #fff; border-radius: 999px;
          padding: 2px 11px; font-size: 0.75rem; font-weight: 600; margin-bottom: 0.45rem;}
.gs-stephead {display: flex; align-items: center; justify-content: space-between; gap: 1rem; margin: 0 0 0.7rem;}
.gs-stephead span {font-size: 1.7rem; font-weight: 800; color: #0B4F4A; line-height: 1.2;}
.gs-stephead img {height: 66px; flex: none;}
.gs-dochead {display: flex; align-items: center; justify-content: space-between; gap: 0.8rem; font-weight: 700; color: #0B4F4A;}
.gs-dochead img {height: 44px;}
/* steps, chips, badges */
.gs-steps {display: flex; gap: 0.5rem; margin: 0.4rem 0 1rem;}
.gs-step {flex: 1; text-align: center; padding: 0.5rem 0.2rem; border-radius: 999px; background: #EAF1EF; color: #6B7280; font-weight: 600; font-size: 0.9rem;}
.gs-step span {display: inline-block; width: 1.4rem; height: 1.4rem; line-height: 1.4rem; border-radius: 50%; background: #CBD5D3; color: #fff; margin-right: 0.4rem; font-size: 0.8rem;}
.gs-step.active {background: #0F766E; color: #fff; box-shadow: 0 3px 10px rgba(15, 118, 110, .3);}
.gs-step.active span {background: #fff; color: #0F766E;}
.gs-step.done {background: #CCEBE6; color: #0F766E;}
.gs-step.done span {background: #0F766E;}
.gs-band {background: #ECFDF5; border: 1px solid #A7F3D0; color: #065F46; border-radius: 14px; padding: 0.65rem 1rem; font-weight: 700; margin-bottom: 0.4rem;}
.gs-chip {display: inline-block; background: #E6F4F1; color: #0F766E; border-radius: 999px; padding: 4px 13px; margin: 2px 6px 2px 0; font-size: 0.9rem; font-weight: 600;}
.gs-foot {text-align: center; color: #6B7280; font-size: 0.8rem; margin-top: 2rem; padding-top: 1rem; border-top: 1px solid #E3ECEA;}
@media (prefers-reduced-motion: reduce) {.gs-slide {animation: none !important;} .gs-slide:first-child {opacity: 1;} .gs-dots {display: none;} .gs-marquee {white-space: normal;} .gs-marquee span {animation: none; padding: 0.45rem 0.8rem;} .gs-card {animation: none;}}
@media (max-width: 640px) {.gs-slide-art {display: none;} .gs-car {height: 172px;} .gs-slide-h {font-size: 1.2rem;} .gs-hero-art {display: none;} .gs-hero-text {max-width: 100%;} .gs-stephead img {height: 48px;} .block-container {padding-left: 1rem; padding-right: 1rem;} .gs-hero-title {font-size: 1.65rem;} .gs-hero {padding: 1.1rem 1.2rem;}}
</style>""", unsafe_allow_html=True)

# ------------------------------------------------------------------ text
T = {
    "en": {
        "tagline": "Find out which government housing schemes may fit you, in three short steps.",
        "notice": "Unofficial guide. Answers come only from official scheme documents. Not official or financial advice; confirm with your urban local body.",
        "banner": "⚠️ For educational purposes only. GharSaathi is an unofficial guide, not a government service, and not legal, financial or official advice. Always confirm with your urban local body or the official PMAY portal before applying.",
        "place_conflict": "“{city}” is in {states} on my place list, but you chose {state}. Please check your state.",
        "confirm_state": "My state is correct", "warn_conflict": "Please fix the state, or tick the box to confirm it is correct.",
        "loan_ask_title": "Want loan suggestions?",
        "loan_ask_body": "Thinking of borrowing for a home? I can suggest loan routes from the official documents, based on your income and situation. This is general information, not financial advice. Your answers are sent to the AI services that write this guide.",
        "loan_yes": "Yes, show loan options", "loan_no": "No, thanks",
        "loan_declined": "Okay, no loan suggestions. You can change your mind anytime.",
        "loan_hint": "Thinking of a home loan? See the Loan options tab.",
        "links_title": "Official links", "link_portal": "Portal home page", "link_apply": "Apply for PMAY-U 2.0 (buy / build)", "link_arh_portal": "Apply for ARH (rental housing)",
        "link_track": "Track your application", "link_ulb": "Find your Urban Local Body (ULB list)",
        "links_note": "These open the official government portal. If a page shows the home page instead, use the portal menu.", "link_guidelines": "Scheme guidelines (PDF)",
        "link_arh": "Rental housing (ARH) page", "link_iss": "Interest subsidy (ISS) page", "link_faq": "Official FAQ",
        "band": "Income band", "band_over": "Your income is above every limit (up to ₹{top} lakh), so income-linked benefits may not apply.",
        "band_note": "Limits from the official portal, checked {checked}.",
        "good_to_know": "Good to know", "docs_title": "Documents to keep ready", "docs_note": "From the official portal's “Documents Required” page (copied Nov 2026). For rental housing (ARH), confirm the list on the ARH portal.",
        "badge1": "Official sources only", "badge2": "Hindi + English", "badge3": "Free, no sign-up",
        "foot": "Made for learning. Not a government service.",
        "pill": "Unofficial · for learning", "verified": "Documents last verified",
        "latest_tag": "📢 Latest update", "latest_new": "{label}: new version picked up on {date}.", "latest_verified": "Documents last verified: {date}.",
        "step": "Step {n} of 3", "st1": "Where", "st2": "About you", "st3": "Needs",
        "state_docs": "State documents used for {s}: {n}",
        "state_none": "No {s}-specific documents in my library yet, so this guide uses national rules. Check local rules with your urban local body.", "s1": "Where do you live?", "s2": "About you", "s3": "What do you need?",
        "state": "State / UT", "city": "City / town", "choose_state": "Choose a state first", "select": "Select...",
        "other_city": "My city/town is not listed", "type_city": "Type your city / town",
        "occ": "What work do you do?", "income": "Monthly household income (₹)", "gender": "Gender",
        "migrant": "I moved here from another city/state for work or study",
        "owns": "My family owns a pucca house anywhere in India", "employer": "My employer already provides housing",
        "need": "What do you need?", "proof": "How can you show your income?",
        "emi": "Monthly EMIs you already pay on other loans (₹)",
        "next": "Next", "back": "Back", "show": "Show me my options",
        "warn_place": "Please choose your state and city.", "warn_you": "Please choose your type of work and gender.",
        "warn_need": "Please choose what you need and how you can show income.",
        "tab_guide": "📋 Your guide", "tab_loans": "💳 Loan options", "tab_ask": "💬 Ask a question",
        "edit": "Edit answers", "restart": "Start over", "preparing": "Reading the scheme documents...",
        "generated": "Generated by", "answered": "Answered by", "sources": "Sources used", "checked": "checked",
        "emi_title": "Estimate your monthly EMI", "loan_amt": "Loan amount (₹)",
        "rate": "Interest rate % (example value; use the lender's quote)", "years": "Tenure (years)",
        "subsidy": "Upfront subsidy to deduct (₹), only what the portal/lender confirms",
        "emi_no": "EMI without subsidy", "emi_yes": "EMI with subsidy",
        "emi_share": "Total EMIs would be about **{p}** of your monthly income.",
        "emi_warn": "That is a heavy share. Lenders often look for total EMIs well under about half of income (a rule of thumb, not any one lender's rule), and a high share is risky for you too.",
        "speak_lang": "Speaking language", "read_aloud": "Read answers aloud", "mic": "🎤 Speak your question",
        "heard": "I heard this. Fix anything wrong, then press Ask (numbers matter!)", "ask": "Ask",
        "placeholder": "e.g. What documents do I need?", "searching": "Searching documents for: {q}",
        "no_hear": "Could not understand the audio: {e}",
        "translate_fail": "Hindi translation is temporarily unavailable. Please try again in a minute, or ask in English. / कृपया एक मिनट बाद फिर कोशिश करें।",
        "index_missing": "The document index is missing. Run `python refresh.py` and commit the `data/` folder, then redeploy.",
    },
    "hi": {
        "tagline": "तीन आसान चरणों में जानें कि कौन-सी सरकारी आवास योजनाएँ आपके लिए हो सकती हैं।",
        "notice": "यह अनौपचारिक मार्गदर्शक है। उत्तर केवल सरकारी योजना दस्तावेज़ों पर आधारित हैं। यह आधिकारिक या वित्तीय सलाह नहीं है; अपने नगर निकाय से पुष्टि करें।",
        "banner": "⚠️ केवल शैक्षिक उद्देश्य के लिए। GharSaathi एक अनौपचारिक मार्गदर्शक है, सरकारी सेवा नहीं, और यह कानूनी, वित्तीय या आधिकारिक सलाह नहीं है। आवेदन से पहले अपने नगर निकाय या आधिकारिक PMAY पोर्टल से पुष्टि करें।",
        "place_conflict": "मेरी सूची के अनुसार “{city}” {states} में है, लेकिन आपने {state} चुना है। कृपया अपना राज्य जाँचें।",
        "confirm_state": "मेरा राज्य सही है", "warn_conflict": "कृपया राज्य ठीक करें, या सही होने की पुष्टि के लिए बॉक्स चुनें।",
        "loan_ask_title": "क्या आप लोन के सुझाव चाहते हैं?",
        "loan_ask_body": "अगर आप घर के लिए लोन लेने की सोच रहे हैं, तो मैं आपकी आय और स्थिति के आधार पर आधिकारिक दस्तावेज़ों से लोन के रास्ते बता सकता हूँ। यह सामान्य जानकारी है, वित्तीय सलाह नहीं। आपके जवाब इस गाइड को लिखने वाली AI सेवाओं को भेजे जाते हैं।",
        "loan_yes": "हाँ, लोन विकल्प दिखाएँ", "loan_no": "नहीं, धन्यवाद",
        "loan_declined": "ठीक है, लोन के सुझाव नहीं दिखाए जाएँगे। आप कभी भी बदल सकते हैं।",
        "loan_hint": "घर के लिए लोन के सुझाव चाहिए? 'लोन के विकल्प' टैब देखें।",
        "links_title": "आधिकारिक लिंक", "link_portal": "पोर्टल का होम पेज", "link_apply": "PMAY-U 2.0 के लिए आवेदन (खरीदना / बनाना)", "link_arh_portal": "ARH के लिए आवेदन (किराये का आवास)",
        "link_track": "अपना आवेदन ट्रैक करें", "link_ulb": "अपना नगर निकाय खोजें (ULB सूची)",
        "links_note": "ये आधिकारिक सरकारी पोर्टल खोलते हैं। अगर कोई पेज होम पेज दिखाए, तो पोर्टल का मेनू इस्तेमाल करें।", "link_guidelines": "योजना दिशानिर्देश (PDF)",
        "link_arh": "किराये का आवास (ARH) पेज", "link_iss": "ब्याज सब्सिडी (ISS) पेज", "link_faq": "आधिकारिक FAQ",
        "band": "आय वर्ग", "band_over": "आपकी आय हर सीमा से ऊपर है (₹{top} लाख तक), इसलिए आय-आधारित लाभ लागू नहीं हो सकते।",
        "band_note": "सीमाएँ आधिकारिक पोर्टल से, जाँच: {checked}।",
        "good_to_know": "ध्यान दें", "docs_title": "तैयार रखने के दस्तावेज़", "docs_note": "आधिकारिक पोर्टल के “आवश्यक दस्तावेज़” पेज से (नवंबर 2026 में लिया गया)। किराये के आवास (ARH) के लिए सूची ARH पोर्टल पर दोबारा जाँचें।",
        "badge1": "केवल आधिकारिक स्रोत", "badge2": "हिन्दी + English", "badge3": "मुफ़्त, बिना साइन-अप",
        "foot": "सीखने के लिए बनाया गया। यह सरकारी सेवा नहीं है।",
        "pill": "अनौपचारिक · सीखने के लिए", "verified": "दस्तावेज़ों की अंतिम जाँच",
        "latest_tag": "📢 ताज़ा अपडेट", "latest_new": "{label}: नया संस्करण {date} को मिला।", "latest_verified": "दस्तावेज़ों की अंतिम जाँच: {date}।",
        "step": "चरण {n} / 3", "st1": "स्थान", "st2": "आप", "st3": "ज़रूरत",
        "state_docs": "{s} के राज्य-स्तरीय दस्तावेज़: {n}",
        "state_none": "{s} के लिए अभी कोई राज्य-स्तरीय दस्तावेज़ नहीं है, इसलिए यह गाइड राष्ट्रीय नियमों पर आधारित है। स्थानीय नियम अपने नगर निकाय से पूछें।", "s1": "आप कहाँ रहते हैं?", "s2": "आपके बारे में", "s3": "आपको क्या चाहिए?",
        "state": "राज्य / केंद्रशासित प्रदेश", "city": "शहर / कस्बा", "choose_state": "पहले राज्य चुनें", "select": "चुनें...",
        "other_city": "मेरा शहर सूची में नहीं है", "type_city": "अपने शहर / कस्बे का नाम लिखें",
        "occ": "आप क्या काम करते हैं?", "income": "घर की मासिक आय (₹)", "gender": "लिंग",
        "migrant": "मैं काम या पढ़ाई के लिए दूसरे शहर/राज्य से यहाँ आया/आई हूँ",
        "owns": "मेरे परिवार का भारत में कहीं भी पक्का मकान है", "employer": "मेरा नियोक्ता पहले से आवास देता है",
        "need": "आपको क्या चाहिए?", "proof": "आप अपनी आय कैसे दिखा सकते हैं?",
        "emi": "दूसरे लोन की मासिक EMI जो आप पहले से भरते हैं (₹)",
        "next": "आगे", "back": "पीछे", "show": "मेरे विकल्प दिखाएँ",
        "warn_place": "कृपया अपना राज्य और शहर चुनें।", "warn_you": "कृपया अपना काम और लिंग चुनें।",
        "warn_need": "कृपया चुनें कि आपको क्या चाहिए और आय का प्रमाण कैसे दिखाएँगे।",
        "tab_guide": "📋 आपकी गाइड", "tab_loans": "💳 लोन के विकल्प", "tab_ask": "💬 सवाल पूछें",
        "edit": "जवाब बदलें", "restart": "फिर से शुरू करें", "preparing": "योजना दस्तावेज़ पढ़े जा रहे हैं...",
        "generated": "तैयार करने वाला मॉडल", "answered": "उत्तर देने वाला मॉडल", "sources": "उपयोग किए गए स्रोत", "checked": "जाँचा गया",
        "emi_title": "अपनी मासिक EMI का अनुमान लगाएँ", "loan_amt": "लोन की राशि (₹)",
        "rate": "ब्याज दर % (उदाहरण; बैंक का कोट लें)", "years": "अवधि (वर्ष)",
        "subsidy": "घटाई जाने वाली सब्सिडी (₹), केवल जो पोर्टल/बैंक बताए",
        "emi_no": "सब्सिडी के बिना EMI", "emi_yes": "सब्सिडी के साथ EMI",
        "emi_share": "कुल EMI आपकी मासिक आय का लगभग **{p}** होगी।",
        "emi_warn": "यह बहुत ज़्यादा हिस्सा है। बैंक अक्सर कुल EMI को आय के आधे से काफ़ी कम देखना चाहते हैं (मोटा नियम, किसी एक बैंक का नहीं), और ज़्यादा हिस्सा आपके लिए भी जोखिम भरा है।",
        "speak_lang": "बोलने की भाषा", "read_aloud": "उत्तर सुनें", "mic": "🎤 अपना सवाल बोलें",
        "heard": "मैंने यह सुना। कुछ गलत हो तो ठीक करें, फिर 'पूछें' दबाएँ (अंक ज़रूरी हैं!)", "ask": "पूछें",
        "placeholder": "जैसे: मुझे कौन से दस्तावेज़ चाहिए?", "searching": "दस्तावेज़ों में खोज: {q}",
        "no_hear": "ऑडियो समझ नहीं आया: {e}",
        "translate_fail": "Hindi translation is temporarily unavailable. Please try again in a minute, or ask in English. / कृपया एक मिनट बाद फिर कोशिश करें।",
        "index_missing": "The document index is missing. Run `python refresh.py` and commit the `data/` folder, then redeploy.",
    },
}
HI = {"Factory / industrial worker": "फैक्ट्री / औद्योगिक मज़दूर", "Construction worker": "निर्माण मज़दूर",
      "Domestic / gig / informal worker": "घरेलू / गिग / असंगठित कामगार", "Student": "विद्यार्थी",
      "Salaried employee (private)": "निजी नौकरीपेशा",
      "Government employee": "सरकारी कर्मचारी", "Street vendor / rickshaw puller": "रेहड़ी-पटरी विक्रेता / रिक्शा चालक", "Self-employed / small business": "स्वरोज़गार / छोटा व्यवसाय",
      "Other": "अन्य", "Female": "महिला", "Male": "पुरुष", "Short-term rental": "अल्पकालिक किराया",
      "Long-term rental": "दीर्घकालिक किराया", "Own a house": "अपना घर लेना", "Not sure": "पक्का नहीं पता",
      "Salary slips": "वेतन पर्ची", "Bank statements only": "सिर्फ़ बैंक स्टेटमेंट",
      "Mostly cash, no proof": "ज़्यादातर नकद, कोई प्रमाण नहीं"}
OCC = ["Factory / industrial worker", "Construction worker", "Domestic / gig / informal worker", "Student",
       "Salaried employee (private)", "Government employee", "Street vendor / rickshaw puller",
       "Self-employed / small business", "Other"]
GENDER, NEED = ["Female", "Male", "Other"], ["Short-term rental", "Long-term rental", "Own a house", "Not sure"]
PROOF = ["Salary slips", "Bank statements only", "Mostly cash, no proof"]
SELECT, OTHER_CITY = "Select...", "My city/town is not listed"
STATES = ["Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat", "Haryana",
          "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya",
          "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura",
          "Uttar Pradesh", "Uttarakhand", "West Bengal", "Andaman and Nicobar Islands", "Chandigarh",
          "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Jammu and Kashmir", "Ladakh", "Lakshadweep", "Puducherry"]
DEFAULTS = dict(state=SELECT, city="", city_pick=SELECT, city_other="", occupation=None, income=15000, gender=None,
                migrant=False, owns=False, employer=False, need=None, proof=None, emi=0)


def lang() -> str:
    return st.session_state.get("lang", "en")


def t(key: str, **kw) -> str:
    s = T[lang()][key]
    return s.format(**kw) if kw else s


def L(opt):
    if opt == SELECT:
        return t("select")
    if opt == OTHER_CITY:
        return t("other_city")
    return HI.get(opt, opt) if lang() == "hi" else opt


# ------------------------------------------------------------------ data helpers
@st.cache_resource(show_spinner="Loading documents...")
def get_retriever():
    return Retriever()


@st.cache_data
def load_cities() -> dict:
    try:
        return json.loads(Path("static/cities.json").read_text(encoding="utf-8"))
    except Exception:
        return {}


@st.cache_data
def load_places() -> dict:
    try:
        return json.loads(Path("static/places.json").read_text(encoding="utf-8"))
    except Exception:
        return {}


def place_states(city: str) -> list:
    """States a place name belongs to according to the India Post directory (empty if unknown)."""
    return load_places().get(re.sub(r"[^a-z ]", "", city.lower()).strip(), [])


def last_checked() -> str:
    m = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}
    dates = [v.get("checked_at", "")[:10] for v in m.values() if v.get("checked_at")]
    return max(dates) if dates else "never"


def _submit_heard():
    st.session_state.queued = st.session_state.heard_edit
    st.session_state.heard_edit = ""
    st.session_state.mic_n = st.session_state.get("mic_n", 0) + 1  # fresh recorder for the next question


def go(step: int):
    st.session_state.step = step


PORTAL_URL = "https://pmaymis.gov.in/PMAYMIS2_2024/PmayDefault.aspx"
FAQ_URL = "https://pmaymis.gov.in/PMAYMIS2_2024/faq.html"
APPLY_URL = "https://pmaymis.gov.in/PMAYMIS2_2024/PMAY_SURVEY/EligiblityCheck.aspx"  # the portal spells it "Eligiblity"
TRACK_URL = "https://pmaymis.gov.in/pmaymis2_2024/PMAY_SURVEY/TrackApplication.aspx"
ULB_URL = "https://pmaymis.gov.in/PMAYMIS2_2024/List-of-ULB-DA.aspx"
ARH_PORTAL_URL = "https://pmaymis.gov.in/ARH/"


@st.cache_data
def source_urls() -> dict:
    try:
        return {s["id"]: s["url"] for s in json.loads(Path("sources.json").read_text(encoding="utf-8"))}
    except Exception:
        return {}


def show_links(profile):
    """Official links that go straight to the pages this person needs, not just the home page."""
    urls, need = source_urls(), profile.need.lower()
    rent, buy = "rental" in need or "not sure" in need, "own" in need or "not sure" in need
    links = []
    if rent:
        links.append((t("link_arh_portal"), ARH_PORTAL_URL))
    if buy:
        links.append((t("link_apply"), APPLY_URL))
    if rent and urls.get("arh-vertical-page"):
        links.append((t("link_arh"), urls["arh-vertical-page"]))
    if buy and urls.get("iss-vertical-page"):
        links.append((t("link_iss"), urls["iss-vertical-page"]))
    links += [(t("link_track"), TRACK_URL), (t("link_ulb"), ULB_URL)]
    if urls.get("pmay-u-2-operational-guidelines"):
        links.append((t("link_guidelines"), urls["pmay-u-2-operational-guidelines"]))
    links += [(t("link_faq"), FAQ_URL), (t("link_portal"), PORTAL_URL)]
    with st.container(border=True):
        st.markdown(f"**🔗 {t('links_title')}**")
        cols = st.columns(2)
        for n, (label, url) in enumerate(links):
            cols[n % 2].link_button(label, url)
        st.caption(t("links_note"))


@st.cache_data
def load_documents() -> dict:
    try:
        return json.loads(Path("static/portal_documents.json").read_text(encoding="utf-8"))
    except Exception:
        return {}


def show_band(profile):
    """Income band computed in code from static/scheme_rules.json, so the model cannot get it wrong."""
    d = rules.describe(profile.monthly_income * 12)
    if not d["known"]:
        return
    if d["band"]:
        text = f"{t('band')}: {d['band']}  ·  ₹{d['annual']:,}/{'year' if lang() == 'en' else 'वर्ष'}  ·  ≤ ₹{d['band_max'] / 100000:g} lakh"
    else:
        text = t("band_over", top=f"{d['top'] / 100000:g}")
    st.markdown(f"<div class='gs-band'>{html.escape(text)}</div>", unsafe_allow_html=True)
    st.caption(t("band_note", checked=d["checked"]))


def show_notes(profile):
    """A fixed, sourced note for people who want a long-term rental (ARH is designed for short stays)."""
    if "long-term" not in profile.need.lower():
        return
    n = rules.note("arh_long_term")
    if not n:
        return
    with st.container(border=True):
        st.markdown(f"**ℹ️ {t('good_to_know')}**")
        st.markdown(n[lang()])
        st.caption(" · ".join(f"[{s['label']}]({s['url']})" for s in n.get("sources", [])))


def show_documents(profile):
    doc = load_documents()
    if not doc.get("items"):
        return
    buy = "own" in profile.need.lower() or "not sure" in profile.need.lower()
    with st.container(border=True):
        st.markdown(f"<div class='gs-dochead'><span>{html.escape(t('docs_title'))}</span>{art('docs')}</div>", unsafe_allow_html=True)
        for it in doc["items"]:
            if buy or not it.get("blc_only"):
                st.markdown(f"- {it[lang()]}")
        st.caption(t("docs_note"))


@st.cache_data
def art(name: str, height: int = 0, cls: str = "") -> str:
    """An illustration from static/img/<name>.svg as an <img> tag (decorative, so no alt text)."""
    try:
        data = base64.b64encode(Path(f"static/img/{name}.svg").read_bytes()).decode()
    except Exception:
        return ""
    style = f" style='height:{height}px'" if height else ""
    return f"<img class='{cls}' alt='' aria-hidden='true' src='data:image/svg+xml;base64,{data}'{style}>"


@st.cache_data
def load_banners() -> list:
    try:
        return json.loads(Path("static/banners.json").read_text(encoding="utf-8"))
    except Exception:
        return []


def show_carousel():
    """A pure-CSS rotating banner (no JavaScript): slides come from static/banners.json; it pauses on hover and stops for reduced motion."""
    slides = [s for s in load_banners() if re.fullmatch(r"#[0-9A-Fa-f]{6}", s.get("c1", "")) and re.fullmatch(r"#[0-9A-Fa-f]{6}", s.get("c2", ""))]
    if not slides:
        return
    n, step_s = len(slides), 6
    pct = 100 / n
    css = ("@keyframes gs-slide {0% {opacity: 0; transform: translateX(24px);} @A@%, @B@% {opacity: 1; transform: none;} @C@%, 100% {opacity: 0;}}"
           "@keyframes gs-dot {0%, @D@% {background: #fff; transform: scale(1.3);} @C@%, 100% {background: rgba(255,255,255,.5); transform: none;}}"
           ".gs-slide, .gs-dots i {animation-duration: @T@s;}")
    for token, val in {"@A@": f"{pct * 0.12:.1f}", "@B@": f"{pct * 0.88:.1f}", "@C@": f"{pct:.1f}", "@D@": f"{pct - 0.1:.1f}", "@T@": str(n * step_s)}.items():
        css = css.replace(token, val)
    items = []
    for i, s in enumerate(slides):
        src = f"<div class='gs-slide-src'>{html.escape(s['source'][lang()])}</div>" if s.get("source") else ""
        items.append(f"<div class='gs-slide' style='--b1:{s['c1']};--b2:{s['c2']};animation-delay:{i * step_s}s'>"
                     f"<div><div class='gs-slide-h'>{html.escape(s['title'][lang()])}</div>"
                     f"<div class='gs-slide-p'>{html.escape(s['text'][lang()])}</div>{src}</div>{art(s['art'], cls='gs-slide-art')}</div>")
    dots = "".join(f"<i style='animation-delay:{i * step_s}s'></i>" for i in range(n))
    st.markdown(f"<style>{css}</style><div class='gs-car' role='region' aria-label='GharSaathi highlights'>{''.join(items)}"
                f"<div class='gs-dots'>{dots}</div></div>", unsafe_allow_html=True)


def show_latest():
    """Amber strip: the newest document version we picked up, and when documents were last verified."""
    try:
        m = json.loads(MANIFEST.read_text())
    except Exception:
        m = {}
    rows = [(v["changed_at"], v.get("label", k)) for k, v in m.items() if v.get("changed_at")]
    text = t("latest_verified", date=last_checked())
    if rows:
        when, label = max(rows)
        text = t("latest_new", label=label, date=when[:10]) + " " + text
    st.markdown(f"<div class='gs-latest'><span class='gs-tag'>{html.escape(t('latest_tag'))}</span><span>{html.escape(text)}</span></div>",
                unsafe_allow_html=True)


def steps_bar(step: int):
    labels = [t("st1"), t("st2"), t("st3")]
    items = "".join(
        f"<div class='gs-step {'active' if n == step else 'done' if n < step else ''}'><span>{n}</span>{html.escape(lab)}</div>"
        for n, lab in enumerate(labels, 1))
    st.markdown(f"<div class='gs-steps'>{items}</div>", unsafe_allow_html=True)


def _inline(s: str) -> str:
    s = html.escape(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    return re.sub(r"\[(\d+)\]", r"<sup class='gs-cite'>[\1]</sup>", s)


def md_to_html(body: str) -> str:
    """Tiny, safe markdown subset (bullets, numbers, bold, paragraphs). Everything is HTML-escaped first."""
    out, mode = [], None

    def close():
        nonlocal mode
        if mode:
            out.append(f"</{mode}>")
            mode = None

    for line in body.splitlines():
        s = line.strip()
        if not s:
            continue
        b, n = re.match(r"^[-*•]\s+(.*)", s), re.match(r"^\d+[.)]\s+(.*)", s)
        want = "ul" if b else "ol" if n else None
        if want != mode:
            close()
            if want:
                out.append(f"<{want}>")
                mode = want
        out.append(f"<li>{_inline((b or n).group(1))}</li>" if want else f"<p>{_inline(s)}</p>")
    close()
    return "".join(out)


def render_guide(text: str):
    """Show the guide as colour-coded cards, one per bold heading. Falls back to plain markdown."""
    parts = re.split(r"(?m)^\s*\*\*([^*\n]+?)\*\*\s*:?\s*$", text)
    if len(parts) < 3:
        st.markdown(text)
        return
    pre = parts[0].strip()
    if pre:
        first, _, rest = pre.partition("\n")
        st.markdown(f"<div class='gs-band'>{html.escape(first.strip())}</div>", unsafe_allow_html=True)
        if rest.strip():
            st.markdown(rest)
    icons, classes, note = ["✅", "⚠️", "🧭", "📍"], ["gs-opt", "gs-chk", "gs-nxt", "gs-st"], ""
    for n, i in enumerate(range(1, len(parts) - 1, 2)):
        head, body = parts[i].strip(), parts[i + 1].strip()
        m = re.search(r"(?im)^(not covered by the documents:.*)$", body)
        if m:
            note, body = m.group(1), body.replace(m.group(1), "").strip()
        k = min(n, 3)
        st.markdown(f"<div class='gs-card {classes[k]}'><div class='gs-card-h'><span class='gs-ico'>{icons[k]}</span>"
                    f"{html.escape(head)}</div>{md_to_html(body)}</div>", unsafe_allow_html=True)
    if note:
        st.caption("ℹ️ " + note)


def show_sources(chunks):
    with st.expander(t("sources")):
        for i, c in enumerate(chunks, 1):
            link = f" ([source]({c['url']}))" if c.get("url") else ""
            st.markdown(f"**[{i}]** {c.get('label', c['source'])}, p.{c['page']}, {t('checked')} {c.get('checked') or 'n/a'}{link}")


# ------------------------------------------------------------------ page header
refresh.start_background()  # at most once a day, never blocks the page
if refresh.consume_changed():
    get_retriever.clear()  # a refresh finished: reload the index next time it is needed

_pick = st.session_state.get("w_lang")  # the switch below saves its value before the script reruns
if _pick:
    st.session_state.lang = "hi" if _pick == "हिन्दी" else "en"
_banner = t("banner")
st.markdown(f"<div class='gs-marquee' role='note'><span style='animation-duration:{max(20, int(len(_banner) * 0.22))}s'>"
            f"{html.escape(_banner)}</span></div>", unsafe_allow_html=True)
st.markdown(f"<div class='gs-hero'>{art('hero', cls='gs-hero-art')}<div class='gs-hero-text'>"
            f"<span class='gs-pill'>{html.escape(t('pill'))}</span><div class='gs-hero-title'>🏠 GharSaathi</div>"
            f"<div class='gs-hero-sub'>{html.escape(t('tagline'))}</div></div></div>", unsafe_allow_html=True)
b_l, b_r = st.columns([3, 2])
b_l.markdown("<div class='gs-badges'>" + "".join(f"<span>✔ {html.escape(t(k))}</span>" for k in ("badge1", "badge2", "badge3")) + "</div>",
             unsafe_allow_html=True)
b_r.segmented_control("🌐 Language / भाषा", ["English", "हिन्दी"], default="हिन्दी" if lang() == "hi" else "English",
                      key="w_lang", label_visibility="collapsed")

A = st.session_state.setdefault("answers", dict(DEFAULTS))
step = st.session_state.get("step", 1)

# ------------------------------------------------------------------ intake wizard
if "profile" not in st.session_state:
    if step == 1:
        show_carousel()
        show_latest()
    steps_bar(step)
    with st.container(border=True):
        st.markdown(f"<div class='gs-stephead'><span>{html.escape(t('s' + str(step)))}</span>{art('s' + str(step))}</div>",
                    unsafe_allow_html=True)
        if step == 1:
            c1, c2 = st.columns(2)
            s_opts = [SELECT] + STATES
            state = c1.selectbox(t("state"), s_opts, index=s_opts.index(A["state"]) if A["state"] in s_opts else 0,
                                 key="w_state", format_func=L)
            pick, other, city = SELECT, "", ""
            if state == SELECT:
                c2.selectbox(t("city"), [t("choose_state")], disabled=True, key="w_city_wait")
            else:
                c_opts = [SELECT] + load_cities().get(state, []) + [OTHER_CITY]
                idx = c_opts.index(A["city_pick"]) if A["state"] == state and A["city_pick"] in c_opts else 0
                pick = c2.selectbox(t("city"), c_opts, index=idx, key=f"w_city_{state}", format_func=L)
                city = "" if pick == SELECT else pick
                if pick == OTHER_CITY:
                    other = st.text_input(t("type_city"), value=A["city_other"], key=f"w_city_other_{state}")
                    city = other
            A.update(state=state, city=city, city_pick=pick, city_other=other)
            known = place_states(city) if city.strip() else []
            conflict = bool(known) and state != SELECT and state not in known
            ok_key = f"w_state_ok_{state}_{city.strip().lower()}"
            if conflict:
                st.warning(t("place_conflict", city=city.strip(), states=", ".join(known), state=state))
                st.checkbox(t("confirm_state"), key=ok_key)
            if st.button(t("next"), type="primary"):
                if state == SELECT or not city.strip():
                    st.warning(t("warn_place"))
                elif conflict and not st.session_state.get(ok_key):
                    st.warning(t("warn_conflict"))
                else:
                    go(2)
                    st.rerun()
        elif step == 2:
            A["occupation"] = st.selectbox(t("occ"), OCC, key="w_occ", format_func=L,
                                           index=OCC.index(A["occupation"]) if A["occupation"] in OCC else None,
                                           placeholder=t("select"))
            A["income"] = st.number_input(t("income"), min_value=0, value=A["income"], step=1000, key="w_income")
            A["gender"] = st.pills(t("gender"), GENDER, selection_mode="single", default=A["gender"], format_func=L, key="w_gender")
            A["migrant"] = st.toggle(t("migrant"), value=A["migrant"], key="w_migrant")
            A["owns"] = st.toggle(t("owns"), value=A["owns"], key="w_owns")
            A["employer"] = st.toggle(t("employer"), value=A["employer"], key="w_employer")
            b, n = st.columns(2)
            if b.button(t("back")):
                go(1)
                st.rerun()
            if n.button(t("next"), type="primary"):
                if not A["occupation"] or not A["gender"]:
                    st.warning(t("warn_you"))
                else:
                    go(3)
                    st.rerun()
        else:
            st.markdown(f"**{t('need')}**")
            tile_cols = st.columns(2)
            for i, (opt, icon) in enumerate([("Short-term rental", "🗓️"), ("Long-term rental", "🏠"), ("Own a house", "🔑"), ("Not sure", "❓")]):
                chosen = A["need"] == opt
                if tile_cols[i % 2].button(f"{icon}  {L(opt)}" + ("  ✓" if chosen else ""), key=f"tile_need_{i}",
                                           type="primary" if chosen else "secondary"):
                    A["need"] = opt
                    st.rerun()
            A["proof"] = st.pills(t("proof"), PROOF, selection_mode="single", default=A["proof"], format_func=L, key="w_proof")
            A["emi"] = st.number_input(t("emi"), min_value=0, value=A["emi"], step=500, key="w_emi")
            b, n = st.columns(2)
            if b.button(t("back")):
                go(2)
                st.rerun()
            if n.button(t("show"), type="primary"):
                if not A["need"] or not A["proof"]:
                    st.warning(t("warn_need"))
                else:
                    st.session_state.profile = Profile(
                        A["occupation"], int(A["income"]), A["city"].strip(), A["state"], A["gender"], A["migrant"],
                        A["owns"], A["need"], A["employer"], A["proof"], int(A["emi"]))
                    st.rerun()

# ------------------------------------------------------------------ results
else:
    profile = st.session_state.profile
    chips = [f"📍 {profile.city}, {profile.state}", L(profile.occupation), f"₹{profile.monthly_income:,}", L(profile.need)]
    summary = st.container(border=True)
    with summary:
        st.markdown("".join(f"<span class='gs-chip'>{html.escape(c)}</span>" for c in chips), unsafe_allow_html=True)
        e1, e2, _ = st.columns([1.3, 1.3, 2.4])
    if e1.button(t("edit")):
        st.session_state.pop("profile", None)
        for k in [k for k in st.session_state if k.startswith(("plan_", "loans_"))] + ["history", "loan_choice"]:
            st.session_state.pop(k, None)
        go(1)
        st.rerun()
    if e2.button(t("restart")):
        keep = st.session_state.get("lang", "en")
        st.session_state.clear()
        st.session_state.lang = keep
        st.rerun()

    try:
        retriever = get_retriever()
    except FileNotFoundError:
        st.error(t("index_missing"))
        st.stop()
    if not isinstance(retriever, Retriever):  # a cached object from before an update: rebuild it
        get_retriever.clear()
        retriever = get_retriever()
    lg = lang()
    if f"plan_{lg}" not in st.session_state:
        with st.spinner(t("preparing")):
            text, src = personalized_plan(retriever, profile, lg)
            st.session_state[f"plan_{lg}"] = (text, src, llm.LAST_PROVIDER)
    st.session_state.setdefault("history", [])

    names = [t("tab_guide"), t("tab_loans"), t("tab_ask")]
    tabs = st.tabs(names)

    with tabs[0]:
        text, src, by = st.session_state[f"plan_{lg}"]
        show_band(profile)
        render_guide(text)
        docs = retriever.state_docs(profile.state)
        st.caption("📍 " + (t("state_docs", s=profile.state, n=len(docs)) if docs else t("state_none", s=profile.state)))
        st.caption(f"{t('generated')} {by}")
        show_notes(profile)
        show_documents(profile)
        if profile.wants_loan() and st.session_state.get("loan_choice") != "yes":
            st.info("💳 " + t("loan_hint"))
        show_links(profile)
        show_sources(src)

    with tabs[1]:
        if st.session_state.get("loan_choice") != "yes":
            with st.container(border=True):
                st.markdown(f"**💳 {t('loan_ask_title')}**")
                st.write(t("loan_ask_body"))
                y, n = st.columns(2)
                if y.button(t("loan_yes"), type="primary"):
                    st.session_state.loan_choice = "yes"
                    st.rerun()
                if n.button(t("loan_no")):
                    st.session_state.loan_choice = "no"
                    st.rerun()
            if st.session_state.get("loan_choice") == "no":
                st.caption(t("loan_declined"))
        else:
            if f"loans_{lg}" not in st.session_state:
                with st.spinner(t("preparing")):
                    text, src = loan_options(retriever, profile, lg)
                    st.session_state[f"loans_{lg}"] = (text, src, llm.LAST_PROVIDER)
            text, src, by = st.session_state[f"loans_{lg}"]
            with st.container(border=True):
                st.markdown(text)
            st.caption(f"{t('generated')} {by}")
            show_sources(src)
            with st.expander(t("emi_title")):
                c1, c2, c3 = st.columns(3)
                amount = c1.number_input(t("loan_amt"), min_value=0, value=800000, step=50000)
                rate = c2.number_input(t("rate"), 0.0, 30.0, 9.0, 0.1)
                years = c3.number_input(t("years"), 1, 30, 15)
                subsidy = st.number_input(t("subsidy"), min_value=0, value=0, step=10000)
                e0 = loan_calc.emi(amount, rate, years)
                e1v = loan_calc.emi(max(amount - subsidy, 0), rate, years)
                m1, m2 = st.columns(2)
                m1.metric(t("emi_no"), f"₹{e0:,.0f}")
                m2.metric(t("emi_yes"), f"₹{e1v:,.0f}", delta=f"-₹{e0 - e1v:,.0f}" if subsidy else None, delta_color="inverse")
                share = loan_calc.burden(e1v, profile.existing_emi, profile.monthly_income)
                st.write(t("emi_share", p=f"{share:.0%}"))
                if share > 0.4:
                    st.warning(t("emi_warn"))

    with tabs[-1]:
        for m in st.session_state.history:
            st.chat_message(m["role"]).markdown(m["content"])
        lang_choice = st.radio(t("speak_lang"), ["Auto", "English", "हिन्दी"], horizontal=True)
        hint = {"English": "en", "हिन्दी": "hi"}.get(lang_choice)
        speak_on = st.toggle(t("read_aloud"), value=False)
        audio = st.audio_input(t("mic"), key=f"mic_{st.session_state.get('mic_n', 0)}")
        if audio is not None:
            data = audio.getvalue()
            if st.session_state.get("audio_hash") != hash(data):  # transcribe each recording only once
                st.session_state.audio_hash = hash(data)
                try:
                    with st.spinner("..."):
                        st.session_state.heard_edit = voice.transcribe(data, hint)
                except Exception as e:
                    st.error(t("no_hear", e=e))
        if st.session_state.get("heard_edit"):
            st.text_area(t("heard"), key="heard_edit")
            st.button(t("ask"), on_click=_submit_heard, type="primary")

        debug = st.sidebar.checkbox("Debug: show match scores")
        typed = st.chat_input(t("placeholder"))  # always render the box
        q = st.session_state.pop("queued", None) or typed
        if q:
            qlang = voice.detect_lang(q)  # the answer follows the language of the question
            last_user = next((m["content"] for m in reversed(st.session_state.history) if m["role"] == "user"), "")
            try:
                search_q = voice.rewrite_query(q, qlang, profile.summary(), last_user) if (qlang == "hi" or len(q.split()) < 8) else q
            except llm.LLMUnavailable as err:
                st.caption(f"Technical details: {err}")
                st.warning(t("translate_fail"))
                st.stop()
            st.chat_message("user").markdown(q)
            if search_q != q:
                st.caption(t("searching", q=search_q))
            answer, found = chat_reply(retriever, profile, st.session_state.history, q, qlang, search_q)
            st.chat_message("assistant").markdown(answer)
            st.caption(f"{t('answered')} {llm.LAST_PROVIDER}")
            if found and not answer.startswith(NOTICE_PREFIXES):
                show_sources(found[:5])
            if debug and found:
                st.caption(f"Best match score: {found[0]['score']:.2f} (documents are used above {MIN_SCORE})")
            if speak_on:
                mp3 = voice.speak(answer, qlang)
                if mp3:
                    st.audio(mp3, format="audio/mp3")
            if not answer.startswith(NOTICE_PREFIXES):  # don't feed system notices back to the model as history
                st.session_state.history += [{"role": "user", "content": q}, {"role": "assistant", "content": answer}]

st.markdown(f"<div class='gs-foot'>{html.escape(t('notice'))}<br>{html.escape(t('verified'))}: {html.escape(last_checked())} · GharSaathi · {html.escape(t('foot'))}</div>", unsafe_allow_html=True)

# ------------------------------------------------------------------ sidebar
@st.fragment(run_every=5 if refresh.is_running() else None)  # polls every 5 s only while a check is running
def refresh_panel():
    s = refresh.status()
    if s["running"]:
        st.session_state["_was_refreshing"] = True
        st.caption(f"🔄 Checking for document updates: {s['step'] or 'starting'}...")
    elif st.session_state.pop("_was_refreshing", False):
        st.rerun()  # the check just finished: reload so new documents and dates show up
    verified = last_checked()
    st.caption(f"Documents last verified: {verified}")
    if s["error"]:
        st.caption(f"⚠️ The last check failed: {s['error']}")
    elif s["last"]:
        ago = int((time.time() - s["last"]) / 60)
        st.caption(f"Last check ended {ago} min ago. Next one in about {s['next_in_s'] / 3600:.1f} h (it starts when someone opens the app).")
        report = s["report"]
        failed = {k: v for k, v in report.items() if v.startswith(("failed", "skipped"))}
        missing = [k for k, v in failed.items() if "no copy yet" in v or v.startswith("skipped")]
        saved = [k for k in failed if k not in missing]
        if report and len(failed) == len(report):
            st.caption("⚠️ This server could not reach any of the government sites, so documents are only as recent as the last "
                       "update pushed to GitHub. Run refresh.py on your own computer, or use the scheduled job (see README).")
        else:
            if missing:
                st.caption(f"⚠️ {len(missing)} document(s) have no copy at all: {', '.join(missing)} (see Document status).")
            if saved:
                st.caption(f"ℹ️ {len(saved)} document(s) could not be re-checked online; their saved copies are being used.")
    with st.expander("Document status"):
        if not s["report"]:
            st.caption("No check has finished since the app started.")
        for doc_id, msg in sorted(s["report"].items()):
            icon = ("✅ " if msg in ("up to date", "updated") else "📎 " if msg.startswith("manual file (") else
                    "ℹ️ " if "using the saved copy" in msg else "⚠️ ")
            st.caption(f"{icon}{doc_id}: {msg}")


with st.sidebar:
    refresh_panel()
    if st.button("Check for updates now"):
        refresh.start_background(now=True)
        st.rerun()
_found = [p.name for p in llm.PROVIDERS.values() if p.enabled]
st.sidebar.caption("LLM keys found: " + (", ".join(_found) if _found else "none (add them in Settings → Secrets)"))
