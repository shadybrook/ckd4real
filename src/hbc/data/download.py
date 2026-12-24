"""Download the small public DANDI assets used by this pipeline."""

from __future__ import annotations

from pathlib import Path

from dandi.dandiapi import DandiAPIClient

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data" / "dandi"

FULL_DATASETS = (
    ("000207", "0.230530.1822"),
    ("000140", "0.220113.0408"),
)

DECLARATIVE = ("000004", "0.220126.1852")


def _download_asset(asset, dest_dir: Path) -> Path:
    dest_dir.mkdir(parents=True, exist_ok=True)
    target = dest_dir / Path(asset.path).name
    if target.exists() and target.stat().st_size > 0:
        return target
    asset.download(target)
    return target


def download_full(dandiset_id: str, version: str, dest: Path | None = None) -> list[Path]:
    dest = dest or (DATA / dandiset_id)
    saved = []
    with DandiAPIClient() as client:
        dandiset = client.get_dandiset(dandiset_id, version)
        for asset in dandiset.get_assets():
            if asset.path.endswith("/") or asset.size == 0:
                continue
            saved.append(_download_asset(asset, dest))
    return saved


def download_two_hippocampal_sessions(dest: Path | None = None) -> list[Path]:
    """Two smallest DANDI:000004 session files that contain hippocampal units.

    Assets are tried from smallest to largest. A file is kept only after it is
    opened and at least one unit is labeled as hippocampus. Extra downloads that
    fail that check are deleted.
    """
    from hbc.data.nwb_load import describe_session, load_session

    dandiset_id, version = DECLARATIVE
    dest = dest or (DATA / dandiset_id)
    kept: list[Path] = []
    with DandiAPIClient() as client:
        dandiset = client.get_dandiset(dandiset_id, version)
        assets = [asset for asset in dandiset.get_assets() if str(asset.path).endswith(".nwb")]
        assets.sort(key=lambda asset: asset.size)
        for asset in assets:
            if len(kept) >= 2:
                break
            path = _download_asset(asset, dest)
            try:
                summary = describe_session(load_session(path))
            except Exception:
                path.unlink(missing_ok=True)
                continue
            if summary["n_hippocampal"] < 1:
                path.unlink(missing_ok=True)
                continue
            kept.append(path)
    if len(kept) < 2:
        raise RuntimeError(f"Found {len(kept)} hippocampal session files in {dandiset_id}, need 2")
    return kept


def download_all() -> dict[str, list[str]]:
    saved: dict[str, list[str]] = {}
    for dandiset_id, version in FULL_DATASETS:
        paths = download_full(dandiset_id, version)
        saved[dandiset_id] = [str(path) for path in paths]
    declarative = download_two_hippocampal_sessions()
    saved[DECLARATIVE[0]] = [str(path) for path in declarative]
    return saved
