from app.config import retriever


def get_rag_context(query: str) -> str:
    matched_segments = retriever.invoke(query)
    return "\n".join(segment.page_content for segment in matched_segments)