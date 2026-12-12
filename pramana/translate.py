"""Hindi answers (decision 6 Dec 2026): AyurParam answers in English, verify.py checks the English, then each
sentence is translated to Hindi here. The English that was checked stays with every sentence (`Sentence.text_en`).

The translation itself is not checked against the sources, so it is guarded: a translation that adds a number
(a dose?), adds a negation or restriction the English does not have, contains no Devanagari, or runs far longer
than the English is not shown; the English sentence is shown instead, with the reason in `translation_note`.
"""
from __future__ import annotations

import re

from .llm import estimate_tokens
from .prompts import translate_prompt
from .schema import Sentence
from .textutil import has_devanagari
from .verify import NOT_FOUND, QUALIFIERS, _only_not_found

# Fixed wording for the "not in the texts" sentence, so it is never left to the model.
# A Hindi-speaking teammate should check the wording (as for safety.HINDI).
NOT_FOUND_HI = "यह प्रमाण में उपलब्ध ग्रंथों में नहीं मिला।"

DEV_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
_NL, _NR = r"(?<![ऀ-ॿ])", r"(?![ऀ-ॿ])"   # whole Devanagari word (\b fails after a vowel sign)
# "मत लें" / "न लें" (do not take) and "बचें" (avoid) are negations too (review 2, 12 Dec 2026)
HI_QUALIFIERS = re.compile(rf"नहीं|केवल|सिर्फ़?|बिना|वर्जित|हानिकारक|बच[ेंना]|{_NL}(?:मत|न|ना){_NR}")
# Hindi number words and dose units: "दो चम्मच" (two spoons) added to "taken with honey" is a dose the English
# never gave (review 2, 12 Dec 2026). एक is left out: it is also the article "a".
HI_NUMBERS = {"दो": "2", "तीन": "3", "चार": "4", "पाँच": "5", "पांच": "5", "छह": "6", "छः": "6", "सात": "7",
              "आठ": "8", "नौ": "9", "दस": "10", "बीस": "20", "सौ": "100", "आधा": "½", "आधी": "½", "आधे": "½",
              "दुगना": "2", "दोगुना": "2"}
HI_NUMBER = re.compile(rf"{_NL}({'|'.join(HI_NUMBERS)}){_NR}")
HI_UNITS = re.compile(rf"{_NL}(चम्मच|ग्राम|मिलीग्राम|मि\.?ग्रा|मिली|मिलीलीटर|कप|गिलास|कैप्सूल|गोली|गोलियाँ|गोलियां|"
                      rf"बूँद|बूंद|बूँदें|बूंदें|चुटकी|तोला|पल){_NR}")
EN_UNITS = re.compile(r"\b(teaspoons?|tablespoons?|spoon\w*|cups?|glass(es)?|capsules?|tablets?|pills?|drops?|"
                      r"pinch\w*|grams?|mg|ml|pala|palas|karṣa|karsa|tolā|tola)\b|\d\s*(g|mg|ml)\b", re.I)
LABEL = re.compile(r"^\s*(?:hindi|translation|अनुवाद|हिंदी|हिन्दी)\s*[:：-]\s*", re.I)
MAX_RATIO = 3.0   # a translation more than 3x the English length is rambling, not translating


def numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in NUMBER.findall(text.translate(DEV_DIGITS))}


def hindi_numbers(text: str) -> set[str]:
    """Digits and Hindi number words in a Hindi sentence."""
    return numbers(text) | {HI_NUMBERS[m] for m in HI_NUMBER.findall(text)}


def clean(reply: str) -> str:
    """First line of the reply, without a leading 'Hindi:' label or wrapping quotes."""
    line = next((x for x in (reply or "").splitlines() if x.strip()), "")
    return LABEL.sub("", line).strip().strip('"“”\'').strip()


def problem(english: str, hindi: str) -> str:
    """Why this translation must not be shown, or "" when it passes the guards."""
    if not hindi:
        return "the model gave no translation"
    if not has_devanagari(hindi):
        return "the reply was not in Hindi"
    extra = hindi_numbers(hindi) - numbers(english)
    if extra:
        return f"the translation adds the number(s) {', '.join(sorted(extra))}"
    if HI_QUALIFIERS.search(hindi) and not QUALIFIERS.search(english):
        return "the translation adds a negation or restriction the English does not have"
    if HI_UNITS.search(hindi) and not EN_UNITS.search(english):
        return "the translation adds a dose unit the English does not have"
    if len(hindi) > MAX_RATIO * max(len(english), 20):
        return "the translation is much longer than the English"
    return ""


def to_hindi(sentences: list[Sentence], llm, max_new_tokens: int = 200) -> None:
    """Translate each sentence in place: `text_en` keeps the English, `text` becomes Hindi if the guards pass."""
    for s in sentences:
        s.text_en = s.text
        # only a sentence that says nothing else gets the fixed wording: "… not found in the texts, but it is safe
        # for children" must not be shown as a plain "not found"
        if any(p in s.text.lower() for p in NOT_FOUND) and _only_not_found(s.text):
            s.text = NOT_FOUND_HI
            continue
        budget = min(max_new_tokens, 3 * estimate_tokens(s.text) + 16)
        try:
            hindi = clean(llm.generate(translate_prompt(s.text), max_new_tokens=budget))
        except Exception as e:  # noqa: BLE001 - a failed translation must not lose the checked English answer
            s.translation_note = f"English shown: the translation failed ({type(e).__name__})"
            continue
        why = problem(s.text, hindi)
        if why:
            s.translation_note = f"English shown: {why}"
        else:
            s.text = hindi
