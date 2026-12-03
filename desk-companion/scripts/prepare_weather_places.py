"""Install the supplier's city archive and extract ISO country names from Unicode CLDR 48."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
from zipfile import ZipFile

parser = argparse.ArgumentParser()
parser.add_argument("archive", type=Path)
parser.add_argument("cldr_en", type=Path)
parser.add_argument("cldr_zh", type=Path)
args = parser.parse_args()
target = Path(__file__).resolve().parents[1] / "backend/desk/data"
with ZipFile(args.archive) as src:
    rows = src.read("cities15000.txt").decode().splitlines()
codes = {row.split("\t")[8] for row in rows}
territories = {}
for lang, path in (("en", args.cldr_en), ("zh", args.cldr_zh)):
    obj = json.loads(path.read_text())["main"][lang]
    for key, name in obj["localeDisplayNames"]["territories"].items():
        code = key.split("-")[0]
        if len(code) == 2 and (code in codes or code in {"HK", "MO", "SG"}):
            territories.setdefault(code, {}).setdefault(lang, []).append(name)
if args.archive.resolve() != (target / "cities15000.zip").resolve():
    shutil.copyfile(args.archive, target / "cities15000.zip")
(target / "weather-territories.json").write_text(
    json.dumps(territories, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
)
print(len(rows), len(territories), hashlib.sha256(args.archive.read_bytes()).hexdigest())
