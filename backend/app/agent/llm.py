from langchain_groq import ChatGroq

from app.config import settings


def get_llm(large: bool = False, temperature: float = 0.2):
    """Returns a ChatGroq client.

    `large=True` swaps to llama-3.3-70b-versatile for turns that need
    heavier reasoning (e.g. free-text entity extraction with several
    fields at once). The primary, cheaper model is gemma2-9b-it, used for
    routing / simple tool selection, per the task's required tech stack.
    """
    model = settings.groq_model_large if large else settings.groq_model
    return ChatGroq(
        api_key=settings.groq_api_key,
        model=model,
        temperature=temperature,
    )
