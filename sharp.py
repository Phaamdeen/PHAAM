import shutil
#shutil.rmtree("./chroma_db")

import json
from pathlib import Path

data = json.load(open("schools/lasu/undergraduate/data/course_requirements_normalized.json"))

user_olevel = {"eng", "mat", "eco", "gov", "com"}
user_jamb = {"eng", "mat", "eco", "com"}

for course, reqs in data.items():
    ol = reqs["olevel"]
    jb = reqs["jamb"]
    ol_slots = len(ol["required"]) + len(ol.get("flexible", []))
    jb_slots = len(jb["required"]) + len(jb.get("flexible", []))
    if ol_slots < 5 or jb_slots < 4:
        print(f"FILTERED OUT: {course} | ol_slots={ol_slots} jb_slots={jb_slots}")