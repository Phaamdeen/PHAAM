from langchain_core.prompts import ChatPromptTemplate
from app.config import llm
from app.schemas import ExtractedAdmissionData

extraction_prompt = ChatPromptTemplate.from_messages([
    ("human", (
        "INSTRUCTIONS:\n"
        "You are an expert admissions data parser. Extract the following from the user message:\n"
        "1. JAMB score (integer, 0-400)\n"
        "2. JAMB subjects (normalize to 3-letter codes)\n"
        "3. O'Level sittings — return as a LIST OF FLAT DICTS only. "
        "Each dict maps subject code directly to grade. "
        "CORRECT example: [{{'eng': 'A1', 'mat': 'B2'}}] "
        "WRONG example: [{{'subjects': {{'eng': 'A1'}}}}]\n"
        "4. Requested course (the specific course the user is asking about, if any)\n\n"
        "SUBJECT NORMALIZATION PROTOCOL:\n"
        "- mathematics/maths/math/mat -> 'mat'\n"
        "- english language/english/eng -> 'eng'\n"
        "- physics/phy -> 'phy'\n"
        "- chemistry/chem/che -> 'che'\n"
        "- biology/bio -> 'bio'\n"
        "- economics/eco -> 'eco'\n"
        "- government/govt/gov -> 'gov'\n"
        "- literature in english/literature/lit -> 'lit'\n"
        "- geography/geo -> 'geo'\n"
        "- christian religious studies/crs -> 'crs'\n"
        "- islamic religious studies/irs -> 'irs'\n"
        "- commerce/com -> 'com'\n"
        "- accounting/acc -> 'acc'\n"
        "- agricultural science/agr -> 'agr'\n"
        "- further mathematics/f.math/fmath/fma -> 'fma'\n"
        "- computer studies/csc -> 'csc'\n"
        "- french/fre -> 'fre'\n"
        "- yoruba/yor -> 'yor'\n"
        "- arabic/ara -> 'ara'\n\n"
        "RULES:\n"
        "- If the user mentions two separate exam results (e.g. WAEC + NECO), "
        "put them in separate dicts in the sittings list.\n"
        "- If only one sitting is mentioned, use a single dict in the list.\n"
        "- NEVER nest subjects inside another key like 'subjects' or 'grades'.\n"
        "- Grades must always be capitalized: A1, B2, B3, C4, C5, C6.\n"
        "- requested_course must match the exact LASU course name as closely as possible.\n"
        "- If no specific course is mentioned, requested_course is null.\n\n"
        "USER MESSAGE:\n"
        "{user_message}"
    ))
])

extractor_chain = extraction_prompt | llm.with_structured_output(
    ExtractedAdmissionData,
    method="function_calling"
)