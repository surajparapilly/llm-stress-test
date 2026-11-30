"""The Anthropic client's request building and response parsing, with no network access."""

from types import SimpleNamespace as NS

from clients.anthropic import build_params, normalise
from clients.base import LLMRequest
from common import models_config
from runner import make_request

PROMPT = {"system_prompt": "s", "user_prompt": "u", "max_tokens": 10}


def test_haiku_runs_with_thinking_disabled_and_no_sampling_parameters():
    model = models_config()["haiku"]
    params = build_params(make_request(model, "C0", PROMPT))
    assert params["model"] == "claude-haiku-5-5"
    assert params["thinking"] == {"type": "disabled"}
    assert params["output_config"] == {"effort": "medium"}
    assert not {"temperature", "top_p", "top_k"} & set(params)
    assert build_params(make_request(model, "C1", PROMPT))["output_config"] == {"effort": "low"}


def test_omitted_thinking_is_not_sent():
    params = build_params(LLMRequest("m", "s", "u", 5))
    assert "thinking" not in params and "output_config" not in params


def test_normalise_reads_text_blocks_and_usage():
    message = NS(
        model="claude-haiku-5-5", stop_reason="max_tokens", stop_details=None,
        content=[NS(type="thinking"), NS(type="text", text="ANSWER: 4")],
        usage=NS(input_tokens=11, output_tokens=7, cache_creation_input_tokens=None,
                 cache_read_input_tokens=None, output_tokens_details=NS(thinking_tokens=3)))
    response = normalise(message)
    assert (response.text, response.finish_reason) == ("ANSWER: 4", "length")
    assert (response.input_tokens, response.output_tokens, response.reasoning_tokens) == (11, 7, 3)
