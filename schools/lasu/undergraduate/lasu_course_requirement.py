import json
import time
import requests
from bs4 import BeautifulSoup
from pathlib import Path

BASE_URL = "https://services.lidc.lasu.edu.ng/admissionscreening/courserequirement/index.php"

HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Content-Type": "application/x-www-form-urlencoded",
    "Referer": BASE_URL,
    "Origin": "https://services.lidc.lasu.edu.ng",
}


def get_course_options(session: requests.Session) -> dict:
    """Fetch the page and extract all course name -> value code mappings."""
    response = session.get(BASE_URL, timeout=15)
    soup = BeautifulSoup(response.text, "html.parser")
    options = {}
    for opt in soup.find_all("option"):
        value = opt.get("value", "").strip()
        text = opt.get_text(strip=True)
        if value:
            options[text] = value
    return options


def parse_result(soup: BeautifulSoup, course_name: str) -> dict | None:
    full_text = soup.get_text(separator="\n", strip=True)

    # Anchor on the course name appearing after "Check Requirement"
    marker = "Check Requirement"
    idx = full_text.find(marker)
    if idx == -1:
        return None
    result_section = full_text[idx:]

    olevel_raw = ""
    jamb_raw = ""

    lines = [l.strip() for l in result_section.splitlines() if l.strip()]
    for i, line in enumerate(lines):
        if "O-Level Subject" in line and i + 1 < len(lines):
            olevel_raw = lines[i + 1]
        if "JAMB UTME Subject" in line and i + 1 < len(lines):
            jamb_raw = lines[i + 1]

    if not olevel_raw and not jamb_raw:
        return None

    return {
        "olevel_raw": olevel_raw,
        "jamb_raw": jamb_raw,
    }


def scrape_all():
    output_path = Path("data/course_requirements.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    session.headers.update(HEADERS)

    print("📋 Fetching course list...")
    course_options = get_course_options(session)
    print(f"✅ Found {len(course_options)} courses\n")

    results = {}

    for i, (course_name, course_code) in enumerate(course_options.items(), 1):
        print(f"[{i}/{len(course_options)}] {course_name} (code: {course_code})...")

        try:
            response = session.post(
                BASE_URL,
                data={"course": course_code},
                timeout=15,
            )
            response.raise_for_status()
        except requests.RequestException as e:
            print(f"  ❌ Request failed: {e}")
            results[course_name] = {"olevel_raw": "", "jamb_raw": "", "error": True}
            continue

        soup = BeautifulSoup(response.text, "html.parser")
        parsed = parse_result(soup, course_name)

        if parsed:
            results[course_name] = parsed
            print(f"  ✅ O-Level: {parsed['olevel_raw']}")
            print(f"      JAMB:   {parsed['jamb_raw']}")
        else:
            print(f"  ⚠️  Could not parse result")
            results[course_name] = {"olevel_raw": "", "jamb_raw": "", "error": True}

        time.sleep(0.5)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    errors = sum(1 for v in results.values() if v.get("error"))
    print(f"\n🎉 Done. {len(results) - errors}/{len(results)} scraped successfully.")
    print(f"📁 Saved to {output_path}")


if __name__ == "__main__":
    scrape_all()