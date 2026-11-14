import json
from pathlib import Path
import re
import difflib
_data_path = Path(__file__).resolve().parent.parent / "schools" / "lasu" / "undergraduate" / "data" / "course_requirements_normalized.json"

with open(_data_path, encoding="utf-8") as f:
    COURSE_REQUIREMENTS: dict = json.load(f)


def _normalize(subjects: list | set) -> set:
    return {s.lower().strip() for s in subjects}


def _satisfies(requirements: dict, user_subjects: set) -> tuple[bool, list, list]:
    """
    Check if user_subjects satisfies both required and flexible slots.
    Returns (eligible, missing_required, unsatisfied_flexible_groups)
    """
    user = _normalize(user_subjects)

    missing_required = [s for s in requirements["required"] if s not in user]

    unsatisfied_flexible = []
    for group in requirements.get("flexible", []):
        if not any(s in user for s in group):
            unsatisfied_flexible.append(group)

    eligible = len(missing_required) == 0 and len(unsatisfied_flexible) == 0
    return eligible, missing_required, unsatisfied_flexible


def get_course_requirements(course_name: str) -> dict | None:
    """Case-insensitive course lookup."""
    for name, data in COURSE_REQUIREMENTS.items():
        if name.lower() == course_name.lower().strip():
            return {"course": name, **data}
    return None


def _canon(text: str) -> str:
    """Normalize for comparison: lowercase, '&' -> 'and', strip punctuation."""
    text = text.lower().replace("&", " and ")
    text = re.sub(r"[^a-z0-9 ]", " ", text)
    return " ".join(text.split())


_CANON_TO_NAME = {_canon(name): name for name in COURSE_REQUIREMENTS}


def resolve_course(course_name: str, cutoff: float = 0.85) -> str | None:
    """
    Map whatever the user typed to the official LASU course name.
    Returns the canonical name, or None if nothing is close enough.
    """
    canon = _canon(course_name)
    if canon in _CANON_TO_NAME:  # exact match after normalization
        return _CANON_TO_NAME[canon]

    close = difflib.get_close_matches(canon, _CANON_TO_NAME.keys(), n=1, cutoff=cutoff)
    return _CANON_TO_NAME[close[0]] if close else None


def course_exists(course_name: str) -> bool:
    return resolve_course(course_name) is not None


def find_similar_courses(course_name: str, limit: int = 3) -> list[str]:
    """Closest official course names, for 'did you mean' suggestions."""
    close = difflib.get_close_matches(
        _canon(course_name), _CANON_TO_NAME.keys(), n=limit, cutoff=0.5
    )
    return [_CANON_TO_NAME[c] for c in close]


def check_eligibility(
    course_name: str,
    user_olevel_subjects: set,
    user_jamb_subjects: set,
) -> dict:
    req = get_course_requirements(course_name)
    if req is None:
        return {"found": False}

    ol_eligible, ol_missing_req, ol_missing_flex = _satisfies(req["olevel"], user_olevel_subjects)
    jb_eligible, jb_missing_req, jb_missing_flex = _satisfies(req["jamb"], user_jamb_subjects)

    return {
        "found": True,
        "course": req["course"],
        "eligible": ol_eligible and jb_eligible,
        "olevel": {
            "eligible": ol_eligible,
            "required": req["olevel"]["required"],
            "flexible": req["olevel"].get("flexible", []),
            "missing_required": ol_missing_req,
            "missing_flexible": ol_missing_flex,
        },
        "jamb": {
            "eligible": jb_eligible,
            "required": req["jamb"]["required"],
            "flexible": req["jamb"].get("flexible", []),
            "missing_required": jb_missing_req,
            "missing_flexible": jb_missing_flex,
        },
    }


def suggest_courses(
    user_olevel_subjects: set,
    user_jamb_subjects: set,
) -> list[dict]:
    """Return all courses the user fully qualifies for on both O'Level and JAMB."""
    eligible = []

    for course_name, data in COURSE_REQUIREMENTS.items():
        ol_eligible, _, _ = _satisfies(data["olevel"], user_olevel_subjects)
        jb_eligible, _, _ = _satisfies(data["jamb"], user_jamb_subjects)

        if ol_eligible and jb_eligible:
            eligible.append({"course": course_name})

    return sorted(eligible, key=lambda x: x["course"])


def format_eligibility_block(result: dict) -> str:
    """Convert eligibility result into a block for the synthesis prompt."""
    if not result["found"]:
        return "Course not found in LASU's course list."

    if result["eligible"]:
        return (
            f"✅ {result['course']}: Subject combination is ELIGIBLE.\n"
            f"   O-Level required: {result['olevel']['required']}\n"
            f"   JAMB required: {result['jamb']['required']}\n"
        )

    lines = [f"❌ {result['course']}: Subject combination is NOT ELIGIBLE."]
    if result["olevel"]["missing_required"]:
        lines.append(
            f"   Missing O-Level (required): {result['olevel']['missing_required']}"
        )
    if result["olevel"]["missing_flexible"]:
        lines.append(
            f"   Missing O-Level (need one from each): {result['olevel']['missing_flexible']}"
        )
    if result["jamb"]["missing_required"]:
        lines.append(
            f"   Missing JAMB (required): {result['jamb']['missing_required']}"
        )
    if result["jamb"]["missing_flexible"]:
        lines.append(
            f"   Missing JAMB (need one from each): {result['jamb']['missing_flexible']}"
        )
    return "\n".join(lines)


def format_suggestions_block(suggestions: list[dict]) -> str:
    """Convert suggestion list into a block for the synthesis prompt."""
    if not suggestions:
        return "No LASU courses fully match the provided subject combination."
    lines = [f"- {s['course']}" for s in suggestions]
    return "Courses you qualify for based on your subjects:\n" + "\n".join(lines)