# Wyckoff Analysis Tool

Công cụ phân tích chứng khoán theo phương pháp Wyckoff chuyên nghiệp với giao diện web tương tác.

## 🚀 Tính năng chính

### 📊 Phân tích Wyckoff
- **Phát hiện các pha:** Accumulation, Distribution, Markup, Markdown
- **Schematic Phases:** A, B, C, D, E theo Wyckoff
- **Event Detection:** SC/BC, AR, ST, Spring/UT, SOS/SOW
- **Trading Range:** Phát hiện và phân tích TR tự động
- **Volume Analysis:** Phân tích khối lượng với màu sắc thông minh

### 🎯 Dashboard tổng quan
- **100 mã VN100:** Phân tích hàng loạt
- **Filtering:** Lọc theo pha Wyckoff
- **Sorting:** Sắp xếp theo Event Score, Risk Level
- **Navigation:** Liên kết đến trang chi tiết từng mã

### 📈 Biểu đồ tương tác
- **Plotly.js:** Biểu đồ chuyên nghiệp với zoom/pan
- **Chart Controls:** Hamburger menu điều khiển hiển thị
- **Time Filter:** Bộ lọc thời gian linh hoạt
- **Volume Integration:** Khối lượng tích hợp với màu xanh/đỏ
- **Wyckoff Events:** Hiển thị các sự kiện với marker đặc biệt

### 📋 Báo cáo chi tiết
- **Status & Orientation:** Trạng thái hiện tại
- **Trading Range:** Thông tin TR chi tiết
- **Recent Signals:** Tín hiệu gần đây
- **Recommendations:** Khuyến nghị cụ thể
- **Strategy:** Chiến lược theo dõi
- **Phase History:** Lịch sử các pha Wyckoff

## 🛠️ Cài đặt

### Yêu cầu hệ thống
- Python 3.8+
- pip
- Web browser hiện đại

### Cài đặt dependencies
```bash
pip install pandas numpy scipy scikit-learn tqdm
```

## 📖 Hướng dẫn sử dụng

### 1. Phân tích đơn lẻ
```bash
cd src
python cli/run.py ../input/SYMBOL_daily_2020-01-01_2025-10-07_full.csv
```

### 2. Phân tích hàng loạt (100 mã VN100)
```bash
cd src
python cli/batch_run.py
```

### 3. Khởi động web interface
```bash
cd src/vue_report
python -m http.server 8080
```

Truy cập:
- **Dashboard:** http://localhost:8080/dashboard.html
- **Chi tiết mã:** http://localhost:8080/index.html?symbol=SYMBOL

## 📁 Cấu trúc dự án

```
wyckoff_analysis/
├── docs/                    # Tài liệu
├── input/                   # Dữ liệu đầu vào (CSV files)
├── output/                  # Kết quả phân tích
├── src/                     # Source code
│   ├── cli/                # Command line interface
│   ├── events/             # Wyckoff event detection
│   ├── features/           # Feature engineering
│   ├── filters/            # Market regime filters
│   ├── io/                 # Data loading
│   ├── pipeline/           # Analysis pipeline
│   ├── recommendations/    # Recommendation generation
│   ├── tr/                 # Trading range detection
│   ├── validation/         # Data validation
│   └── vue_report/         # Web interface
└── tests/                  # Unit tests
```

## 🔧 Cấu hình

### Input Data Format
CSV files với các cột:
- `date`: Ngày (YYYY-MM-DD)
- `open`, `high`, `low`, `close`: Giá OHLC
- `volume`: Khối lượng giao dịch

### Output Structure
Mỗi mã cổ phiếu tạo ra:
- `SYMBOL_summary.json`: Tóm tắt phân tích
- `SYMBOL_recommendations.json`: Khuyến nghị chi tiết
- `SYMBOL_analysis.csv`: Dữ liệu phân tích đầy đủ
- `SYMBOL_phase_history.json`: Lịch sử các pha Wyckoff

## 🧪 Testing

```bash
cd tests
python -m pytest test_wyckoff_improved.py -v
```

## 📚 Tài liệu

- [Wyckoff Analysis Documentation](docs/wyckoff_analysis.md)
- [Web Interface README](src/vue_report/README.md)

## 🤝 Đóng góp

1. Fork repository
2. Tạo feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to branch (`git push origin feature/AmazingFeature`)
5. Tạo Pull Request

## 📄 License

Distributed under the MIT License. See `LICENSE` for more information.

## 👨‍💻 Author

Wyckoff Analysis Tool - Professional Stock Analysis

## 🙏 Acknowledgments

- Wyckoff methodology
- Plotly.js for interactive charts
- Python scientific stack
