import httpx
from pydantic import BaseModel

from journal_api.model_client.base import EmbedResult, ModelUnavailableError

CONNECT_TIMEOUT_SECONDS = 2.0


class InfoResponse(BaseModel):
    version: str


class HttpModelClient:
    def __init__(
        self,
        base_url: str,
        timeout: float = 10.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._client = httpx.Client(
            base_url=base_url,
            timeout=httpx.Timeout(
                timeout, connect=min(timeout, CONNECT_TIMEOUT_SECONDS)
            ),
            transport=transport,
        )

    def embed(self, texts: list[str]) -> EmbedResult:
        try:
            response = self._client.post("/embed", json={"texts": texts})
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ModelUnavailableError("model service request failed") from exc
        return EmbedResult.model_validate(response.json())

    def version(self) -> str:
        try:
            response = self._client.get("/info", timeout=2.0)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ModelUnavailableError("model service unavailable") from exc
        return InfoResponse.model_validate(response.json()).version

    def close(self) -> None:
        self._client.close()
