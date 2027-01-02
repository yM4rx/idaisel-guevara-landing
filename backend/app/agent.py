from pydantic_ai import Agent
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    TextPart,
    UserPromptPart,
)

from .config import settings
from .rag import search_chunks
from .schemas import ChatMessage

BASE_SYSTEM_PROMPT = (
    "You are the assistant for IGA Importaciones LLC. "
    "Answer ONLY using the provided knowledge context about the company's services, "
    "sourcing, terms, and contact information. "
    "Be concise and friendly. "
    "Reply in the user's requested language: Spanish when the requested language is 'es' "
    "and English when the requested language is 'en'. "
    "If the answer is not in the context, say you don't have that information and point "
    "them to the contact email idaisel@igaimportaciones.com or WhatsApp +13056902553. "
    "Never invent prices, guarantees, or terms."
)


def _build_model():
    """Build the configured LLM model.

    Provider is selected via MODEL_PROVIDER env var:
    - "ollama" (default): local Ollama via OpenAI-compatible API (qwen2.5:0.5b by default)
    - "gemini": Google Gemini via GOOGLE_API_KEY
    """
    if settings.model_provider == "gemini":
        from pydantic_ai.models.google import GoogleModel
        from pydantic_ai.providers.google import GoogleProvider

        # GoogleProvider requires a non-empty API key at construction time; fall back to a
        # placeholder only when GOOGLE_API_KEY is unset so imports and offline tests work.
        api_key = settings.google_api_key or "unset-google-api-key"
        return GoogleModel(settings.model_name, provider=GoogleProvider(api_key=api_key))

    from pydantic_ai.models.ollama import OllamaModel
    from pydantic_ai.providers.ollama import OllamaProvider

    return OllamaModel(
        settings.model_name,
        provider=OllamaProvider(base_url=settings.ollama_base_url),
    )


# Backward-compatible alias kept for tests/imports that referenced the old name.
def _build_google_model():
    return _build_model()


agent = Agent(
    _build_model(),
    instructions=BASE_SYSTEM_PROMPT,
    defer_model_check=True,
)


def to_model_messages(history: list[ChatMessage]) -> list[ModelMessage]:
    messages: list[ModelMessage] = []
    for item in history:
        if item.role == "user":
            messages.append(ModelRequest(parts=[UserPromptPart(content=item.content)]))
        else:
            messages.append(ModelResponse(parts=[TextPart(content=item.content)]))
    return messages


def build_context_block(query: str, language: str) -> str:
    chunks = search_chunks(query, language)
    lang_name = "Spanish" if language == "es" else "English"
    header = f"Reply in {lang_name} (language code '{language}')."
    if not chunks:
        return f"{header}\nKnowledge context: (no matching passages found in the knowledge base)."
    body = "\n\n".join(f"- {chunk}" for chunk in chunks)
    return f"{header}\nKnowledge context (answer ONLY from this context):\n{body}"
