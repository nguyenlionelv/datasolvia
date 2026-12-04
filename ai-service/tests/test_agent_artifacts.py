import asyncio
import hashlib
from uuid import uuid4

from fastapi.testclient import TestClient

from ai_service.config import Settings
from ai_service.main import create_app
from ai_service.persistence.models import ToolResourceRecord
from ai_service.schemas.artifacts import Artifact
from test_tools import setup


def test_artifact_stream_mime_integrity_and_relations(tmp_path):
    async def prepare():
        _, context, store, _, _, engine = await setup(tmp_path)
        artifacts = []
        try:
            for mime, suffix, content in [("application/json", "json", b'{"data":[]}'),
                                           ("image/png", "png", b"\x89PNG\r\n\x1a\nfixture"),
                                           ("image/svg+xml", "svg", b'<svg xmlns="http://www.w3.org/2000/svg"/>')]:
                identifier = str(uuid4())
                key = f"artifacts/{context.dataset_id}/{identifier}.{suffix}"
                path = store.storage.path(key)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
                artifact = Artifact(artifact_id=identifier, run_id=context.run_id, dataset_version_id=context.input_version_id,
                                    kind="figure_json" if suffix == "json" else "image", filename=f"chart.{suffix}",
                                    mime_type=mime, size_bytes=len(content), sha256=hashlib.sha256(content).hexdigest(),
                                    download_url=f"/api/v1/artifacts/{identifier}")
                async with store.sessions() as session:
                    session.add(ToolResourceRecord(id=identifier, dataset_id=context.dataset_id, run_id=context.run_id,
                                                   version_ref=context.input_version_id, kind=artifact.kind, storage_key=key,
                                                   sha256=artifact.sha256, details={"artifact": artifact.model_dump(mode="json"), "metadata": {}}))
                    await session.commit()
                artifacts.append((identifier, mime, path, content))
            return artifacts
        finally:
            await engine.dispose()

    artifacts = asyncio.run(prepare())
    with TestClient(create_app(Settings(tmp_path))) as client:
        for identifier, mime, path, content in artifacts:
            response = client.get(f"/internal/v1/artifacts/{identifier}")
            assert response.status_code == 200 and response.content == content
            assert response.headers["content-type"].startswith(mime)
            assert response.headers["x-content-type-options"] == "nosniff"
            assert response.headers["content-disposition"].startswith("attachment" if mime == "image/svg+xml" else "inline")
        assert client.get(f"/internal/v1/artifacts/{uuid4()}").status_code == 404
        identifier, _, path, _ = artifacts[0]
        path.write_bytes(b'{"modified":true}')
        assert client.get(f"/internal/v1/artifacts/{identifier}").status_code == 409

        async def detach():
            async with client.app.state.sessions() as session:
                record = await session.get(ToolResourceRecord, artifacts[1][0])
                record.version_ref = str(uuid4())
                await session.commit()

        client.portal.call(detach)
        assert client.get(f"/internal/v1/artifacts/{artifacts[1][0]}").status_code == 404
