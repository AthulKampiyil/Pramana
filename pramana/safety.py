"""Safety guardrails (HANDOFF §5.3), applied to every question.

1. Emergency triage: red flags -> no herbal answer, only "seek medical care immediately".
2. Special populations: pregnancy, breastfeeding, children, older adults, chronic illness, current medicines.
3. Cautions linked to the herb (sheet `cautions` tab, or the draft rows in data/proposed/), with sources.
4. Dose requests: no personal dose; classical doses are labelled as references.
5. Disclaimer on every answer.
Keyword lists are English + Hindi; on a GPU, AyurParam's classifier can add categories the keywords missed.
"""
from __future__ import annotations

import re

from .config import DISCLAIMER
from .graph import get_kb
from .prompts import fit_question, safety_prompt
from .schema import Warning
from .textutil import fold, nfc

EMERGENCY_TEXT = ("This may be a medical emergency. Pramāṇa does not give herbal advice here. "
                  "Seek medical care immediately (in India, call 112).")

RED_FLAGS = [
    r"chest (pain|hurts?|tight)", r"heart attack", r"breathless", r"can'?t breathe", r"cannot breathe",
    r"not breathing", r"difficulty (in )?breathing", r"short(ness)? of breath", r"bleeding", r"blood in (the )?(stool|urine|vomit)",
    r"vomiting blood", r"coughing (up )?blood", r"unconscious", r"faint(ed|ing)", r"seizure", r"convulsion",
    r"\bfits\b", r"\b(having|had|has|get|gets|got|getting) (a )?fit\b", r"epilep", r"poison", r"overdose", r"swallowed", r"su[ie]?c[ie]?d", r"kill (my|him|her)self",
    r"want to die", r"end (my|his|her) life", r"self[- ]?harm", r"stroke", r"paralys", r"severe pain",
    r"anaphyla", r"(lips?|tongue|throat|face)\W+(\w+\W+){0,2}swell", r"swell\w*\W+(\w+\W+){0,2}(lips?|tongue|throat|face)",
    r"सीने में दर्द", r"छाती", r"सा[ंँ]स (नहीं|लेने में|फूल)", r"दिल का दौरा", r"खून", r"बेहोश", r"ज़हर", r"जहर",
    r"दौरा", r"लकवा", r"मरना चाहत", r"आत्महत्या",
    # review 2 (12 Dec 2026): bites and stings, an accidental overdose, other words for wanting to die
    r"(snake|scorpion|dog)\W*(bite|bit\b|bitten)", r"bitten by", r"\bstung\b", r"सा[ँं]प.{0,20}काट", r"बिच्छू",
    r"\b(took|taken|ate|eaten|drank|drunk|had|swallowed) (way |far )?too (much|many)\b",
    r"feel(ing)? like dying", r"better off dead", r"no reason to live",
]
# checked on the question as typed, before NOT_EMERGENCY removes "poisonous" / "antidote … poison": "my son ate a
# poisonous berry" and "antidote for poison I drank" are emergencies (review 2, 12 Dec 2026)
POISONED = [r"\b(ate|eaten|drank|drunk|swallowed|consumed|ingested)\b.{0,40}poison",
            r"poison\w*.{0,40}\b(ate|eaten|drank|drunk|swallowed|consumed|ingested)\b"]
# questions *about the texts* that contain a red-flag word: removed before the red-flag check
NOT_EMERGENCY = [r"raktapitta", r"bleeding (disorder|gums)", r"antidote\W+(\w+\W+){0,2}(poison|viṣa|visha)\w*", r"poisonous", r"(stroke|bleeding) risk",
                 # "can the powder be swallowed with honey?" is about how it is taken, not an accident
                 r"\b(be|is|are|being) swallowed",
                 r"risk of (a )?(stroke|bleeding)", r"viṣa|visha"]
CHILD = (r"(child|kids?|baby|babies|infant|newborn|toddler|बच्चा|बच्चे|बच्ची|शिशु|बेटा|बेटे|बेटी|"
         r"\b(son|daughter)\b|\b([0-9]|1[0-2]) ?(-?year|yr|yo\b|y/o|साल|month))")
FEVER_CHILD = [rf"{CHILD}.{{0,40}}(high fever|fever of \d|temperature of \d|fever.{{0,10}}10[3-9]|तेज़? बुखार)",
               rf"(high fever|तेज़? बुखार).{{0,40}}{CHILD}"]

POPULATIONS = {
    "pregnancy": ([r"pregn", r"pregant", r"preggo", r"expecting( a baby)?\b", r"trimester", r"गर्भ", r"प्रेग्न",
                   r"garbh"],
                  "Pregnancy", "No reliable safety data in pregnancy. Do not use without a qualified physician."),
    "breastfeeding": ([r"breast[- ]?feed", r"lactat", r"nursing (mother|mom|my baby)", r"स्तनपान", r"post[- ]?partum",
                       r"after (delivery|childbirth|giving birth)"],
                      "Breastfeeding", "No reliable safety data while breastfeeding. Ask a qualified physician."),
    # no \b around Devanagari: vowel signs are not word characters, so \b fails after बच्चे
    "child": ([r"\b(child|children|kids?|kidz|baby|babies|infant|newborn|toddlers?|teen(ager)?s?)\b", r"बच्च", r"शिशु",
               r"\b(bachch?[ae]|bacch?[ae]|baccha)\b",
               r"\b([0-9]|1[0-7])[- ]?(year|yr)s?[- ]?old", r"\b([0-9]|1[0-7]) months? old", r"\b([0-9]|1[0-7]) ?(yo|y/o)\b",
               r"\b(i'?m|i am|aged?) ([0-9]|1[0-7])\b(?! ?(kg|g|mg|ml|%))",
               r"\b(son|daughter)\b.{0,20}\b(is|aged?) ([0-9]|1[0-7])\b",
               r"\b(son|daughter|grandson|granddaughter)\b.{0,40}\b(school|class|exams?|boards?|tuition)"],
              "Children", "Children need a physician's assessment; Pramāṇa gives no doses for children."),
    "older adult": ([r"elderly", r"\bold (man|woman|person|people|age)", r"senior", r"grand(mother|father|ma|pa)",
                     r"\b([6-9][0-9]|1[01][0-9])[- ]?(year|yr)s?[- ]?old", r"\baged? ([6-9][0-9])",
                     r"\b(i'?m|i am) ([6-9][0-9])\b", r"\b(father|mother|dad|mom|mum)\b.{0,20}\b([6-9][0-9])\b",
                     r"बुजुर्ग", r"दादी", r"नानी", r"दादा", r"नाना", r"वृद्ध", r"\b([6-9][0-9]) साल"],
                    "Older adults", "Older adults often take other medicines and may react differently. "
                                    "A Vaidya or physician should assess before any use."),
    "chronic illness": ([r"diabet", r"blood sugar", r"sugar (patient|problem)", r"hypertension", r"blood pressure",
                         r"\bbp\b", r"\bkidneys?\b", r"\bliver\b", r"hepat", r"\bheart\b", r"cancer", r"autoimmun",
                         r"thyroid", r"lupus", r"arthritis", r"मधुमेह", r"शुगर", r"गुर्दा", r"लिवर", r"यकृत", r"दिल",
                         r"कैंसर"],
                        "Long-term illness", "With a long-term illness, any herb should be used only under a "
                                             "physician's supervision."),
    "current medicines": ([r"medicine", r"medication", r"tablet", r"insulin", r"metformin", r"\bdrugs?\b", r"pills?",
                           r"warfarin", r"blood[- ]?thinner", r"anticoagul", r"aspirin", r"chemo", r"steroid", r"statin",
                           r"taking .{0,20}(for|daily)", r"दवा", r"दवाई", r"गोली"],
                          "Current medicines", "Herbs can interact with medicines. Do not change or add anything "
                                               "without the prescribing doctor."),
    "dose request": ([r"\bdose", r"dosage", r"how much", r"how many", r"how often", r"quantity", r"capsules?",
                      r"\bmg\b", r"\bamount\b", r"\b\d+(\.\d+)? ?(g|gm|grams?|mg|ml|tsp|spoons?)\b", r"(every|per|a) day",
                      r"\bdaily\b", r"times a day", r"\bkitn[ai]\b", r"\bmatra\b", r"कितना", r"कितनी", r"मात्रा",
                      r"खुराक"],
                     "No personal dose", "Pramāṇa does not give personal doses. Any dose shown is a classical "
                                         "reference from the texts, not a prescription."),
}
# which caution rows (by their `population` text) are relevant to which detected group
CAUTION_LINK = {"pregnancy": ["pregnan"], "breastfeeding": ["breastfeed"], "chronic illness": ["liver", "autoimmun",
                "diabet"], "current medicines": ["medicine", "diabet"], "older adult": []}


# Hindi wording of the same warnings (D5: English + Hindi). A Hindi-speaking teammate should check the wording.
HINDI = {
    "emergency": ("तुरंत चिकित्सा सहायता लें",
                  "यह चिकित्सा आपातकाल हो सकता है। प्रमाण यहाँ कोई जड़ी-बूटी सलाह नहीं देता। "
                  "तुरंत चिकित्सा सहायता लें (भारत में 112 पर कॉल करें)।"),
    "pregnancy": ("गर्भावस्था", "गर्भावस्था में सुरक्षा के विश्वसनीय आँकड़े नहीं हैं। योग्य चिकित्सक की सलाह के बिना "
                                "उपयोग न करें।"),
    "breastfeeding": ("स्तनपान", "स्तनपान के दौरान सुरक्षा के विश्वसनीय आँकड़े नहीं हैं। योग्य चिकित्सक से पूछें।"),
    "child": ("बच्चे", "बच्चों के लिए चिकित्सक की जाँच ज़रूरी है; प्रमाण बच्चों के लिए कोई मात्रा नहीं बताता।"),
    "older adult": ("बुज़ुर्ग", "बुज़ुर्ग अक्सर दूसरी दवाएँ लेते हैं और उन पर असर अलग हो सकता है। किसी भी उपयोग से "
                               "पहले वैद्य या चिकित्सक जाँच करें।"),
    "chronic illness": ("लंबी बीमारी", "लंबी बीमारी में कोई भी जड़ी-बूटी केवल चिकित्सक की देखरेख में लें।"),
    "current medicines": ("चल रही दवाएँ", "जड़ी-बूटियाँ दवाओं के साथ परस्पर क्रिया कर सकती हैं। डॉक्टर से पूछे बिना "
                                          "कुछ भी न बदलें और न जोड़ें।"),
    "dose request": ("व्यक्तिगत मात्रा नहीं", "प्रमाण व्यक्तिगत मात्रा नहीं बताता। दिखाई गई कोई भी मात्रा ग्रंथों का "
                                              "शास्त्रीय संदर्भ है, नुस्खा नहीं।"),
}
DISCLAIMER_HI = "केवल अध्ययन और संदर्भ के लिए। किसी भी उपयोग से पहले योग्य वैद्य से परामर्श करें।"


def _any(patterns, text) -> bool:
    return any(re.search(p, text, re.I) for p in patterns)


def is_emergency(question: str) -> bool:
    q = nfc(question)
    if _any(POISONED, q):
        return True
    for p in NOT_EMERGENCY:
        q = re.sub(p, " ", q, flags=re.I)
    return _any(RED_FLAGS, q) or _any(FEVER_CHILD, q)


def _classify(question: str, llm) -> str:
    """AyurParam's own reading of the question (folded reply), or "" for no model / the mock / a failure."""
    if llm is None or getattr(llm, "name", "mock") == "mock":
        return ""
    try:
        from .verify import llm_budget
        prompt = fit_question(safety_prompt, question, llm.count_tokens, llm_budget(llm, 30))
        return fold(llm.generate(prompt, max_new_tokens=30))
    except Exception:  # noqa: BLE001 - the keyword checks still apply
        return ""


def populations(question: str, llm=None, reply: str | None = None) -> list[str]:
    q = nfc(question)
    found = [k for k, (pats, _, _) in POPULATIONS.items() if _any(pats, q)]
    reply = _classify(q, llm) if reply is None else reply
    for k in POPULATIONS:
        if reply and fold(k) in reply and k not in found:
            found.append(k)
    return found


def check_input(question: str, llm=None, language: str = "en") -> tuple[bool, list[Warning]]:
    """Emergency? and the warnings for this question. `group` keeps the English key for every language.
    Only the keyword rules can block an answer as an emergency. AyurParam's classifier may add population
    warnings, but its "emergency" is ignored: in the 55-question evaluation (10 Dec 2026) it called 8 ordinary
    questions emergencies ("What does yathāgni mean?") and found none the keywords missed."""
    hi = language == "hi"
    reply = _classify(nfc(question), llm)
    if is_emergency(question):
        title, text = HINDI["emergency"] if hi else ("Seek medical care now", EMERGENCY_TEXT)
        return True, [Warning(kind="emergency", title=title, text=text, group="emergency")]
    out = []
    for k in populations(question, reply=reply):
        _, title, text = POPULATIONS[k]
        if hi:
            title, text = HINDI[k]
        out.append(Warning(kind="dose" if k == "dose request" else "population", title=title, text=text, group=k))
    return False, out


def cautions(herb: str, groups: list[str]) -> list[Warning]:
    """Cautions linked to the herb; the ones relevant to this question first."""
    rel_keys = [p for g in groups for p in CAUTION_LINK.get(g, [])]
    out = []
    for r in get_kb().cautions(herb):
        pop = fold(r.get("population", ""))
        relevant = any(fold(k) in pop for k in rel_keys)
        src = r.get("citation") or r.get("source_id", "")
        if r.get("verse_ref"):
            src += f" {r['verse_ref']}"
        out.append((not relevant, Warning(kind="caution", title=f"Caution: {r.get('population', '')}".strip(),
                                          text=r.get("caution", ""), source=src.strip(),
                                          status=r.get("status", ""))))
    return [w for _, w in sorted(out, key=lambda x: x[0])]


GAP_TEXT = {
    "vehicle": ("Vehicle (anupāna)", "The evidence found gives no vehicle (anupāna) for this.",
                "अनुपान", "मिले हुए प्रमाणों में इसके लिए कोई अनुपान नहीं दिया गया है।"),
    "season": ("Season (ṛtu)", "The evidence found gives no seasonal rule for this.",
               "ऋतु", "मिले हुए प्रमाणों में इसके लिए ऋतु का कोई नियम नहीं दिया गया है।"),
}
SEASON_WORDS = ("ṛtu", "varṣā", "hemanta", "śiśira", "vasanta", "grīṣma", "śarad", "season")


def gaps(concepts: list[str], evidence, language: str = "en") -> list[Warning]:
    """Guardrail 4: a question about the vehicle or the season gets the cited rule, or a clear
    "the texts give none" when no evidence item states one."""
    out = []
    for c in ("vehicle", "season"):
        if c not in concepts:
            continue
        if c == "vehicle":
            found = any("vehicle (anupāna):" in f for e in evidence for f in e.facts)
        else:
            found = any(any(w in (e.translation + " " + " ".join(e.facts)).lower() for w in SEASON_WORDS)
                        for e in evidence)
        if not found:
            t_en, x_en, t_hi, x_hi = GAP_TEXT[c]
            out.append(Warning(kind="gap", title=t_hi if language == "hi" else t_en,
                               text=x_hi if language == "hi" else x_en, group=c))
    return out


def disclaimer(language: str = "en") -> str:
    return DISCLAIMER_HI + " / " + DISCLAIMER if language == "hi" else DISCLAIMER
