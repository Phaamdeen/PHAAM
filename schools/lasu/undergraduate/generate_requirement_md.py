import json
from pathlib import Path

JSON_PATH = Path("data/course_requirements_normalized.json")
MD_PATH = Path("lasu_course_requirements.md")

# Reverse lookup: code → full name for readable output
CODE_TO_NAME = {
    "eng": "English Language", "mat": "Mathematics", "phy": "Physics",
    "che": "Chemistry", "bio": "Biology", "eco": "Economics",
    "gov": "Government", "lit": "Literature in English", "geo": "Geography",
    "crs": "Christian Religious Studies", "irs": "Islamic Religious Studies",
    "his": "History", "com": "Commerce", "acc": "Accounting",
    "agr": "Agricultural Science", "csc": "Computer Studies",
    "fre": "French", "yor": "Yoruba", "ara": "Arabic", "art": "Fine Arts",
    "mus": "Music", "tdr": "Technical Drawing", "fma": "Further Mathematics",
    "hsc": "Health Science", "hec": "Home Economics", "sst": "Social Studies",
    "ped": "Physical Education", "anh": "Animal Husbandry", "bkp": "Book Keeping",
    "mkt": "Marketing", "ins": "Insurance", "dpr": "Data Processing",
    "civ": "Civic Education",
}


def readable(codes: list[str]) -> str:
    return ", ".join(CODE_TO_NAME.get(c, c.upper()) for c in codes)


def format_flexible(groups: list[list]) -> str:
    if not groups:
        return ""
    parts = []
    for group in groups:
        options = ", ".join(CODE_TO_NAME.get(c, c.upper()) for c in group)
        parts.append(f"any one of ({options})")
    return " and ".join(parts)


def main():
    with open(JSON_PATH, encoding="utf-8") as f:
        data = json.load(f)

    MD_PATH.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# LASU Course Requirements\n"]

    for course, reqs in data.items():
        ol = reqs["olevel"]
        jb = reqs["jamb"]

        ol_required = readable(ol["required"])
        ol_flexible = format_flexible(ol.get("flexible", []))
        jb_required = readable(jb["required"])
        jb_flexible = format_flexible(jb.get("flexible", []))

        ol_full = ol_required
        if ol_flexible:
            ol_full += f", and {ol_flexible}"

        jb_full = jb_required
        if jb_flexible:
            jb_full += f", and {jb_flexible}"

        lines.append(f"## {course}\n")
        lines.append(
            f"The O'Level subject requirements for {course} at LASU are: {ol_full}."
        )
        lines.append(
            f"The JAMB UTME subject requirements for {course} at LASU are: {jb_full}."
        )
        lines.append(
            f"To gain admission into {course} at LASU, a candidate must have "
            f"the following O'Level subjects: {ol_full}. "
            f"The required JAMB subjects are: {jb_full}.\n"
        )

    MD_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"✅ Generated {len(data)} course entries → {MD_PATH}")


if __name__ == "__main__":
    main()