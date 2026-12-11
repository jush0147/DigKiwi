#!/usr/bin/env python3
"""Fit a ridge root residual using paired complete 9L legal continuation costs."""

import argparse
import gzip
import json
from pathlib import Path
from statistics import mean

import numpy as np

from run import PLAN


def rows_at(path):
    if path.is_dir():
        return [json.loads(p.read_text()) for p in sorted(path.glob("*.json"))]
    read = gzip.open if path.suffix == ".gz" else open
    with read(path, "rt") as raw:
        return [json.loads(line) for line in raw]


def differences(row, clip):
    base, *alternatives = row["labels"]
    features = np.asarray([alternative["features"] for alternative in alternatives]) - base["features"]
    deltas = np.asarray([
        mean(a - b for a, b in zip(alt["costs"], base["costs"]))
        for alt in alternatives
    ])
    return features, np.clip(deltas, -clip, clip)


def assess(rows, weights, margin):
    considered = [r for r in rows if r["labels"]]
    errors, zero_errors, outcomes, hindsight = [], [], [], []
    signed_correct = signed_positive = signed_total = 0
    wins = losses = ties = interventions = 0
    for row in considered:
        feature, _ = differences(row, PLAN["label_clip_pieces"])
        actual = np.asarray([
            mean(a - b for a, b in zip(alt["costs"], row["labels"][0]["costs"]))
            for alt in row["labels"][1:]
        ])
        prediction = feature @ weights
        errors.extend(abs(actual - prediction))
        zero_errors.extend(abs(actual))
        signed = actual != 0
        signed_correct += int(np.count_nonzero((np.sign(actual) == np.sign(prediction)) & signed))
        signed_positive += int(np.count_nonzero(actual > 0))
        signed_total += int(np.count_nonzero(signed))
        hindsight.append(min(0.0, min(actual)))
        chosen = int(np.argmin(prediction))
        if prediction[chosen] < -margin:
            realized = float(actual[chosen])
            interventions += 1
            wins += int(realized < 0)
            ties += int(realized == 0)
            losses += int(realized > 0)
        else:
            realized = 0.0
        outcomes.append(realized)
    return {
        "sources": len(rows),
        "labeled_sources": len(considered),
        "paired_rollouts": sum(len(r["labels"][0]["costs"]) * (len(r["labels"]) - 1) for r in considered),
        "counterfactual_labels_mae": float(np.mean(errors)),
        "zero_change_labels_mae": float(np.mean(zero_errors)),
        "label_sign_agreement": [signed_correct, signed_total],
        "keep_base_sign_agreement": [signed_positive, signed_total],
        "hindsight_delta_on_same_rollouts": float(np.mean(hindsight)),
        "chosen_interventions": interventions,
        "intervention_win_tie_loss": [wins, ties, losses],
        "realized_delta_per_labeled_source": mean(outcomes),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fit", type=Path)
    parser.add_argument("diagnostic", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--fit-only", action="store_true")
    args = parser.parse_args()
    rows = {"fit": rows_at(args.fit)}
    if not args.fit_only:
        rows["diagnostic"] = rows_at(args.diagnostic)
    columns = rows["fit"][0]["columns"]
    for group, data in rows.items():
        expected = {(task, seed) for task, seeds in PLAN["modes"][group].items() for seed in seeds}
        assert len(data) == len(expected)
        assert {(r["task"], r["seed"]) for r in data} == expected
        assert all(r["columns"] == columns for r in data)

    labeled = [r for r in rows["fit"] if r["labels"]]
    data = [differences(r, PLAN["label_clip_pieces"]) for r in labeled]
    x = np.concatenate([left for left, _ in data])
    y = np.concatenate([right for _, right in data])
    sample_weight = np.concatenate([np.repeat(1 / len(left), len(left)) for left, _ in data])
    scale = np.maximum(np.sqrt(np.average(x * x, axis=0, weights=sample_weight)), 0.25)
    x_scaled = x / scale
    x_weighted = x_scaled.T * sample_weight
    ridge = PLAN["ridge_penalty"] * sample_weight.sum()
    weights = np.linalg.solve(x_weighted @ x_scaled + ridge * np.eye(len(columns)),
                              x_weighted @ y) / scale
    margin = PLAN["minimum_predicted_gain"]
    head = {"columns": columns, "weights": weights.tolist(), "intervention_margin": margin}
    args.output.write_text(json.dumps(head, indent=2) + "\n")
    print(json.dumps({
        group: {task: assess([r for r in data if r["task"] == task], weights, margin)
                for task in ("fresh9", "cap9")}
        for group, data in rows.items()
    }, indent=2))


if __name__ == "__main__":
    main()
