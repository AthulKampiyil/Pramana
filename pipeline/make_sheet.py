"""Generate the initial data sheet: data/medhya_kb.xlsx

Run ONCE to create the starting workbook, then upload it to Google Sheets
(File > Import > Upload) and do all further editing there.

    python pipeline/make_sheet.py            # refuses to overwrite an existing file
    python pipeline/make_sheet.py --force    # overwrite

Initial content (all marked draft / uncertain, to be cross-checked by the team):
  * the Medhya Rasayana prescription from Caraka Ci 1.3.30-31 and Ashtanga Hridaya Ut 39.44-45
  * Nighantu property verses for Guduci, Yashtimadhu and Shankhapushpi(?) quoted in the proposal
  * the team's legacy relationship table (data/legacy/relations_atomic.csv) as indications
"""
import csv
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "medhya_kb.xlsx"
LEGACY = ROOT / "data" / "legacy" / "relations_atomic.csv"
MAX_ROWS = 3000  # dropdowns apply down to this row

# ---------------------------------------------------------------- vocabularies
VOCAB = {
    "property_type": ["rasa", "guna", "virya", "vipaka", "prabhava", "karma", "dosha_karma"],
    "rasa": ["madhura", "amla", "lavaṇa", "kaṭu", "tikta", "kaṣāya"],
    "guna": ["guru", "laghu", "manda", "tīkṣṇa", "śīta", "uṣṇa", "snigdha", "rūkṣa",
             "ślakṣṇa", "khara", "sāndra", "drava", "mṛdu", "kaṭhina", "sthira", "sara",
             "sūkṣma", "sthūla", "viśada", "picchila"],
    "virya": ["śīta", "uṣṇa"],
    "vipaka": ["madhura", "amla", "kaṭu"],
    "karma": ["medhya", "smṛtiprada", "buddhiprada", "āyuṣya", "rasāyana", "balya",
              "agnidīpana", "varṇya", "svarya", "āmayanāśana", "cakṣuṣya", "hṛdya",
              "saṃgrāhī", "kaṇṭhya", "śukrala", "keśya", "jīvanīya", "vayaḥsthāpana",
              "puṣṭikara"],
    "dosha_karma": ["vātahara", "pittahara", "kaphahara", "tridoṣahara", "raktadoṣahara"],
    "kalpana": ["svarasa", "kalka", "kvātha", "hima", "phāṇṭa", "cūrṇa", "ghṛta", "taila",
                "avaleha", "āsava", "ariṣṭa", "vaṭī", "kṣīrapāka"],
    "plant_part": ["mūla", "kanda", "tvak", "patra", "puṣpa", "phala", "bīja", "kāṇḍa",
                   "pañcāṅga", "samūla", "ārdra"],
    "anupana": ["kṣīra", "madhu", "ghṛta", "jala", "uṣṇodaka", "guḍa", "śarkarā"],
    "faculty": ["smṛti", "medhā", "dhī", "buddhi", "dhṛti", "manas", "citta", "saṃjñā",
                "sattva", "rajas", "tamas", "vāk", "svara", "ojas", "bala", "puṣṭi"],
    "status": ["draft", "legacy_unsourced", "uncertain", "self_checked", "accepted",
               "rejected", "edited"],
    "vari_decision": ["accept", "reject", "edit"],
    "member": ["A", "B", "C", "professor", "VARI"],
}
# One combined list for the 'value' column of the properties tab
# (build_kb.py checks that the value matches its property_type).
VOCAB["any_property_value"] = sorted(
    {v for k in ("rasa", "guna", "virya", "vipaka", "karma", "dosha_karma") for v in VOCAB[k]})

WORKFLOW = ["entered_by", "status", "checked_by", "check_note", "vari_decision", "vari_note"]

# --------------------------------------------------------------------- sources
SOURCES = [
    ("CS", "Caraka Saṃhitā", "saṃhitā", "Acharya JT (ed.), Chaukhambha 2015; carakasamhitaonline.com"),
    ("CS-AD", "Āyurvedadīpikā of Cakrapāṇi on Caraka", "commentary", ""),
    ("SS", "Suśruta Saṃhitā", "saṃhitā", ""),
    ("AH", "Aṣṭāṅga Hṛdaya", "saṃhitā", "Paradkar HS (ed.), Chaukhambha 2015"),
    ("AH-SAS", "Sarvāṅgasundarā of Aruṇadatta on Aṣṭāṅga Hṛdaya", "commentary", ""),
    ("ShS", "Śārṅgadhara Saṃhitā", "saṃhitā", "kalpanā definitions (Madhyama khaṇḍa)"),
    ("BPN", "Bhāvaprakāśa Nighaṇṭu", "nighaṇṭu", "Singh & Bishnoi transl., Chaukhamba 2021"),
    ("RN", "Rāja Nighaṇṭu", "nighaṇṭu", ""),
    ("DhN", "Dhanvantari Nighaṇṭu", "nighaṇṭu", ""),
    ("MPN", "Madanapāla Nighaṇṭu", "nighaṇṭu", ""),
    ("KN", "Kaiyadeva Nighaṇṭu", "nighaṇṭu", ""),
    ("NR", "Nighaṇṭu Ratnākara", "nighaṇṭu", ""),
    ("SNB", "Śāligrāma Nighaṇṭu Bhūṣaṇa", "nighaṇṭu", ""),
    ("AN", "Aṣṭāṅganighaṇṭu of Vāhaṭa", "nighaṇṭu", "ed. P.V. Sharma 1973; GRETIL e-text"),
    ("AK", "Amarakośa", "kośa", "UoH Amarakosha tool"),
]

# --------------------------------------------------------------------- dravyas
DRAVYAS = [
    # id, IAST, Devanagari, botanical (draft), core, note
    ("mandukaparni", "Maṇḍūkaparṇī", "मण्डूकपर्णी", "Centella asiatica (L.) Urban", "yes", ""),
    ("yashtimadhu", "Yaṣṭīmadhu", "यष्टीमधु", "Glycyrrhiza glabra L.", "yes", ""),
    ("guduci", "Guḍūcī", "गुडूची", "Tinospora cordifolia (Willd.) Miers", "yes", ""),
    ("shankhapushpi", "Śaṅkhapuṣpī", "शङ्खपुष्पी", "?", "yes",
     "IDENTITY TO CONFIRM: Clitoria ternatea (Kerala practice; proposal ref 3 quotes Aparājitā verses) "
     "vs Convolvulus pluricaulis vs Evolvulus alsinoides"),
    ("brahmi", "Brāhmī", "ब्राह्मी", "?", "no",
     "IDENTITY TO CONFIRM: Bacopa monnieri vs Centella asiatica (= Maṇḍūkaparṇī)"),
    ("vaca", "Vacā", "वचा", "Acorus calamus L.", "no", "legacy table only"),
    ("ashvagandha", "Aśvagandhā", "अश्वगन्धा", "Withania somnifera (L.) Dunal", "no", "legacy table only"),
    ("tagara", "Tagara", "तगर", "Valeriana wallichii DC.", "no", "legacy table only"),
    ("jatamamsi", "Jaṭāmāṃsī", "जटामांसी", "Nardostachys jatamansi (D.Don) DC.", "no", "legacy table only"),
]

# ---------------------------------------------------------------------- verses
CS_30 = ("मण्डूकपर्ण्याः स्वरसः प्रयोज्यः क्षीरेण यष्टीमधुकस्य चूर्णम् । "
         "रसो गुडूच्यास्तु समूलपुष्प्याः कल्कः प्रयोज्यः खलु शङ्खपुष्प्याः ॥३०॥")
CS_31 = ("आयुःप्रदान्यामयनाशनानि बलाग्निवर्णस्वरवर्धनानि । "
         "मेध्यानि चैतानि रसायनानि मेध्या विशेषेण च शङ्खपुष्पी ॥३१॥")
AH_44 = ("मण्डूकपर्ण्याः स्वरसं यथाग्नि क्षीरेण यष्टीमधुकस्य चूर्णम् । "
         "रसं गुडूच्याः सहमूलपुष्प्याः कल्कं प्रयुञ्जीत च शङ्खपुष्प्याः ॥४४॥")
AH_45 = ("आयुष्प्रदान्यामयनाशनानि बलाग्निवर्णस्वरवर्धनानि । "
         "मेध्यानि चैतानि रसायनानि मेध्या विशेषेण तु शङ्खपुष्पी ॥४५॥")
GUD_BPN = ("गुडूची कटुका तिक्ता स्वादुपाका रसायनी । संग्राहिणी कषायोष्णा लघ्वी बल्याग्निदीपनी ॥ "
           "दोषत्रयामतृड्दाहमेहकासांश्च पाण्डुताम् । कामलाकुष्ठवातास्रज्वरकृमिवमीन्हरेत् ॥")
GUD_MPN = "तिक्ताऽमृता त्रिदोषघ्नी ग्राहिण्युष्णा रसायनी । दीपनी ज्वरतृड्दाहकामलारक्तवातनुत् ॥"
GUD_DHN = ("गुडूची स्वरसे तिक्ता कषायोष्णा गुरुस्तथा । त्रिदोषजन्तुरक्तार्शःकुष्ठज्वरहरा परा ॥ "
           "गुडूच्यायुष्प्रदा मेध्या तिक्ता संग्राहिणी बला । ज्वरतृट्पाण्डुवातासृक्छर्दिमेहत्रिदोषजित् ॥")
GUD_RN = ("ज्ञेया गुडूची गुरुरुष्णवीर्या तिक्ता कषाया ज्वरनाशिनी च । "
          "दाहार्तितृष्णावमिरक्तवातप्रमेहपाण्डुभ्रमहारिणी च ॥")
GUD_NR = ("गुडूची तुवरा तिक्ता वीर्ये चोष्णा च ऊषणा । ग्राही रसायनी बल्या मधुरा चाग्निदीपनी ॥ "
          "लघ्वी हृद्याऽऽयुःप्रदा च ज्वरदाहतृषाहरी ।")
GUD_NR_LEAF = ("गुडूची पर्णशाका तु तुवरोष्णा लघु स्मृता । कटुस्तिक्ता पाककाले मधुरा च रसायनी ॥ "
               "अग्निदीप्तिकरी बल्या ग्राहिणी च त्रिदोषहा ।")
YASHTI_BPN = ("यष्टीमधु तथा यष्टीमधुकं क्लीतकं तथा । अन्यत्क्लीतनकं तत्तु भवेत्तोये मधूलिका ॥ "
              "यष्टी हिमा गुरुः स्वाद्वी चक्षुष्या बलवर्णकृत् । सुस्निग्धा शुक्रला केश्या स्वर्या पित्तानिलास्रजित् । "
              "व्रणशोथविषच्छर्दितृष्णाग्लानिक्षयापहा ॥")
APARAJITA_BPN = ("अपराजिते कटू मेध्ये शीते कण्ठ्ये सुदृष्टिदे । कुष्ठमूत्रत्रिदोषामशोफव्रणविषापहे ॥ "
                 "कषाये कटुके पाके तिक्ते च स्मृतिबुद्धिदे ।")
GIRIKARNI_RN = "गिरिकर्णी हिमा तिक्ता पित्तोपद्रवनाशिनी । चक्षुष्या विषदोषघ्नी त्रिदोषशमनी च सा ॥"
GOKARNIKA_SNB = "श्वेता गोकर्णिका कट्वी शीता तिक्ता च बुद्धिदा । चक्षुष्या तुवरा चैव सरा विषविनाशिनी ॥"

SANKHA_ID_NOTE = ("Verse is for Aparājitā/Girikarṇī/Gokarṇikā (Clitoria ternatea), quoted in the proposal under "
                  "Śaṅkhapuṣpī; valid only if VARI confirms this identity")
TBD = "(verse no. TBD)"

# (source, verse_ref, verse_dev, translation, part, context_kalpana, status, note, [(type, value, item_note)])
PROPERTY_GROUPS = [
    ("guduci", "BPN", f"Guḍūcyādi varga – Guḍūcī {TBD}", GUD_BPN,
     "Guḍūcī is pungent, bitter, sweet in vipāka, rejuvenating, binding, astringent, hot, light, "
     "strengthening, stimulates agni; removes the three doṣas, āma, thirst, burning, meha, cough, "
     "pāṇḍu, kāmalā, kuṣṭha, vātarakta, fever, worms, vomiting.", "", "", "draft", "",
     [("rasa", "kaṭu", ""), ("rasa", "tikta", ""), ("rasa", "kaṣāya", ""), ("vipaka", "madhura", "svādupākā"),
      ("virya", "uṣṇa", ""), ("guna", "laghu", ""), ("karma", "rasāyana", ""), ("karma", "saṃgrāhī", ""),
      ("karma", "balya", ""), ("karma", "agnidīpana", ""), ("dosha_karma", "tridoṣahara", "doṣatraya")]),
    ("guduci", "MPN", f"Amṛtā {TBD}", GUD_MPN,
     "Amṛtā is bitter, removes the three doṣas, binding, hot, rejuvenating, stimulates digestion; "
     "removes fever, thirst, burning, kāmalā, vātarakta.", "", "", "draft", "",
     [("rasa", "tikta", ""), ("virya", "uṣṇa", "uṣṇā (guna or virya?)"), ("karma", "saṃgrāhī", "grāhiṇī"),
      ("karma", "rasāyana", ""), ("karma", "agnidīpana", "dīpanī"), ("dosha_karma", "tridoṣahara", "")]),
    ("guduci", "DhN", f"Guḍūcī {TBD}", GUD_DHN,
     "Guḍūcī (in svarasa?) is bitter, astringent, hot and heavy …; Guḍūcī gives long life, is medhya, "
     "bitter, binding, strengthening …", "", "svarasa", "uncertain",
     "Verse opens 'guḍūcī svarase' – may describe the JUICE only (kalpanā-specific property). Ask VARI.",
     [("rasa", "tikta", ""), ("rasa", "kaṣāya", ""), ("virya", "uṣṇa", ""),
      ("guna", "guru", "conflicts with laghu in BPN/NR"), ("karma", "āyuṣya", "āyuṣpradā"),
      ("karma", "medhya", ""), ("karma", "saṃgrāhī", ""), ("karma", "balya", ""),
      ("dosha_karma", "tridoṣahara", "")]),
    ("guduci", "RN", f"Guḍūcī {TBD}", GUD_RN,
     "Guḍūcī should be known as heavy, hot in potency, bitter, astringent, destroying fever; removes "
     "burning, pain, thirst, vomiting, vātarakta, prameha, pāṇḍu and bhrama.", "", "", "draft", "",
     [("guna", "guru", "conflicts with laghu in BPN/NR"), ("virya", "uṣṇa", "uṣṇavīryā"),
      ("rasa", "tikta", ""), ("rasa", "kaṣāya", "")]),
    ("guduci", "NR", f"Guḍūcī {TBD}", GUD_NR,
     "Guḍūcī is astringent, bitter, hot in potency, pungent(?), binding, rejuvenating, strengthening, "
     "sweet(?), stimulates agni, light, good for the heart, gives long life …", "", "", "draft", "",
     [("rasa", "kaṣāya", "tuvarā"), ("rasa", "tikta", ""), ("virya", "uṣṇa", "vīrye coṣṇā"),
      ("rasa", "kaṭu", "UNCERTAIN: ūṣaṇā = kaṭu?"), ("rasa", "madhura", "UNCERTAIN: madhurā – rasa or vipāka?"),
      ("guna", "laghu", ""), ("karma", "saṃgrāhī", "grāhī"), ("karma", "rasāyana", ""),
      ("karma", "balya", ""), ("karma", "agnidīpana", ""), ("karma", "hṛdya", ""), ("karma", "āyuṣya", "")]),
    ("guduci", "NR", f"Guḍūcī parṇaśāka (leaf) {TBD}", GUD_NR_LEAF,
     "Guḍūcī leaf (as vegetable) is astringent, hot, light; pungent and bitter, sweet at digestion, "
     "rejuvenating, stimulates agni, strengthening, binding, removes the three doṣas.", "patra", "", "draft",
     "Leaf-specific properties (plant part differs from the stem used in prescriptions).",
     [("rasa", "kaṣāya", ""), ("rasa", "kaṭu", ""), ("rasa", "tikta", ""), ("virya", "uṣṇa", ""),
      ("guna", "laghu", ""), ("vipaka", "madhura", "pākakāle madhurā"), ("karma", "rasāyana", ""),
      ("karma", "agnidīpana", ""), ("karma", "balya", ""), ("karma", "saṃgrāhī", ""),
      ("dosha_karma", "tridoṣahara", "")]),
    ("yashtimadhu", "BPN", "Harītakyādi varga 143–145 (per proposal ref 6)", YASHTI_BPN,
     "Yaṣṭī is cold, heavy, sweet, good for the eyes, gives strength and complexion, very unctuous, "
     "increases semen, good for hair and voice, conquers pitta, vāta and rakta; removes wounds, swelling, "
     "poison, vomiting, thirst, fatigue and wasting.", "", "", "draft", "",
     [("virya", "śīta", "himā"), ("guna", "guru", ""), ("guna", "snigdha", "susnigdhā"),
      ("rasa", "madhura", "svādvī"), ("karma", "cakṣuṣya", ""), ("karma", "balya", ""),
      ("karma", "varṇya", "balavarṇakṛt"), ("karma", "śukrala", ""), ("karma", "keśya", ""),
      ("karma", "svarya", ""), ("dosha_karma", "pittahara", ""), ("dosha_karma", "vātahara", "anila"),
      ("dosha_karma", "raktadoṣahara", "asra")]),
    ("shankhapushpi", "BPN", f"Aparājitā {TBD}", APARAJITA_BPN,
     "The two Aparājitās are pungent, medhya, cold, good for the throat and eyes; remove kuṣṭha, urinary "
     "disorders, the three doṣas, āma, swelling, wounds, poison; astringent, pungent in vipāka, bitter, "
     "give memory and intellect.", "", "", "uncertain", SANKHA_ID_NOTE,
     [("rasa", "kaṭu", ""), ("rasa", "kaṣāya", ""), ("rasa", "tikta", ""), ("vipaka", "kaṭu", "kaṭuke pāke"),
      ("virya", "śīta", "śīte (guna or virya?)"), ("karma", "medhya", ""), ("karma", "kaṇṭhya", ""),
      ("karma", "cakṣuṣya", "sudṛṣṭide"), ("karma", "smṛtiprada", ""), ("karma", "buddhiprada", ""),
      ("dosha_karma", "tridoṣahara", "")]),
    ("shankhapushpi", "RN", f"Girikarṇī {TBD}", GIRIKARNI_RN,
     "Girikarṇī is cold, bitter, removes complications of pitta, good for the eyes, removes poison, "
     "pacifies the three doṣas.", "", "", "uncertain", SANKHA_ID_NOTE,
     [("virya", "śīta", "himā (guna or virya?)"), ("rasa", "tikta", ""), ("karma", "cakṣuṣya", ""),
      ("dosha_karma", "tridoṣahara", ""), ("dosha_karma", "pittahara", "pittopadrava")]),
    ("shankhapushpi", "SNB", f"Śvetā Gokarṇikā {TBD}", GOKARNIKA_SNB,
     "White Gokarṇikā is pungent, cold, bitter, gives intellect, good for the eyes, astringent, "
     "laxative (sara), destroys poison.", "", "", "uncertain", SANKHA_ID_NOTE + " (white variety)",
     [("rasa", "kaṭu", "kaṭvī"), ("virya", "śīta", "(guna or virya?)"), ("rasa", "tikta", ""),
      ("rasa", "kaṣāya", "tuvarā"), ("guna", "sara", ""), ("karma", "buddhiprada", ""),
      ("karma", "cakṣuṣya", "")]),
]

# conditions treated, from the same verses: (dravya, source, verse_ref, [conditions], status, note)
NIGHANTU_INDICATIONS = [
    ("guduci", "BPN", f"Guḍūcyādi varga – Guḍūcī {TBD}",
     ["āma", "tṛṣṇā", "dāha", "prameha", "kāsa", "pāṇḍu", "kāmalā", "kuṣṭha", "vātarakta", "jvara",
      "krimi", "chardi"], "draft", ""),
    ("guduci", "MPN", f"Amṛtā {TBD}", ["jvara", "tṛṣṇā", "dāha", "kāmalā", "vātarakta"], "draft", ""),
    ("guduci", "DhN", f"Guḍūcī {TBD}",
     ["krimi", "raktārśas", "kuṣṭha", "jvara", "tṛṣṇā", "pāṇḍu", "vātarakta", "chardi", "prameha"],
     "draft", "jantu = krimi"),
    ("guduci", "RN", f"Guḍūcī {TBD}",
     ["jvara", "dāha", "tṛṣṇā", "chardi", "vātarakta", "prameha", "pāṇḍu", "bhrama"], "draft", "vami = chardi"),
    ("yashtimadhu", "BPN", "Harītakyādi varga 143–145 (per proposal ref 6)",
     ["vraṇa", "śotha", "viṣa", "chardi", "tṛṣṇā", "glāni", "kṣaya"], "draft", ""),
    ("shankhapushpi", "BPN", f"Aparājitā {TBD}",
     ["kuṣṭha", "mūtraroga", "āma", "śotha", "vraṇa", "viṣa"], "uncertain",
     SANKHA_ID_NOTE + "; 'mūtra' read as urinary disorder"),
    ("shankhapushpi", "RN", f"Girikarṇī {TBD}", ["viṣa"], "uncertain", SANKHA_ID_NOTE),
    ("shankhapushpi", "SNB", f"Śvetā Gokarṇikā {TBD}", ["viṣa"], "uncertain", SANKHA_ID_NOTE),
]

VERSE_TEXT = {  # (source, verse_ref) -> (dev, translation) for the indications tab
    (g[1], g[2]): (g[3], g[4]) for g in PROPERTY_GROUPS
}

# --------------------------------------------------------------- prescriptions
MEDHYA_EFFECTS = "āyuṣya, āmayanāśana, balya, agnidīpana, varṇya, svarya, medhya, rasāyana"
CS_TR = ("Maṇḍūkaparṇī juice; Yaṣṭīmadhu powder with milk; Guḍūcī juice; Śaṅkhapuṣpī paste with root and "
         "flower (?). These promote life, destroy disease, increase strength, digestion, complexion and voice; "
         "they are medhya rasāyanas, Śaṅkhapuṣpī especially medhya.")
AH_TR = ("Maṇḍūkaparṇī juice according to digestive capacity; Yaṣṭīmadhu powder with milk; Guḍūcī juice; "
         "Śaṅkhapuṣpī paste with root and flower (?). [Same effects as Caraka.]")
SAMULA_NOTE = ("'samūlapuṣpyāḥ' – the proposal attaches it to Guḍūcī in one place and Śaṅkhapuṣpī in another; "
               "check Cakrapāṇi / Aruṇadatta commentary")
PRESCRIPTIONS = [
    # id, formulation, dravya, parts, kalpana, anupana, dose_note, special_note, source, verse_ref, dev, tr, status, check_note
    ("RX-001", "Medhya Rasāyana catuṣka", "mandukaparni", "", "svarasa", "", "", "", "CS",
     "Ci 1.3.30–31", CS_30 + " " + CS_31, CS_TR, "draft", "Part not stated; svarasa implies fresh herb"),
    ("RX-002", "Medhya Rasāyana catuṣka", "yashtimadhu", "", "cūrṇa", "kṣīra", "", "", "CS",
     "Ci 1.3.30–31", CS_30 + " " + CS_31, CS_TR, "draft", "Part not stated in verse"),
    ("RX-003", "Medhya Rasāyana catuṣka", "guduci", "", "svarasa", "", "", "", "CS",
     "Ci 1.3.30–31", CS_30 + " " + CS_31, CS_TR, "uncertain", SAMULA_NOTE),
    ("RX-004", "Medhya Rasāyana catuṣka", "shankhapushpi", "samūla, puṣpa", "kalka", "", "",
     "medhyā viśeṣeṇa – singled out as especially medhya", "CS", "Ci 1.3.30–31", CS_30 + " " + CS_31, CS_TR,
     "uncertain", SAMULA_NOTE),
    ("RX-005", "Medhya Rasāyana catuṣka", "mandukaparni", "", "svarasa", "",
     "yathāgni – dose according to digestive capacity (may also apply to Yaṣṭīmadhu)", "", "AH",
     "Ut 39.44–45", AH_44 + " " + AH_45, AH_TR, "draft", "Part not stated; svarasa implies fresh herb"),
    ("RX-006", "Medhya Rasāyana catuṣka", "yashtimadhu", "", "cūrṇa", "kṣīra", "", "", "AH",
     "Ut 39.44–45", AH_44 + " " + AH_45, AH_TR, "draft", "Part not stated in verse"),
    ("RX-007", "Medhya Rasāyana catuṣka", "guduci", "", "svarasa", "", "", "", "AH",
     "Ut 39.44–45", AH_44 + " " + AH_45, AH_TR, "uncertain", SAMULA_NOTE.replace("samūla", "sahamūla")),
    ("RX-008", "Medhya Rasāyana catuṣka", "shankhapushpi", "samūla, puṣpa", "kalka", "", "",
     "medhyā viśeṣeṇa – singled out as especially medhya", "AH", "Ut 39.44–45", AH_44 + " " + AH_45, AH_TR,
     "uncertain", SAMULA_NOTE.replace("samūla", "sahamūla")),
]

# ------------------------------------------------------------------- synonyms
SYNONYMS = [
    # dravya, IAST, Devanagari, source, verse_ref, meaning, shared_with, status, note
    ("guduci", "Amṛtā", "अमृता", "MPN", f"Amṛtā {TBD}", "'immortal'", "", "draft", ""),
    ("yashtimadhu", "Yaṣṭīmadhu", "यष्टीमधु", "BPN", "Harītakyādi varga 143", "'sweet stick'", "", "draft", ""),
    ("yashtimadhu", "Yaṣṭīmadhuka", "यष्टीमधुक", "BPN", "Harītakyādi varga 143", "", "", "draft", ""),
    ("yashtimadhu", "Klītaka", "क्लीतक", "BPN", "Harītakyādi varga 143", "", "", "draft", ""),
    ("yashtimadhu", "Klītanaka", "क्लीतनक", "BPN", "Harītakyādi varga 143", "", "", "uncertain",
     "'anyat' – another variety, not a plain synonym?"),
    ("yashtimadhu", "Madhūlikā", "मधूलिका", "BPN", "Harītakyādi varga 143", "", "", "uncertain",
     "'bhavet toye' – the variety growing in water?"),
    ("shankhapushpi", "Aparājitā", "अपराजिता", "BPN", f"Aparājitā {TBD}", "", "", "uncertain", SANKHA_ID_NOTE),
    ("shankhapushpi", "Girikarṇī", "गिरिकर्णी", "RN", f"Girikarṇī {TBD}", "", "", "uncertain", SANKHA_ID_NOTE),
    ("shankhapushpi", "Gokarṇikā", "गोकर्णिका", "SNB", f"Śvetā Gokarṇikā {TBD}", "'cow-ear'", "", "uncertain",
     SANKHA_ID_NOTE),
]

LEGACY_HERB = {"Brahmi": "brahmi", "Shankhapushpi": "shankhapushpi", "Mandukaparni": "mandukaparni",
               "Yashtimadhu": "yashtimadhu", "Guduchi": "guduci", "Vacha": "vaca",
               "Ashwagandha": "ashvagandha", "Tagara": "tagara", "Jatamansi": "jatamamsi"}
LEGACY_FACULTY = {"Smriti": "smṛti", "Medha": "medhā", "Dhi": "dhī", "Buddhi": "buddhi", "Dhriti": "dhṛti",
                  "Manas": "manas", "Chitta": "citta", "Samjna": "saṃjñā", "Sattva": "sattva",
                  "Rajas": "rajas", "Tamas": "tamas", "Vāk": "vāk", "Svara": "svara", "Ojas": "ojas",
                  "Bala": "bala", "Pushti": "puṣṭi"}
LEGACY_SOURCE = {"Bhavaprakasha": ("BPN", f"{TBD}"),
                 "Charaka samhita Sutrasthana Shadvirechaneeya 4th chapter": ("CS", f"Sū 4 {TBD}")}

# ------------------------------------------------------------------- columns
COLS = {
    "dravyas": ["dravya_id", "name_iast", "name_dev", "botanical_name", "core", "note"],
    "sources": ["source_id", "name", "type", "edition_or_link", "note"],
    "synonyms": ["syn_id", "dravya_id", "synonym_iast", "synonym_dev", "source_id", "verse_ref",
                 "meaning", "shared_with"] + WORKFLOW,
    "prescriptions": ["rx_id", "formulation", "dravya_id", "plant_parts", "kalpana", "anupana", "dose_note",
                      "indications", "special_note", "source_id", "verse_ref", "verse_dev", "translation"]
                     + WORKFLOW,
    "properties": ["claim_id", "dravya_id", "plant_part", "property_type", "value", "context_kalpana",
                   "source_id", "verse_ref", "verse_dev", "translation", "item_note"] + WORKFLOW,
    "indications": ["ind_id", "dravya_id", "condition", "faculty_affected", "source_id", "verse_ref",
                    "verse_dev", "legacy_note"] + WORKFLOW,
}

# dropdowns: (sheet, column) -> vocab key
DROPDOWNS = {
    ("dravyas", "core"): None,
    ("synonyms", "dravya_id"): "@dravya", ("synonyms", "source_id"): "@source",
    ("prescriptions", "dravya_id"): "@dravya", ("prescriptions", "source_id"): "@source",
    ("prescriptions", "kalpana"): "kalpana", ("prescriptions", "anupana"): "anupana",
    ("properties", "dravya_id"): "@dravya", ("properties", "source_id"): "@source",
    ("properties", "plant_part"): "plant_part", ("properties", "property_type"): "property_type",
    ("properties", "value"): "any_property_value", ("properties", "context_kalpana"): "kalpana",
    ("indications", "dravya_id"): "@dravya", ("indications", "source_id"): "@source",
    ("indications", "faculty_affected"): "faculty",
}
for tab in ("synonyms", "prescriptions", "properties", "indications"):
    DROPDOWNS[(tab, "status")] = "status"
    DROPDOWNS[(tab, "vari_decision")] = "vari_decision"
    DROPDOWNS[(tab, "entered_by")] = "member"
    DROPDOWNS[(tab, "checked_by")] = "member"

README = [
    "MEDHYA RASĀYANA KNOWLEDGE BASE – DATA SHEET",
    "",
    "One row = one fact from one verse. Never enter a fact without source_id + verse_ref.",
    "",
    "TABS",
    "  dravyas       – the herbs (one row each). dravya_id is used everywhere else.",
    "  sources       – the texts. source_id is used everywhere else.",
    "  synonyms      – every name of a herb, per source (Student A).",
    "  prescriptions – classical prescriptions: herb + part + kalpanā + anupāna + effects.",
    "  properties    – rasa / guṇa / vīrya / vipāka / prabhāva / karma / doṣa-karma, ONE value per row.",
    "  indications   – conditions a herb treats (+ the mental faculty affected, if any).",
    "  vocab         – dropdown lists. Add a value here only after team agreement.",
    "",
    "STATUS WORKFLOW",
    "  draft            – entered, not yet checked",
    "  legacy_unsourced – from the old relationship table; needs a source verse",
    "  uncertain        – needs an expert decision (goes on the VARI meeting list); explain in check_note",
    "  self_checked     – a second team member checked it against the verse AND a translation",
    "  accepted / rejected / edited – after VARI meeting decisions",
    "",
    "RULES",
    "  * 'verse_ref' with '(verse no. TBD)' = find the exact verse number.",
    "  * Use the dropdowns. If a value is missing, discuss before adding it to 'vocab'.",
    "  * 'prescriptions.indications' and 'plant_parts' are comma-separated lists of vocab values.",
    "  * Keep every view when sources disagree – disagreement is a finding, not an error.",
    "  * Initial rows were taken ONLY from verses quoted in the project proposal. Translations are team drafts.",
    "",
    "AFTER EDITING: File > Download > Microsoft Excel (.xlsx), save as data/medhya_kb.xlsx,",
    "then run:  python pipeline/build_kb.py",
]


def build_rows():
    rows = {k: [] for k in COLS}
    rows["dravyas"] = [list(d) for d in DRAVYAS]
    rows["sources"] = [list(s) + [""] for s in SOURCES]

    for i, (d, iast, dev, src, ref, meaning, shared, status, note) in enumerate(SYNONYMS, 1):
        rows["synonyms"].append([f"SY-{i:03d}", d, iast, dev, src, ref, meaning, shared,
                                 "", status, "", note, "", ""])

    for (rx, form, d, parts, k, anu, dose, special, src, ref, dev, tr, status, note) in PRESCRIPTIONS:
        rows["prescriptions"].append([rx, form, d, parts, k, anu, dose, MEDHYA_EFFECTS, special, src, ref,
                                      dev, tr, "", status, "", note, "", ""])

    n = 0
    for (d, src, ref, dev, tr, part, ctx, status, note, items) in PROPERTY_GROUPS:
        for ptype, value, item_note in items:
            n += 1
            st = "uncertain" if "UNCERTAIN" in item_note else status
            rows["properties"].append([f"PC-{n:03d}", d, part, ptype, value, ctx, src, ref, dev, tr,
                                       item_note, "", st, "", note, "", ""])

    n = 0
    for (d, src, ref, conds, status, note) in NIGHANTU_INDICATIONS:
        dev = VERSE_TEXT.get((src, ref), ("", ""))[0]
        for c in conds:
            n += 1
            rows["indications"].append([f"IN-{n:03d}", d, c, "", src, ref, dev, "", "", status, "",
                                        note, "", ""])
    if LEGACY.exists():
        with open(LEGACY, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                n += 1
                src, ref = LEGACY_SOURCE.get(r["source"], ("", ""))
                fac = LEGACY_FACULTY.get(r["col1_term"], "")
                notes = [f"legacy sheet row {r['sheet_row']}; col1='{r['col1_term']}' ({r['col1_category']})"]
                if r["herb_note"]:
                    notes.append(f"herb note: {r['herb_note']}")
                status = "draft" if src else "legacy_unsourced"
                check = "Brāhmī identity to confirm" if r["herb"] == "Brahmi" else ""
                rows["indications"].append([f"IN-{n:03d}", LEGACY_HERB.get(r["herb"], r["herb"]),
                                            r["condition"], fac, src, ref, "", "; ".join(notes), "", status,
                                            "", check, "", ""])
    else:
        print(f"note: {LEGACY} not found – legacy indications skipped")
    return rows


def main():
    if OUT.exists() and "--force" not in sys.argv:
        sys.exit(f"{OUT} already exists. Use --force to overwrite (this discards edits made to that file).")
    rows = build_rows()
    wb = Workbook()
    ws = wb.active
    ws.title = "README"
    for line in README:
        ws.append([line])
    ws.column_dimensions["A"].width = 110
    ws["A1"].font = Font(bold=True, size=14)

    header_fill = PatternFill("solid", fgColor="DDE7D4")
    wrap_cols = {"verse_dev", "translation", "note", "check_note", "item_note", "legacy_note",
                 "special_note", "dose_note", "edition_or_link", "indications"}
    for tab, cols in COLS.items():
        sh = wb.create_sheet(tab)
        sh.append(cols)
        for r in rows[tab]:
            sh.append(r)
        sh.freeze_panes = "B2"
        for j, c in enumerate(cols, 1):
            cell = sh.cell(row=1, column=j)
            cell.font = Font(bold=True)
            cell.fill = header_fill
            letter = get_column_letter(j)
            sh.column_dimensions[letter].width = 45 if c in wrap_cols else max(12, len(c) + 3)
            if c in wrap_cols:
                for row in sh.iter_rows(min_row=2, min_col=j, max_col=j):
                    row[0].alignment = Alignment(wrap_text=True, vertical="top")

    # vocab sheet: one column per list, plus dravya/source id lists
    vs = wb.create_sheet("vocab")
    lists = dict(VOCAB)
    lists["@dravya"] = [d[0] for d in DRAVYAS]
    lists["@source"] = [s[0] for s in SOURCES]
    ranges = {}
    for j, (key, values) in enumerate(lists.items(), 1):
        letter = get_column_letter(j)
        vs.cell(row=1, column=j, value=key).font = Font(bold=True)
        for i, v in enumerate(values, 2):
            vs.cell(row=i, column=j, value=v)
        vs.column_dimensions[letter].width = max(14, len(key) + 3)
        # leave room for 40 more values to be added later
        ranges[key] = f"vocab!${letter}$2:${letter}${len(values) + 41}"

    for (tab, col), key in DROPDOWNS.items():
        sh = wb[tab]
        j = COLS[tab].index(col) + 1
        letter = get_column_letter(j)
        formula = '"yes,no"' if key is None else ranges[key]
        dv = DataValidation(type="list", formula1=formula, allow_blank=True, showErrorMessage=True,
                            errorTitle="Not in list", error="Pick a value from the dropdown (see 'vocab' tab).")
        dv.add(f"{letter}2:{letter}{MAX_ROWS}")
        sh.add_data_validation(dv)
    # dravyas.core dropdown is on the dravyas tab
    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)
    print(f"wrote {OUT}")
    for tab in COLS:
        print(f"  {tab:14} {len(rows[tab]):4} rows")


if __name__ == "__main__":
    main()
