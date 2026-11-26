import json
from ollama import AsyncClient, ResponseError
from pydantic import BaseModel, Field, ValidationError
from app.schemas.summary import SummaryFormat
from app.config import get_settings

settings = get_settings()

class SummarizerServiceError(Exception):
    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.status_code = status_code


class LLMSummaryResult(BaseModel):
    title: str = Field(description="Short descriptive title")
    summary: str = Field(description="Summary matching requested style")
    key_points: list[str] = Field(default_factory=list, description="Main takeaways")


def _build_prompt(text: str, style: SummaryFormat, max_words: int | None) -> str:
    style_guide = {
        SummaryFormat.BRIEF: "Write a concise, clear paragraph.",
        SummaryFormat.BULLETS: "Summarize as crisp bullet points in the summary field.",
        SummaryFormat.EXECUTIVE: "Write an executive summary highlighting key decisions, risks, and outcomes.",
    }[style]

    length_rule = (
        f"Keep the summary strictly under {max_words} words."
        if max_words is not None
        else "Keep it concise and well-proportioned to the source text."
    )

    return (
        f"Style instruction: {style_guide}\n"
        f"Length instruction: {length_rule}\n"
        f"Summarize only from the provided text without adding outside facts.\n\n"
        f"TEXT:\n{text}"
    )


async def summarize_text(
        text: str,
        style: SummaryFormat,
        max_words: int | None = None,
) -> LLMSummaryResult:
    # Derive Ollama host from e.g. "http://localhost:11434/v1" or "http://localhost:11434"
    host = settings.ollama_base_url.removesuffix("/v1").rstrip("/")

    try:
        async with AsyncClient(host=host, timeout=settings.ollama_timeout_seconds) as client:
            response = await client.chat(
                model=settings.ollama_model,
                messages=[
                    {"role": "system", "content": _build_prompt(text, style, max_words)},
                    {"role": "user", "content": f"Summarize this text into JSON:\n\n{text}"},
                ],
                format=LLMSummaryResult.model_json_schema(),
                options={"temperature": 0.2},
                keep_alive="15m",
            )
    except TimeoutError as exc:
        raise SummarizerServiceError("Local model request timed out", status_code=504) from exc
    except ResponseError as exc:
        raise SummarizerServiceError(
            f"Ollama returned an error ({exc.status_code}): {exc.error}",
            status_code=502,
        ) from exc
    except Exception as exc:
        raise SummarizerServiceError(f"Failed to reach local Ollama server: {exc}", status_code=502) from exc

    raw_content = response.message.content if response.message else None
    if not raw_content or not raw_content.strip():
        raise SummarizerServiceError("Local model returned an empty response", status_code=502)

    try:
        parsed_json = json.loads(raw_content)
        return LLMSummaryResult.model_validate(parsed_json)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise SummarizerServiceError(
            "Local model response did not match the expected summary schema",
            status_code=502,
        ) from exc