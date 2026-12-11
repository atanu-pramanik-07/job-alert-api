from functools import lru_cache
from langchain_google_genai import ChatGoogleGenerativeAI
from app.config import get_settings


@lru_cache
def get_llm() -> ChatGoogleGenerativeAI:
    """
    Returns Gemini 3.5 Flash-Lite via langchain-google-genai >= 4.5.4.
    Deprecated sampling parameters (temperature, top_p, top_k) are intentionally omitted.
    """
    settings = get_settings()
    return ChatGoogleGenerativeAI(
        model=settings.GEMINI_MODEL,
        api_key=settings.GOOGLE_API_KEY,
        max_retries=3,
    )