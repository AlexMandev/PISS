import io
import zipfile

import pytest

from dronedash.ingest.population import check_archive, parse_grid_id

MEMBER = "ESTAT_Census_2021_V2.csv"


def _archive(entries: dict[str, bytes]) -> zipfile.ZipFile:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, payload in entries.items():
            archive.writestr(name, payload)
    buffer.seek(0)
    return zipfile.ZipFile(buffer)


def test_check_archive_accepts_expected_member():
    info = check_archive(_archive({MEMBER: b"GRD_ID,TOT_P_2021\n" * 100}), MEMBER)

    assert info.filename == MEMBER


@pytest.mark.parametrize("bad_name", ["../evil.sh", "/etc/passwd", "data/../../evil.sh"])
def test_check_archive_rejects_unsafe_paths(bad_name):
    with pytest.raises(ValueError, match="Небезопасен"):
        check_archive(_archive({MEMBER: b"x", bad_name: b"x"}), MEMBER)


def test_check_archive_rejects_missing_member():
    with pytest.raises(ValueError, match="не съдържа"):
        check_archive(_archive({"other.csv": b"x"}), MEMBER)


def test_check_archive_rejects_zip_bomb_ratio():
    with pytest.raises(ValueError, match="компресия"):
        check_archive(_archive({MEMBER: b"\0" * 5_000_000}), MEMBER)


def test_parse_grid_id_returns_lower_left_corner_east_north():
    assert parse_grid_id("CRS3035RES1000mN2683000E4285000") == (4285000, 2683000)
    assert parse_grid_id("garbage") is None
