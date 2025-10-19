## Wyckoff Analysis - Architecture and Workflow

### Goals
- Provide a reproducible, rule-based Wyckoff analysis pipeline for daily OHLCV data.
- Generate Trading Range (TR) candidates, score Wyckoff events, apply regime filters, and output a concise report.
- Support batch processing of multiple stocks with parallel analysis.
- Provide interactive web dashboard for viewing all analyzed stocks and their Wyckoff phases.

### Directory Structure
```
src/
  __init__.py
  types.py
  io/loader.py
  validation/checks.py
  features/feature_engineering.py
  tr/tr_detection.py
  events/wyckoff_events.py
  filters/regime_filters.py
  pipeline/analyze.py
  cli/run.py
  cli/batch_run.py          # NEW: Batch processing for multiple stocks
  recommendations/generator.py # NEW: Enhanced recommendations with confidence scores
  vue_report/
    index.html              # Individual stock analysis page
    dashboard.html          # NEW: Dashboard for all stocks
    app.js                  # Vue.js application logic
    pdf_generator.js        # PDF export functionality
```

### Workflow
1. Load CSV (date, open, high, low, close, volume) and validate schema.
2. Add engineered features (spread, body, volatility and volume metrics).
3. Detect Trading Range (TR) candidates with simple climax → AR heuristics.
4. Score Wyckoff events (SC/BC, AR, ST, Spring/UTAD, SOS/SOW) with rule-based metrics.
5. Apply filters (market regime via SMA200, volatility guard via ATR%).
6. Generate detailed recommendations with confidence scores and phase analysis.
7. Produce report (CSV/JSON) with current phase hints and TR boundaries.

### Scripts

#### Single Stock Analysis
- `python -m src.cli.run --input <csv> --symbol <ticker> --outdir output/`
  - Reads input CSV
  - Runs full pipeline
  - Writes: `{SYMBOL}_analysis.csv`, `{SYMBOL}_summary.json`, `{SYMBOL}_recommendations.json` into `output/{SYMBOL}/`

#### Batch Processing (NEW)
- `python -m src.cli.batch_run --input <input_dir> --output <output_dir> [--workers N]`
  - Processes all CSV files in input directory in parallel
  - Uses multiprocessing for faster analysis
  - Generates `dashboard_data.json` with summary of all stocks
  - Example: `python -m src.cli.batch_run --input input --output output --workers 8`

### Usage

#### Single Stock Analysis
1. Install dependencies: `pip install pandas numpy tqdm`
2. Run analysis on DIG:
   ```bash
   python -m src.cli.run \
     --input /Users/macintoshhd/Project/Project/stock_playing/wyckoff_analystis/input/DIG_daily_2020-01-01_2025-10-07_full.csv \
     --symbol DIG \
     --outdir /Users/macintoshhd/Project/Project/stock_playing/wyckoff_analystis/output
   ```
3. Outputs in `output/DIG/`:
   - `DIG_analysis.csv`: enriched OHLCV with features and event scores
   - `DIG_summary.json`: TR bands, confidence, latest event score, regime flags
   - `DIG_recommendations.json`: detailed phase analysis, recommendations, next steps

#### Batch Processing for VN100 Stocks
1. Place all CSV files in `input/` directory with naming pattern: `{SYMBOL}_daily_*.csv`
2. Run batch analysis:
   ```bash
   python -m src.cli.batch_run --input input --output output --workers 8
   ```
3. This will:
   - Analyze all 100 stocks in parallel
   - Create individual directories for each stock in `output/{SYMBOL}/`
   - Generate `output/dashboard_data.json` with summary of all stocks

#### Web Dashboard (NEW)
1. Start HTTP server: `python -m http.server 8081`
2. Access dashboard: `http://localhost:8081/src/vue_report/dashboard.html`
3. Features:
   - View all analyzed stocks in a table
   - Filter by Wyckoff phase (Accumulation, Distribution, Markup, Markdown, Trading Range)
   - Sort by symbol, phase, price, event score, risk level, TR confidence
   - Search by symbol name
   - Click any row to view detailed analysis
   - Color-coded phases and risk levels

#### Individual Stock Analysis Page
1. Access: `http://localhost:8081/src/vue_report/index.html`
2. Features:
   - Select stock from dropdown or enter manually
   - Interactive Plotly chart with Wyckoff events
   - Detailed phase analysis and recommendations
   - Recent signals table with filtering
   - PDF export functionality
   - Navigation: Back to Dashboard, Previous/Next stock
   - URL parameter support: `?symbol=DIG`

### Adapting for Other Tickers
- Provide any CSV with `date,open,high,low,close,volume` headers.
- Change `--input` and `--symbol` accordingly. The pipeline is symbol-agnostic.
- For batch processing, ensure CSV files follow the naming pattern: `{SYMBOL}_daily_*.csv`

### Data Quality Handling
- The pipeline validates OHLCV and applies a light sanitization to expand high/low when rounding inconsistencies are detected, then revalidates. If it still fails, the run aborts with clear errors.
- Batch processing continues with other stocks if individual stocks fail validation.

### Enhanced Recommendations (NEW)
- Template-based recommendations with confidence scores (0-1 scale)
- Priority levels: high, medium, low
- Phase-specific advice with dynamic confidence adjustment based on:
  - Recent signal strength
  - Position within Trading Range
  - Market regime conditions
- Validation ensures consistent output schema across all stocks

### Assumptions
- Input is daily OHLCV with header: `date,open,high,low,close,volume`.
- Prices are raw (unadjusted) unless otherwise noted.
- All computations are local; no external dependencies beyond pandas/numpy/tqdm.
- Web interface requires modern browser with JavaScript enabled.

### Extensions (Future)
- Anchored VWAP at events, RS vs index, Point & Figure targets.
- Interactive charts and a minimal backtest harness.
- Real-time data integration and automated analysis scheduling.


