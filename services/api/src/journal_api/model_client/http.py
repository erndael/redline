import httpx

from journal_api.model_client.base import EmbedResult, ModelUnavailableError


class HttpModelClient:
    def __init__(self, base_url: str, timeout: float = 10.0) -> None:
        self._client = httpx.Client(base_url=base_url, timeout=timeout)

    def embed(self, texts: list[str]) -> EmbedResult:
        try:
            response = self._client.post("/embed", json={"texts": texts})
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ModelUnavailableError("model service request failed") from exc
        return EmbedResult.model_validate(response.json())

    def close(self) -> None:
        self._client.close()
