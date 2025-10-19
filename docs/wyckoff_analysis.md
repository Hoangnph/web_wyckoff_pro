## Wyckoff Analysis - Enhanced Architecture and Workflow

### Goals
- Provide a comprehensive, rule-based Wyckoff analysis pipeline for daily OHLCV data.
- Generate Trading Range (TR) candidates, score Wyckoff events, apply regime filters, and output detailed analysis.
- Support batch processing of multiple stocks with parallel analysis and phase history tracking.
- Provide interactive web dashboard for viewing all analyzed stocks and their Wyckoff phases.
- Implement advanced Wyckoff analysis features including schematic phase mapping, risk assessment, and market correlation.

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

### Enhanced Workflow
1. **Data Loading & Validation**: Load CSV (date, open, high, low, close, volume) and validate schema with automatic sanitization.
2. **Feature Engineering**: Add comprehensive features (spread, body, volatility, volume metrics, ATR, SMA200).
3. **Trading Range Detection**: Detect TR candidates with advanced climax → AR heuristics and validation.
4. **Wyckoff Event Scoring**: Score events (SC/BC, AR, ST, Spring/UTAD, SOS/SOW) with rule-based metrics.
5. **Advanced Analysis**: 
   - Phase strength calculation
   - Accumulation/Distribution classification
   - Market correlation with VN-Index
   - Risk/Reward ratio calculation
6. **Regime Filtering**: Apply filters (market regime via SMA200, volatility guard via ATR%).
7. **Enhanced Recommendations**: Generate detailed recommendations with confidence scores, phase analysis, and actionable steps.
8. **Phase History Tracking**: Generate historical phase transitions with backend-driven analysis.
9. **Output Generation**: Produce comprehensive reports (CSV/JSON) with current phase, TR boundaries, and phase history.

### Scripts

#### Single Stock Analysis
- `python -m src.cli.run --input <csv> --symbol <ticker> --outdir output/`
  - Reads input CSV
  - Runs full enhanced pipeline
  - Writes: `{SYMBOL}_analysis.csv`, `{SYMBOL}_summary.json`, `{SYMBOL}_recommendations.json` into `output/{SYMBOL}/`

#### Batch Processing (Enhanced)
- `python -m src.cli.batch_run --input-dir <input_dir> --output-dir <output_dir> [--workers N]`
  - Processes all CSV files in input directory in parallel
  - Generates comprehensive phase history for each stock
  - Creates dashboard data for web interface
  - Supports VN-Index correlation analysis
  - Generates `dashboard_data.json` with summary of all stocks
  - Example: `python -m src.cli.batch_run --input input --output output --workers 8`

### New Features (Phase 1A-1J Implementation)

#### Enhanced Wyckoff Analysis
- **Phase Strength Calculation**: Quantifies the strength of current Wyckoff phase (0-1 scale)
- **Schematic Phase Mapping**: Identifies Wyckoff Schematic Phases (A, B, C, D, E)
- **Phase Classification**: Distinguishes between Initial vs Re-accumulation/Distribution
- **Market Correlation**: Analyzes correlation with VN-Index for market context
- **Risk/Reward Analysis**: Calculates R/R ratios with price targets and stop losses

#### Advanced Event Detection
- **Volume Analysis**: Detects volume climax and dry-up patterns
- **Effort vs Result**: Calculates EVR ratios for volume-price analysis
- **Price Momentum**: Uses linear regression for trend strength
- **Trading Range Validation**: Enhanced TR validation with boundary tests
- **Wyckoff Event Detection**: PS, LPS, BU, ST detection with validation

#### Backend-Driven Frontend
- **Phase History**: Backend-generated historical phase transitions
- **Enhanced Recommendations**: Structured recommendations with confidence scores
- **Risk Assessment**: Comprehensive risk level evaluation
- **Market Regime Analysis**: Risk-on/off and volatility regime detection

#### Web Interface Enhancements
- **Interactive Dashboard**: Vue.js dashboard with filtering, sorting, and search
- **Navigation**: Back/forward navigation between stocks
- **URL Parameters**: Direct linking to specific stock analysis
- **PDF Export**: Enhanced PDF generation with charts and comprehensive data
- **Responsive Design**: Mobile-friendly interface with sticky headers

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

#### Web Interface Usage

**Starting the Server:**
1. Navigate to project directory: `cd /path/to/wyckoff_analystis`
2. Start HTTP server: `python -m http.server 8080 --directory src/vue_report`
3. Access via browser: `http://localhost:8080`

**Dashboard Overview:**
- URL: `http://localhost:8080/dashboard.html`
- Features:
  - View all analyzed stocks in a comprehensive table
  - Filter by Wyckoff phase (Accumulation, Distribution, Markup, Markdown, Trading Range, Transition)
  - Sort by symbol, phase, price, event score, risk level, TR confidence
  - Search by symbol name
  - Click "Xem chi tiết" to view individual stock analysis
  - Color-coded phases and risk levels with tooltips
  - Summary statistics showing phase distribution

**Individual Stock Analysis:**
- URL: `http://localhost:8080/index.html?symbol=ACB`
- Features:
  - Select stock from dropdown or enter manually
  - Interactive Plotly chart with price data and TR boundaries
  - Comprehensive sections:
    - Trạng thái & Định hướng (Status & Direction)
    - Trading Range (TR) information
    - Lịch sử các pha Wyckoff (Wyckoff Phase History)
    - Tín hiệu gần đây (Recent Signals)
    - Kết luận xu hướng & Hành động hiện tại (Trend Conclusion & Current Action)
    - Chiến lược theo dõi (Watch Strategy)
  - Navigation: Back to Dashboard, Previous/Next stock
  - PDF export via browser print function
  - URL parameter support for direct access

**Data Requirements:**
- Ensure batch analysis has been completed: `python -m src.cli.batch_run --input-dir input/ --output-dir output/`
- Copy output data to web directory: `cp -r output/* src/vue_report/output/`
- All stock data files must be present in `src/vue_report/output/`

**Troubleshooting:**
- If dashboard shows no data: Check that `dashboard_data.json` exists in `src/vue_report/output/`
- If individual stock page fails to load: Verify stock data files exist in `src/vue_report/output/{SYMBOL}/`
- If charts don't render: Ensure Plotly.js CDN is accessible
- For PDF export issues: Use browser's print function (Ctrl+P / Cmd+P)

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


