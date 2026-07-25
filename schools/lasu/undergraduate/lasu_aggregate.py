from app.matching import COURSE_REQUIREMENTS, _normalize

ENGINEERING_COURSES = {
    "aeronautic and astronautic engineering",
    "chemical engineering",
    "civil engineering",
    "electronics and computer engineering",
    "industrial engineering and production",
    "mechanical engineering",
}

POINTS_SCALE = {"A1": 8, "B2": 7, "B3": 6, "C4": 5, "C5": 4, "C6": 3}


def is_engineering(course_name: str) -> bool:
    return course_name.lower().strip() in ENGINEERING_COURSES


def get_qualifying_subjects(
    course_name: str,
    olevel_results: dict,
) -> tuple[dict, bool, str]:
    """
    Filter user's O'Level subjects to only those that satisfy the course requirements.
    Returns (qualifying_subjects, met_requirements, reason_if_not_met)
    """
    course_data = None
    for name, data in COURSE_REQUIREMENTS.items():
        if name.lower() == course_name.lower().strip():
            course_data = data
            break

    if course_data is None:
        return {}, False, f"Course '{course_name}' not found in LASU's course list."

    user_subjects = _normalize(set(olevel_results.keys()))
    ol_reqs = course_data["olevel"]

    # Check fixed required subjects
    missing_required = [s for s in ol_reqs["required"] if s not in user_subjects]
    if missing_required:
        return {}, False, (
            f"You do not meet the O'Level subject combination for {course_name}. "
            f"You are missing the following required subjects: "
            f"{', '.join(s.upper() for s in missing_required)}."
        )

    # Check flexible groups
    unsatisfied_flexible = []
    for group in ol_reqs.get("flexible", []):
        if not any(s in user_subjects for s in group):
            unsatisfied_flexible.append(group)

    if unsatisfied_flexible:
        readable_groups = [
            "one of (" + ", ".join(s.upper() for s in group) + ")"
            for group in unsatisfied_flexible
        ]
        return {}, False, (
            f"You do not meet the O'Level subject combination for {course_name}. "
            f"You are still missing: {', '.join(readable_groups)}."
        )

    # Build qualifying subjects
    all_valid = set(ol_reqs["required"])
    for group in ol_reqs.get("flexible", []):
        all_valid.update(group)

    qualifying = {
        subj: grade
        for subj, grade in olevel_results.items()
        if subj.lower() in all_valid
    }

    return qualifying, True, ""


def compute_screening_aggregate(
    jamb_score: int,
    olevel_results: dict,
    second_sitting_subjects: set,
    course_name: str = None,
) -> dict:
    # Gate: course must be specified
    if not course_name:
        return {
            "eligible": False,
            "reason": (
                "Please specify the course you are applying for so I can "
                "calculate your aggregate based on the correct subject combination."
            ),
            "aggregate": None,
        }

    # Gate: check O'Level combination
    qualifying_subjects, met, reason = get_qualifying_subjects(
        course_name, olevel_results
    )
    if not met:
        return {"eligible": False, "reason": reason, "aggregate": None}

    # Determine top N based on Engineering + two sittings rule
    is_split = len(second_sitting_subjects) > 0
    eng_two_sitting = is_engineering(course_name) and is_split
    top_n = 6 if eng_two_sitting else 5

    # Rank qualifying subjects, take top N
    scored_subjects = [
        (subject, POINTS_SCALE.get(grade.upper(), 0))
        for subject, grade in qualifying_subjects.items()
    ]
    top_n_subjects = sorted(scored_subjects, key=lambda x: x[1], reverse=True)[:top_n]
    olevel_raw_total = sum(points for _, points in top_n_subjects)

    # Apply 10% penalty per subject if two sittings
    sitting_penalty = 0.0
    if is_split:
        penalized_subjects = [
            (subj, round(points * 0.9, 4))  # 10% deducted = 90% retained
            for subj, points in top_n_subjects
        ]
        sitting_penalty = round(
            sum(points for _, points in top_n_subjects) -
            sum(points for _, points in penalized_subjects), 2
        )
        penalized_total = sum(points for _, points in penalized_subjects)
    else:
        penalized_subjects = top_n_subjects
        penalized_total = olevel_raw_total

    # Scale to 40 for Engineering two-sittings (max raw for 6 subjects = 33)
    if eng_two_sitting:
        max_raw = sum(sorted(POINTS_SCALE.values(), reverse=True)[:6])  # 33
        olevel_contribution = round((penalized_total / max_raw) * 40, 2)
        scale_note = f"Scaled from {penalized_total}/{max_raw} → /40"
    else:
        olevel_contribution = round(penalized_total, 2)
        scale_note = None

    # JAMB contribution
    jamb_contribution = round((jamb_score / 400) * 60, 2) if jamb_score else 0.0

    final_aggregate = round(jamb_contribution + olevel_contribution, 2)

    return {
        "eligible": True,
        "aggregate": final_aggregate,
        "jamb_contribution": jamb_contribution,
        "olevel_raw_total": olevel_raw_total,
        "olevel_contribution": min(olevel_contribution, 40),
        "penalty": sitting_penalty,
        "is_split_sitting": is_split,
        "is_engineering_two_sitting": eng_two_sitting,
        "top_subjects": [
            {"subject": s, "raw": p, "after_penalty": round(p * 0.9, 4) if is_split else p}
            for s, p in top_n_subjects
        ],
        "scale_note": scale_note,
        "course": course_name,
    }