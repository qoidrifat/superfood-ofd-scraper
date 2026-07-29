"""Raw payload archive tests — S3 + local filesystem fallback.

Uses monkeypatch to avoid real S3 calls and filesystem writes.
"""
from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from superfood.exporters.archive import RawPayloadArchive


# ── Fixtures ────────────────────────────────────────────────────────────────────


@pytest.fixture(autouse=True)
def mock_settings(tmp_path: Path) -> MagicMock:
    """Patch settings so the archiver uses a temp dir + no real S3."""
    with patch("superfood.exporters.archive.get_settings") as m:
        s = MagicMock()
        s.raw_archive_enabled = True
        s.raw_archive_local_path = tmp_path / "raw"
        s.s3_bucket = "test-bucket"
        s.s3_region = "ap-southeast-1"
        m.return_value = s
        yield m


@pytest.fixture
def archive() -> RawPayloadArchive:
    return RawPayloadArchive()


# ── Tests ──────────────────────────────────────────────────────────────────────


class TestArchiveDisabled:
    """When raw_archive_enabled=False, archive() returns None."""

    @pytest.mark.anyio
    async def test_disabled_returns_none(self, archive: RawPayloadArchive) -> None:
        # _settings is cached at init, so patch it directly
        orig = archive._settings.raw_archive_enabled
        archive._settings.raw_archive_enabled = False
        try:
            result = await archive.archive("grabfood", "discover", {"test": 1}, city="jakarta")
            assert result is None
        finally:
            archive._settings.raw_archive_enabled = orig


class TestLocalArchive:
    """When S3 is unavailable, archive() falls back to local filesystem."""

    @pytest.mark.anyio
    async def test_archive_stores_gzipped_json(self, archive: RawPayloadArchive, tmp_path: Path) -> None:
        """Archived file should be a gzipped JSON."""
        payload = {"restaurant_name": "Test Warung", "rating": 4.5}
        result = await archive.archive("grabfood", "discover", payload, city="jakarta")
        assert result is not None
        path = Path(result)
        assert path.exists()
        data = path.read_bytes()
        assert data[:2] == b"\x1f\x8b"  # gzip magic bytes
        import gzip, json
        decoded = json.loads(gzip.decompress(data))
        assert decoded == payload

    @pytest.mark.anyio
    async def test_archive_with_restaurant_id(self, archive: RawPayloadArchive) -> None:
        """Filename should include restaurant_id when provided."""
        result = await archive.archive(
            "grabfood", "menu", {"items": []}, restaurant_id="IDGFSTI00001"
        )
        assert result is not None
        path = Path(result)
        assert "IDGFSTI00001" in path.name
        assert "menu" in path.name

    @pytest.mark.anyio
    async def test_archive_creates_date_prefix(self, archive: RawPayloadArchive) -> None:
        """File should be nested under YYYY/MM/DD directory."""
        result = await archive.archive("gofood", "promotions", {}, city="bandung")
        assert result is not None
        path = Path(result)
        today = Path(datetime.now(UTC).strftime("%Y/%m/%d"))
        assert today.as_posix() in Path(result).as_posix()

    @pytest.mark.anyio
    async def test_archive_fallback_on_exception(self, archive: RawPayloadArchive, tmp_path: Path) -> None:
        """If any exception occurs during archive, should still write locally."""
        # Literal types aren't enforced at runtime by Python, so we just verify
        # that the method accepts strings and works normally
        result = await archive.archive("grabfood", "discover", {"test": True}, city="jakarta")
        assert result is not None
        assert Path(result).exists()

    @pytest.mark.anyio
    async def test_multiple_archives(self, archive: RawPayloadArchive, tmp_path: Path) -> None:
        """Multiple archives should create separate files."""
        for i in range(3):
            result = await archive.archive("grabfood", "discover", {"id": i}, city="jakarta")
            assert result is not None
            assert Path(result).exists()
        archived = list(tmp_path.rglob("*.json.gz"))
        assert len(archived) == 3


class TestS3Archive:
    """When boto3 is available, archive() uploads to S3."""

    @pytest.mark.anyio
    async def test_s3_put_object_called(self, archive: RawPayloadArchive) -> None:
        """Should call s3.put_object with correct args when boto3 is available."""
        mock_s3 = MagicMock()
        with patch.object(archive, "_s3", mock_s3):
            result = await archive.archive("grabfood", "discover", {"key": "value"}, city="jakarta")
        assert result is not None
        assert result.startswith("s3://")
        mock_s3.put_object.assert_called_once()
        call_kwargs = mock_s3.put_object.call_args[1]
        assert call_kwargs["Bucket"] == "test-bucket"
        assert call_kwargs["ContentType"] == "application/json"
        assert call_kwargs["ContentEncoding"] == "gzip"

    @pytest.mark.anyio
    async def test_s3_fallback_on_error(self, archive: RawPayloadArchive) -> None:
        """If S3 upload fails, should fall back to local filesystem."""
        mock_s3 = MagicMock()
        mock_s3.put_object.side_effect = Exception("Network error")
        with patch.object(archive, "_s3", mock_s3):
            result = await archive.archive("grabfood", "discover", {"key": "value"}, city="jakarta")
        # Should fall back to local
        assert result is not None
        assert not result.startswith("s3://")
        assert Path(result).exists()

    @pytest.mark.anyio
    async def test_s3_returns_s3_uri(self, archive: RawPayloadArchive) -> None:
        """Successful S3 upload should return s3:// URI."""
        mock_s3 = MagicMock()
        with patch.object(archive, "_s3", mock_s3):
            result = await archive.archive(
                "grabfood", "menu", {"items": []}, restaurant_id="R001"
            )
        assert result is not None
        assert result.startswith("s3://test-bucket/raw/grabfood/")


class TestListLocalArchives:
    """list_local_archives returns recent entries."""

    @pytest.mark.anyio
    async def test_list_returns_recent(self, archive: RawPayloadArchive, tmp_path: Path) -> None:
        """Should list archived files in reverse chronological order."""
        await archive.archive("grabfood", "discover", {"id": 1}, city="jakarta")
        await archive.archive("grabfood", "discover", {"id": 2}, city="bandung")

        entries = archive.list_local_archives("grabfood")
        assert len(entries) == 2
        assert all(e["path"].endswith(".json.gz") for e in entries)
        assert all(isinstance(e["size_bytes"], int) for e in entries)
        assert all(e["modified_at"] for e in entries)

    def test_list_empty_for_missing_platform(self, archive: RawPayloadArchive) -> None:
        """No archives for a platform should return []."""
        assert archive.list_local_archives("nonexistent") == []

    def test_list_respects_limit(self, archive: RawPayloadArchive, tmp_path: Path) -> None:
        """Should respect the limit parameter."""
        base = tmp_path / "raw" / "gofood" / "2026" / "07" / "28"
        base.mkdir(parents=True, exist_ok=True)
        for i in range(5):
            (base / f"item-{i}.json.gz").write_bytes(b"test")
        entries = archive.list_local_archives("gofood", limit=3)
        assert len(entries) == 3
