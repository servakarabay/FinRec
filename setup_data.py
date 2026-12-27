"""Install the FinRec data files, which are not stored in this repository (see docs/DATA_ACCESS.md).

    python setup_data.py path/to/FinRec_Data_Package.zip

Every file is checked against docs/DATA_MANIFEST.sha256 before it is written. Needs only the standard library."""
import hashlib
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "docs" / "DATA_MANIFEST.sha256"
ENGINE = ROOT / "app" / "engine"
EXPERIMENTS = ROOT / "experiments" / "03_Code"
RATINGS = "data/raw/FinRec_HW4_FM_Model_Data_with_Split.csv"
# Files the experiments share with the engine: source below app/engine, target below experiments/03_Code.
SHARED = {f: f for f in (
    RATINGS, "data/raw/FinRec_Surprise_Data.xlsx", "data/external/kap_verified_filings.csv", "data/external/kap_balance_structure.csv",
    "data/external/company_sectors.csv", "data/external/kap_line_items.csv", "data/external/company_links.csv",
    "data/external/kap_business_lines.csv", "artifacts/engine_settings.json", "artifacts/reference_scorer.json",
    "artifacts/knn_training_profiles.csv")}
SHARED |= {f"outputs/{f}": f"data/previous_results/{f}" for f in (
    "sub_strategies_2025.csv", "16_all_models_common_protocol.csv", "14_hw3_original_protocol_reproduction.csv")}


def write(target: Path, content: bytes):
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)


def main(package: str):
    expected = dict(reversed(line.split("  ", 1)) for line in MANIFEST.read_text(encoding="utf-8").splitlines())
    with zipfile.ZipFile(package) as z:
        missing = sorted(set(expected) - set(z.namelist()))
        if missing:
            sys.exit(f"This is not the FinRec data package. Missing: {missing[:3]}")
        content = {name: z.read(name) for name in expected}          # only listed files are read
    wrong = [name for name, b in content.items() if hashlib.sha256(b).hexdigest() != expected[name]]
    if wrong:
        sys.exit(f"Checksum differs, nothing was written: {wrong[:3]}")
    for name, b in content.items():
        write(ROOT / name, b)
    for source, target in SHARED.items():
        write(EXPERIMENTS / target, (ENGINE / source).read_bytes())
    write(ROOT / "coursework" / "HW4_mf_fm" / Path(RATINGS).name, (ENGINE / RATINGS).read_bytes())
    print(f"{len(content)} files installed and checked. Next: python app/run.py")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
