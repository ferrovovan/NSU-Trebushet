#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Точка входа: полный расчёт требушета и график траектории.

    uv run main.py            # или python3 main.py

Пишет out/run_summary.csv, out/run_trajectory.csv и out/trajectory.png
(matplotlib опционален). Модель и параметры: model/trebuchet_model.py,
model/params_example.json.
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "model"))

import trebuchet_model  # noqa: E402


def main() -> int:
    out = HERE / "out"
    out.mkdir(exist_ok=True)
    rc = trebuchet_model.main([
        "--config", str(HERE / "model" / "params_example.json"),
        "--out-prefix", str(out / "run"),
        "--plot",
    ])
    plot = out / "run_plot.png"
    if plot.exists():
        plot.replace(out / "trajectory.png")
        print(f"График: {out / 'trajectory.png'}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
