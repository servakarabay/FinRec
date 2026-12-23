"""Copy the FinRec input files (not shipped in this package) into data/ and artifacts/.

    python setup_data.py path/to/FinRec_Engine_v4.zip [path/to/project_table.xlsx]

The project table is optional; ARCH01 uses it to list archived results.
"""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FILES = [
    "data/raw/FinRec_HW4_FM_Model_Data_with_Split.csv", "data/raw/FinRec_Surprise_Data.xlsx",
    "data/external/kap_verified_filings.csv", "data/external/kap_balance_structure.csv",
    "data/external/company_sectors.csv", "data/external/kap_line_items.csv",
    "data/external/company_links.csv", "data/external/kap_business_lines.csv",
    "artifacts/engine_settings.json", "artifacts/reference_scorer.json", "artifacts/knn_training_profiles.csv",
    "outputs/sub_strategies_2025.csv", "outputs/16_all_models_common_protocol.csv", "outputs/14_hw3_original_protocol_reproduction.csv"]

if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    with zipfile.ZipFile(sys.argv[1]) as z:
        for name in FILES:
            target = ROOT / (name.replace("outputs/", "data/previous_results/"))
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(z.read("FinRec_Engine/" + name))
            print("copied", target.relative_to(ROOT))
    if len(sys.argv) == 3:
        target = ROOT / "data/previous_results/RecSys_Project_Table.xlsx"
        target.write_bytes(Path(sys.argv[2]).read_bytes())
        print("copied", target.relative_to(ROOT))
