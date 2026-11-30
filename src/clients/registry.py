"""Map a provider name from config/models.yaml to a client. Add new providers here."""

from clients.base import BatchClient


def create(provider: str, **options) -> BatchClient:
    if provider == "anthropic":
        from clients.anthropic import AnthropicClient
        return AnthropicClient(**options)
    raise ValueError(f"no client for provider {provider!r} yet (deferred to a later phase)")
