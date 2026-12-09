"""Write the datasets table from files that were opened, plus archive rows."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from hbc.data.catalog import NOT_DOWNLOADED
from hbc.data.nwb_load import describe_session, load_session
from hbc.limits import source_banner
from hbc.reporting import markdown_table

def main() -> None:
    rows = []
    for dandiset in ("000207", "000140", "000004"):
        files = sorted((ROOT / "data" / "dandi" / dandiset).glob("*.nwb"))
        summaries = [describe_session(load_session(path)) for path in files]
        n_units = sum(item["n_units"] for item in summaries)
        n_hipp = sum(item["n_hippocampal"] for item in summaries)
        subjects = sorted({item["subject"] for item in summaries})
        regions: dict[str, int] = {}
        for item in summaries:
            for region, count in item["regions"].items():
                regions[region] = regions.get(region, 0) + count
        rows.append(
            {
                "dandiset": dandiset,
                "files_opened": len(files),
                "subjects_in_files": ", ".join(subjects),
                "units_opened": n_units,
                "hippocampal_units": n_hipp,
                "regions_opened": ", ".join(f"{name} ({count})" for name, count in sorted(regions.items())),
                "source": "counted from downloaded NWB files",
            }
        )
        for item in summaries:
            rows.append(
                {
                    "dandiset": dandiset,
                    "files_opened": Path(item["path"]).name,
                    "subjects_in_files": item["subject"],
                    "units_opened": item["n_units"],
                    "hippocampal_units": item["n_hippocampal"],
                    "regions_opened": ", ".join(f"{name} ({count})" for name, count in sorted(item["regions"].items())),
                    "source": "counted from this file",
                }
            )
    lines = [
        "# Datasets",
        "",
        source_banner("real_recording"),
        "",
        "Licences for the opened dandisets are CC-BY-4.0, access dandi:OpenAccess. No account was required. Counts in the first table were computed by opening the NWB files. The second table is archive metadata for sets that were not fully downloaded.",
        "",
        "## Opened files",
        "",
        markdown_table(
            rows,
            ["dandiset", "files_opened", "subjects_in_files", "units_opened", "hippocampal_units", "regions_opened", "source"],
        ),
        "",
        "## Archive rows, including sets that were not downloaded",
        "",
        markdown_table(
            NOT_DOWNLOADED,
            ["dandiset", "version", "task", "subjects", "sessions", "neurons", "regions", "licence", "downloaded", "size", "url"],
        ),
        "",
        "DANDI:000004 is 6.2 GB. Only the two smallest session files that contain at least one hippocampal unit were downloaded. DANDI:000469 (9.8 GB) and DANDI:000128 (694 MB) were not downloaded. Minxha et al. 2020 is on OSF as precomputed rates, not NWB.",
        "",
        "MC_Maze_Small unit areas use the Neural Latents Benchmark rule: a unit id starting with 1 is dorsal premotor cortex and a unit id starting with 2 is primary motor cortex. The benchmark notes that electrode indices for M1 were assigned incorrectly in the conversion, so the location string inside the file is not used.",
        "",
        "Attributions:",
        "",
        "- Zheng et al., Nature Neuroscience 2022. DANDI:000207/0.230530.1822.",
        "- Chandravadia et al., Scientific Data 2020. DANDI:000004/0.220126.1852.",
        "- Neural Latents Benchmark MC_Maze_Small. DANDI:000140/0.220113.0408.",
        "",
    ]
    path = ROOT / "reports" / "datasets.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines))
    print(path)


if __name__ == "__main__":
    main()
