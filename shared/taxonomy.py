"""Single source of truth for the SortAI e-waste category taxonomy.

Colours, crate numbers, hazard levels, pickup thresholds and bilingual names
live here. The backend copies this catalogue into the database
(``material_categories``) so administrators can adjust thresholds later; the
vision engine reads it directly for label maps and the safety policy.

This is the *intended prototype taxonomy* from the project synopsis. It is not
a claim that a trained model already recognises these classes.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

CATEGORY_LIST: list[dict[str, Any]] = [
    {
        "key": "pcb",
        "crate_number": 1,
        "name_en": "Printed circuit boards",
        "name_hi": "प्रिंटेड सर्किट बोर्ड (पीसीबी)",
        "color_name": "green",
        "color_hex": "#2e7d32",
        "icon_key": "board",
        "hazard_level": "none",
        "review_required": False,
        "threshold_kg": 2.0,
        "guidance_en": "Place whole boards in the green crate. Do not remove or cut components.",
        "guidance_hi": "पूरी बोर्ड हरे क्रेट में रखें। कंपोनेंट न हटाएँ या न काटें।",
        "examples_en": ["phone board", "laptop board", "power-supply board"],
    },
    {
        "key": "battery",
        "crate_number": 2,
        "name_en": "Batteries (hazardous)",
        "name_hi": "बैटरी (खतरनाक)",
        "color_name": "red",
        "color_hex": "#c62828",
        "icon_key": "battery",
        "hazard_level": "hazard",
        "review_required": False,
        "threshold_kg": 1.0,
        "guidance_en": (
            "Do not open, puncture or dismantle batteries. Put swollen or leaking "
            "batteries in a dry, isolated spot and tell your collection centre. "
            "Batteries go only in the red crate."
        ),
        "guidance_hi": (
            "बैटरी न खोलें, न चुभाएँ, न खोलकर अलग करें। फूली या टपकती बैटरी को सूखी, "
            "अलग जगह रखें और केंद्र को बताएँ। बैटरी केवल लाल क्रेट में रखें।"
        ),
        "examples_en": ["li-ion pack", "laptop cell", "lead-acid battery", "ni-cd cell"],
    },
    {
        "key": "copper_motor",
        "crate_number": 3,
        "name_en": "Copper coils, transformers & motors",
        "name_hi": "तांबे की कुंडली, ट्रांसफार्मर व मोटर",
        "color_name": "orange",
        "color_hex": "#ef6c00",
        "icon_key": "motor",
        "hazard_level": "none",
        "review_required": False,
        "threshold_kg": 5.0,
        "guidance_en": "Coils, transformers and motors go in the orange crate. Keep copper windings together.",
        "guidance_hi": "कुंडली, ट्रांसफार्मर और मोटर नारंगी क्रेट में रखें। तांबे की वाइंडिंग साथ रखें।",
        "examples_en": ["fan motor", "transformer", "pump motor"],
    },
    {
        "key": "cable",
        "crate_number": 4,
        "name_en": "Cables & wires",
        "name_hi": "केबल व तार",
        "color_name": "yellow",
        "color_hex": "#f9a825",
        "icon_key": "cable",
        "hazard_level": "none",
        "review_required": False,
        "threshold_kg": 3.0,
        "guidance_en": "Coil and place cables in the yellow crate. Do not cut or burn cables.",
        "guidance_hi": "केबल मोड़कर पीले क्रेट में रखें। केबल न काटें या न जलाएँ।",
        "examples_en": ["phone cable", "power cord", "wiring harness"],
    },
    {
        "key": "display",
        "crate_number": 5,
        "name_en": "Display panels",
        "name_hi": "डिस्प्ले पैनल",
        "color_name": "blue",
        "color_hex": "#1565c0",
        "icon_key": "display",
        "hazard_level": "caution",
        "review_required": False,
        "threshold_kg": 4.0,
        "guidance_en": (
            "Keep the panel whole. Do not heat, break or press displays. Older panels "
            "may contain hazardous materials — hand them over intact."
        ),
        "guidance_hi": (
            "पैनल पूरा रखें। डिस्प्ले न गरम करें, न तोड़ें। पुराने पैनलों में खतरनाक "
            "पदार्थ हो सकते हैं — साबुत सौंपें।"
        ),
        "examples_en": ["phone display", "TV panel", "monitor screen"],
    },
    {
        "key": "glass_plastic",
        "crate_number": 6,
        "name_en": "Glass & engineered plastics",
        "name_hi": "कांच व इंजीनियर्ड प्लास्टिक",
        "color_name": "purple",
        "color_hex": "#6a1b9a",
        "icon_key": "glass",
        "hazard_level": "none",
        "review_required": False,
        "threshold_kg": 5.0,
        "guidance_en": "Clean glass and hard plastics go in the purple crate. Wrap any broken glass before placing.",
        "guidance_hi": "साफ़ कांच और कड़े प्लास्टिक बैंगनी क्रेट में। टूटे कांच को लपेटकर रखें।",
        "examples_en": ["TV back cover", "appliance casing", "screen glass"],
    },
    {
        "key": "unknown",
        "crate_number": None,
        "name_en": "Unknown / Needs Review",
        "name_hi": "अज्ञात / समीक्षा ज़रूरी",
        "color_name": "grey",
        "color_hex": "#616161",
        "icon_key": "question",
        "hazard_level": "none",
        "review_required": True,
        "threshold_kg": None,
        "guidance_en": "Not sure what this is? Keep it aside and send it for review. Do not guess.",
        "guidance_hi": "समझ नहीं आ रहा? अलग रखें और समीक्षा के लिए भेजें। अंदाज़ा न लगाएँ।",
        "examples_en": [],
    },
]

CATEGORIES: Dict[str, dict[str, Any]] = {c["key"]: c for c in CATEGORY_LIST}
CATEGORY_KEYS: tuple[str, ...] = tuple(CATEGORIES)

UNKNOWN_KEY = "unknown"
WHOLE_DEVICE_REVIEW = True  # whole devices always route to review, never straight to a crate


def category_meta(key: Optional[str]) -> Optional[dict[str, Any]]:
    return CATEGORIES.get(key or "")


def category_or_unknown(key: Optional[str]) -> str:
    return key if key in CATEGORIES else UNKNOWN_KEY


def crate_color(crate_number: Optional[int]) -> str:
    for c in CATEGORY_LIST:
        if c["crate_number"] == crate_number:
            return c["color_hex"]
    return CATEGORIES[UNKNOWN_KEY]["color_hex"]
