import argparse
import csv
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("input", type=Path)
parser.add_argument("output_dir", type=Path)
args = parser.parse_args()

sizes = (50, 100, 200)
probabilities = ("0.01", "0.05", "0.10", "0.25", "0.50")
groups = {n: {} for n in sizes}

with args.input.open(encoding="utf-8-sig", newline="") as source:
    for row in csv.DictReader(source):
        if row["suite"] != "synthetic":
            raise ValueError("The CSV contains a non-synthetic measurement.")
        if row["status"] != "ok":
            raise ValueError(f"Failed measurement: {row['run_id']}")

        n = int(row["n"])
        p = f"{float(row['p']):.2f}"

        if n not in groups or p not in probabilities:
            raise ValueError(f"Unexpected parameters: n={n}, p={p}")
        if p in groups[n]:
            raise ValueError(
                f"Multiple measurements for n={n}, p={p}. "
                "This script expects one run per batch."
            )

        groups[n][p] = row["wall_per_graph"]

# Validate every group before writing any file.
for n in sizes:
    missing = set(probabilities) - groups[n].keys()
    if missing:
        raise ValueError(f"Missing probabilities for n={n}: {sorted(missing)}")

args.output_dir.mkdir(parents=True, exist_ok=True)

for n in sizes:
    destination = args.output_dir / f"benchmark-synthetic-gnp-n{n}.csv"
    with destination.open("w", encoding="utf-8", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(("p", "wall_per_graph"))
        for p in probabilities:
            writer.writerow((p, groups[n][p]))
    print(destination)
