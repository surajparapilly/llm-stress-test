"""Anthropic client using the Message Batches API.

Credentials come from the environment (ANTHROPIC_API_KEY). Nothing here reads or logs them.
Sampling parameters are never sent: the phase 1 models reject non-default values.
"""

from concurrent.futures import ThreadPoolExecutor

import anthropic

from clients.base import BatchResult, LLMRequest, LLMResponse, SubmissionRejected

FINISH_REASONS = {"end_turn": "stop", "stop_sequence": "stop", "max_tokens": "length",
                  "refusal": "refusal"}


def build_params(request: LLMRequest) -> dict:
    params = {
        "model": request.model,
        "max_tokens": request.max_tokens,
        "system": request.system,
        "messages": [{"role": "user", "content": request.user}],
    }
    if request.thinking is not None:
        params["thinking"] = request.thinking
    if request.effort is not None:
        params["output_config"] = {"effort": request.effort}
    return params


def normalise(message) -> LLMResponse:
    usage = message.usage
    details = getattr(usage, "output_tokens_details", None)
    stop_details = getattr(message, "stop_details", None)
    return LLMResponse(
        model_returned=message.model,
        text="".join(block.text for block in message.content if block.type == "text"),
        finish_reason=FINISH_REASONS.get(message.stop_reason, str(message.stop_reason)),
        stop_reason_raw=message.stop_reason,
        stop_category=getattr(stop_details, "category", None),
        input_tokens=(usage.input_tokens
                      + (getattr(usage, "cache_creation_input_tokens", None) or 0)
                      + (getattr(usage, "cache_read_input_tokens", None) or 0)),
        output_tokens=usage.output_tokens,
        reasoning_tokens=getattr(details, "thinking_tokens", None),
    )


class AnthropicClient:
    provider = "anthropic"

    def __init__(self, max_retries: int = 5, count_workers: int = 4, client=None):
        # The SDK retries 429 and 5xx responses with exponential backoff.
        self._client = client or anthropic.Anthropic(max_retries=max_retries)
        self._count_workers = count_workers

    def _count_one(self, request: LLMRequest) -> int:
        params = build_params(request)
        del params["max_tokens"]
        return self._client.messages.count_tokens(**params).input_tokens

    def count_tokens(self, requests: list[LLMRequest]) -> list[int]:
        with ThreadPoolExecutor(max_workers=self._count_workers) as pool:
            return list(pool.map(self._count_one, requests))

    def submit(self, requests: list[tuple[str, LLMRequest]]) -> str:
        payload = [{"custom_id": cid, "params": build_params(r)} for cid, r in requests]
        try:
            # No automatic retry: retrying a create after a timeout could pay for two batches.
            batch = self._client.with_options(max_retries=0).messages.batches.create(
                requests=payload)
        except anthropic.APIStatusError as error:
            if error.status_code < 500:
                raise SubmissionRejected(f"{error.status_code}: {error.message}") from error
            raise
        return batch.id

    def is_finished(self, batch_id: str) -> bool:
        return self._client.messages.batches.retrieve(batch_id).processing_status == "ended"

    def results(self, batch_id: str):
        for entry in self._client.messages.batches.results(batch_id):
            outcome = entry.result
            if outcome.type == "succeeded":
                yield BatchResult(entry.custom_id, normalise(outcome.message))
            elif outcome.type == "errored":
                detail = outcome.error.error
                yield BatchResult(entry.custom_id, None, f"{detail.type}: {detail.message}",
                                  retryable=detail.type != "invalid_request_error")
            else:  # canceled or expired
                yield BatchResult(entry.custom_id, None, outcome.type)
