from journal_api.model_client.fake import FakeModelClient


def test_version_matches_the_version_embed_reports() -> None:
    client = FakeModelClient()

    assert client.version() == "fake-1"
    assert client.version() == client.embed(["anything"]).model_version
