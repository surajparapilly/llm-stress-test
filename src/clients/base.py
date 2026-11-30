"""Provider-neutral request and response types shared by all clients."""

from collections.abc import Iterable
from dataclasses import asdict, dataclass
from typing import Protocol


@dataclass(frozen=True)
class LLMRequest:
    model: str
    system: str
    user: str
    max_tokens: int
    thinking: dict | None = None  # None means "do not send"
    effort: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class LLMResponse:
    model_returned: str
    text: str
    finish_reason: str  # "stop", "length", "refusal" or the provider's own value
    stop_reason_raw: str | None
    stop_category: str | None
    input_tokens: int
    output_tokens: int
    reasoning_tokens: int | None  # None when the provider does not report it


@dataclass(frozen=True)
class BatchResult:
    custom_id: str
    response: LLMResponse | None
    error: str | None = None
    retryable: bool = True


class BatchClient(Protocol):
    provider: str

    def count_tokens(self, requests: list[LLMRequest]) -> list[int]: ...

    def submit(self, requests: list[tuple[str, LLMRequest]]) -> str: ...

    def is_finished(self, batch_id: str) -> bool: ...

    def results(self, batch_id: str) -> Iterable[BatchResult]: ...


class SubmissionRejected(Exception):
    """The provider refused the batch, so it was definitely not created."""
