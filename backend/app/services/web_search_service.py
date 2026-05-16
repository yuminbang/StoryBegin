from typing import Any, Dict, List

from app.services.researcher_service import ResearcherService


async def search_web_inspirations(
    query: str,
    *,
    max_results: int = 5,
    search_depth: str = "basic",
) -> List[Dict[str, Any]]:
    """
    Unified web-search wrapper for workflow agents.

    Returns normalized items:
    {
      "title": str,
      "url": str,
      "content": str,
      "score": float,
      "source": "tvly_web_search"
    }
    """
    cleaned_query = str(query or "").strip()
    if not cleaned_query:
        return []

    limited_results = max(1, min(int(max_results or 5), 10))
    normalized_depth = str(search_depth or "basic").strip().lower()
    if normalized_depth not in {"basic", "advanced"}:
        normalized_depth = "basic"

    service = ResearcherService()
    try:
        results = await service.search(
            cleaned_query,
            max_results=limited_results,
            search_depth=normalized_depth,
        )
        normalized: List[Dict[str, Any]] = []
        for item in results[:limited_results]:
            normalized.append(
                {
                    "title": str(getattr(item, "title", "") or "").strip(),
                    "url": str(getattr(item, "url", "") or "").strip(),
                    "content": str(getattr(item, "content", "") or "").strip(),
                    "score": float(getattr(item, "score", 0.0) or 0.0),
                    "source": "tvly_web_search",
                }
            )
        return normalized
    finally:
        await service.close()

