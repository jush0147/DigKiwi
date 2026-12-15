"""Make an offline threshold explorer from the four CSV tables."""

import csv
import json
import sys
from pathlib import Path


def render(folder, out):
    data = {}
    for name in ["metrics", "thresholds", "paired", "bootstrap"]:
        with (folder / f"{name}.csv").open() as f:
            data[name] = list(csv.DictReader(f))
    template = Path(__file__).with_name("dashboard.html").read_text()
    out.write_text(
        template.replace(
            "/*TABLES*/null",
            json.dumps(data, ensure_ascii=False).replace("<", "\\u003c"),
        )
    )


if __name__ == "__main__":
    render(Path(sys.argv[1]), Path(sys.argv[2]))
