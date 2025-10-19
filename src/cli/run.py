from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from src.pipeline.analyze import analyze_file
from src.report.html_report import generate_html_report
from src.recommendations.generator import generate_recommendations


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Wyckoff analysis on a CSV file.")
    parser.add_argument("--input", required=True, help="Path to OHLCV CSV")
    parser.add_argument("--symbol", required=True, help="Ticker symbol")
    parser.add_argument("--outdir", required=False, default="output", help="Output directory")
    parser.add_argument("--html", required=False, action="store_true", help="Also generate an HTML report")
    args = parser.parse_args()

    result = analyze_file(args.input, args.symbol)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    
    # Create symbol subdirectory
    symbol_dir = outdir / args.symbol
    symbol_dir.mkdir(parents=True, exist_ok=True)

    # Save summary JSON
    summary = {k: v for k, v in result.items() if k != "dataframe"}
    (symbol_dir / f"{args.symbol}_summary.json").write_text(json.dumps(summary, indent=2, default=float))

    # Save full dataframe CSV
    df: pd.DataFrame = result["dataframe"]
    df.to_csv(symbol_dir / f"{args.symbol}_analysis.csv")

    # Generate and save recommendations
    recommendations = generate_recommendations(df, summary, args.symbol)
    (symbol_dir / f"{args.symbol}_recommendations.json").write_text(json.dumps(recommendations, indent=2, ensure_ascii=False))

    if args.html:
        html_path = symbol_dir / f"{args.symbol}_report.html"
        generate_html_report(df, summary, args.symbol, str(html_path))

    print(json.dumps({"ok": True, "outdir": str(outdir), "html": bool(args.html)}, indent=2))


if __name__ == "__main__":
    main()


