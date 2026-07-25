# normalize_course_requirements.py
import json
import re
from pathlib import Path

RAW_PATH = Path("data/course_requirements.json")
OUT_PATH = Path("data/course_requirements_normalized.json")

# Full name → 3-letter code
SUBJECT_MAP = {
    "english language": "eng", "english": "eng",
    "mathematics": "mat", "maths": "mat",
    "physics": "phy",
    "chemistry": "che",
    "biology": "bio",
    "economics": "eco",
    "government": "gov",
    "literature in english": "lit", "literature": "lit",
    "christian religious studies": "crs",
    "islamic religious studies": "irs",
    "geography": "geo",
    "history": "his",
    "commerce": "com",
    "accounting": "acc",
    "agricultural science": "agr", "agriculture": "agr",
    "civic education": "civ",
    "computer studies": "csc",
    "french": "fre",
    "yoruba language": "yor", "yoruba": "yor",
    "arabic": "ara",
    "fine arts": "art", "fine art": "art",
    "music": "mus",
    "technical drawing": "tdr",
    "further mathematics": "fma",
    "health science": "hsc",
    "home economics": "hec",
    "social studies": "sst",
    "physical education": "ped",
    "animal husbandry": "anh",
    "economics": "eco",
    "igbo": "igb",
    "hausa": "hau",
    "typewriting": "typ",
    "book keeping": "bkp", "book-keeping": "bkp",
    "insurance": "ins",
    "marketing": "mkt",
    "data processing": "dpr",
    "basic electricity": "bel",
    "metal work": "met",
    "wood work": "wdw",
    "auto mechanics": "aut",
    "building construction": "bld",
    "electronics": "ele",
    "food and nutrition": "fdn",
    "clothing and textiles": "clt",
    "general mathematics": "mat",
}

# JAMB short code → our code (already short, just normalize)
JAMB_MAP = {
    "eng": "eng", "mat": "mat", "phy": "phy", "che": "che", "bio": "bio",
    "eco": "eco", "gov": "gov", "lit": "lit", "geo": "geo", "his": "his",
    "com": "com", "acc": "acc", "agr": "agr", "csc": "csc", "fre": "fre",
    "yor": "yor", "ara": "ara", "art": "art", "mus": "mus", "tdr": "tdr",
    "fma": "fma", "crs": "crs", "irs": "irs", "sst": "sst",
}

# Group keywords → expand to known subject codes in that group
SUBJECT_GROUPS = {
    "social science": ["eco", "gov", "his", "geo", "crs", "irs", "sst", "com"],  # must be before "science"
    "arts": ["lit", "gov", "crs", "irs", "his", "fre", "yor", "ara", "mus", "art"],
    "science": ["phy", "che", "bio", "agr", "fma", "geo"],
    "trade": ["com", "acc", "bkp", "mkt", "ins", "dpr"],
    "commercial": ["com", "acc", "bkp", "mkt", "ins", "eco"],
}


def normalize_subject(raw: str) -> str | None:
    cleaned = raw.strip().lower()
    if cleaned in SUBJECT_MAP:
        return SUBJECT_MAP[cleaned]
    # Partial match
    for name, code in SUBJECT_MAP.items():
        if name in cleaned:
            return code
    # Try JAMB short code
    if cleaned in JAMB_MAP:
        return JAMB_MAP[cleaned]
    return None


def parse_subject_string(raw: str) -> dict:
    """
    Returns:
    {
        "required": ["eng", "mat", ...],       # must have ALL of these
        "flexible": [["phy", "che", ...], ...]  # must have at least ONE from each group
    }
    """
    required = []
    flexible = []

    # Split on "and any subject from" or "or any subject from" boundaries
    # Example: "English Language, Mathematics, and any subject from Science, Trade"
    any_pattern = re.compile(
        r"(?:,?\s*and\s+)?any\s+(?:other\s+)?subject\s+from\s+(.+?)(?=,\s*and\s+any|$)",
        re.IGNORECASE
    )

    # Extract flexible groups first
    for match in any_pattern.finditer(raw):
        group_text = match.group(1)
        # Split group options by "or" or ","
        parts = re.split(r"\s+or\s+|,\s*", group_text)
        group_codes = []
        for part in parts:
            part = part.strip().rstrip(".")
            # Check if it's a named group
            part_lower = part.lower()
            matched_group = None
            for group_name, codes in sorted(SUBJECT_GROUPS.items(), key=lambda x: len(x[0]), reverse=True):
                if group_name in part_lower:
                    matched_group = codes
                    break
            if matched_group:
                group_codes.extend(matched_group)
            else:
                code = normalize_subject(part)
                if code:
                    group_codes.append(code)
        if group_codes:
            flexible.append(list(dict.fromkeys(group_codes)))  # deduplicate

    # Remove the "any subject from ..." portions before parsing fixed subjects
    fixed_portion = any_pattern.sub("", raw)
    # Also remove trailing conjunctions
    fixed_portion = re.sub(r"\s*(,\s*and|and)\s*$", "", fixed_portion)

    for part in re.split(r",\s*|\s+and\s+", fixed_portion):
        part = part.strip().rstrip(".")
        if not part or "any" in part.lower():
            continue
        code = normalize_subject(part)
        if code and code not in required:
            required.append(code)

    return {"required": required, "flexible": flexible}


def parse_jamb_string(raw: str) -> dict:
    """Same structure as parse_subject_string but handles JAMB short codes."""
    required = []
    flexible = []

    any_pattern = re.compile(
        r"(?:,?\s*and\s+)?any\s+(?:other\s+)?subject\s+from\s+(.+?)(?=,\s*and\s+any|$)",
        re.IGNORECASE
    )

    for match in any_pattern.finditer(raw):
        group_text = match.group(1)
        parts = re.split(r"\s+or\s+|,\s*", group_text)
        group_codes = []
        for part in parts:
            part = part.strip().rstrip(".")
            part_lower = part.lower()
            matched_group = None
            for group_name, codes in sorted(SUBJECT_GROUPS.items(), key=lambda x: len(x[0]), reverse=True):
                if group_name in part_lower:
                    matched_group = codes
                    break
            if matched_group:
                group_codes.extend(matched_group)
            else:
                code = JAMB_MAP.get(part_lower) or normalize_subject(part)
                if code:
                    group_codes.append(code)
        if group_codes:
            flexible.append(list(dict.fromkeys(group_codes)))

    fixed_portion = any_pattern.sub("", raw)
    fixed_portion = re.sub(r"\s*(,\s*and|and)\s*$", "", fixed_portion)

    for part in re.split(r",\s*|\s+or\s+|\s+and\s+", fixed_portion):
        part = part.strip().rstrip(".")
        if not part or "any" in part.lower():
            continue
        code = JAMB_MAP.get(part.lower()) or normalize_subject(part)
        if code and code not in required:
            required.append(code)

    return {"required": required, "flexible": flexible}


def main():
    with open(RAW_PATH, encoding="utf-8") as f:
        raw_data = json.load(f)

    normalized = {}
    for course, data in raw_data.items():
        if data.get("error"):
            continue
        normalized[course] = {
            "olevel": parse_subject_string(data.get("olevel_raw", "")),
            "jamb": parse_jamb_string(data.get("jamb_raw", "")),
        }
        print(f"✅ {course}")
        print(f"   O-Level: {normalized[course]['olevel']}")
        print(f"   JAMB:    {normalized[course]['jamb']}")

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(normalized, f, indent=2, ensure_ascii=False)

    print(f"\n🎉 Normalized {len(normalized)} courses → {OUT_PATH}")


if __name__ == "__main__":
    main()