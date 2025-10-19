# Wyckoff Analysis Web Interface

## Quick Start Guide

1. **Run Batch Analysis** (if not already done):
   ```bash
   python -m src.cli.batch_run --input-dir input/ --output-dir output/
   ```

2. **Copy Data to Web Directory**:
   ```bash
   cp -r output/* src/vue_report/output/
   ```

3. **Start HTTP Server**:
   ```bash
   python -m http.server 8080 --directory src/vue_report
   ```

4. **Access Web Interface**:
   - Dashboard: `http://localhost:8080/dashboard.html`
   - Individual Stock: `http://localhost:8080/index.html?symbol=ACB`

## File Structure

```
src/vue_report/
├── index.html              # Individual stock analysis page
├── dashboard.html          # Dashboard for all stocks
├── pdf_generator.js        # PDF export functionality (legacy)
├── README.md              # This file
└── output/                # Data directory
    ├── dashboard_data.json # Summary of all stocks
    └── {SYMBOL}/          # Individual stock data
        ├── {SYMBOL}_summary.json
        ├── {SYMBOL}_recommendations.json
        ├── {SYMBOL}_phase_history.json
        └── {SYMBOL}_analysis.csv
```

## Features

### Dashboard (`dashboard.html`)
- **Overview**: View all analyzed stocks in a comprehensive table
- **Filtering**: Filter by Wyckoff phase (Accumulation, Distribution, Markup, Markdown, Trading Range, Transition)
- **Sorting**: Sort by symbol, phase, price, event score, risk level, TR confidence
- **Search**: Search by symbol name
- **Navigation**: Click "Xem chi tiết" to view individual stock analysis
- **Visual**: Color-coded phases and risk levels with tooltips
- **Statistics**: Summary showing phase distribution

### Individual Stock Analysis (`index.html`)
- **Chart**: Interactive Plotly chart with price data and TR boundaries
- **Sections**:
  - Trạng thái & Định hướng (Status & Direction)
  - Trading Range (TR) information
  - Lịch sử các pha Wyckoff (Wyckoff Phase History)
  - Tín hiệu gần đây (Recent Signals)
  - Kết luận xu hướng & Hành động hiện tại (Trend Conclusion & Current Action)
  - Chiến lược theo dõi (Watch Strategy)
- **Navigation**: Back to Dashboard, Previous/Next stock
- **Export**: PDF export via browser print function
- **URL Support**: Direct access via `?symbol=ACB`

## How to Update Data

1. **Add New Stocks**:
   - Place CSV files in `input/` directory
   - Run batch analysis: `python -m src.cli.batch_run --input-dir input/ --output-dir output/`
   - Copy updated data: `cp -r output/* src/vue_report/output/`

2. **Update Existing Analysis**:
   - Modify analysis parameters in `src/recommendations/generator.py`
   - Re-run batch analysis
   - Copy updated data to web directory

## Browser Compatibility

- **Modern Browsers**: Chrome 80+, Firefox 75+, Safari 13+, Edge 80+
- **JavaScript**: Required (ES6+ features used)
- **CDN Dependencies**: Plotly.js (charting library)
- **No Local Dependencies**: Pure HTML/CSS/JavaScript

## Known Limitations

1. **Data Size**: Large datasets (>1000 stocks) may impact performance
2. **CDN Dependency**: Requires internet connection for Plotly.js
3. **Browser Print**: PDF export relies on browser's print function
4. **File Paths**: Hardcoded paths assume specific directory structure

## Troubleshooting

### Dashboard Issues
- **No data displayed**: Check `dashboard_data.json` exists in `output/`
- **404 errors**: Verify HTTP server is running from `src/vue_report/` directory
- **Filtering not working**: Check browser console for JavaScript errors

### Individual Stock Issues
- **Page not loading**: Verify stock data files exist in `output/{SYMBOL}/`
- **Chart not rendering**: Check Plotly.js CDN accessibility
- **Navigation broken**: Ensure all stock symbols are in `dashboard_data.json`

### Server Issues
- **Port already in use**: Kill existing server: `pkill -f "http.server"`
- **Permission denied**: Check directory permissions
- **Data not updating**: Restart server after copying new data

## Development Notes

- **Architecture**: Vanilla JavaScript (no frameworks)
- **Styling**: CSS-only (no external CSS frameworks)
- **Data Format**: JSON for metadata, CSV for time series
- **Performance**: Client-side rendering with server-side data
- **Security**: No authentication (local use only)

## Support

For issues or questions:
1. Check browser console for JavaScript errors
2. Verify data files exist and are accessible
3. Ensure HTTP server is running correctly
4. Review this README for common solutions
