# Wyckoff Analysis Workflow - Hướng Dẫn Sử Dụng

## 📋 Tổng Quan

Workflow Wyckoff Analysis là một quy trình chuẩn để xử lý dữ liệu cổ phiếu từ input đến web interface một cách tự động và không bị thiếu sót.

## 🏗️ Cấu Trúc Workflow

```
scripts/
├── wyckoff_workflow.py          # Workflow chính tích hợp tất cả
├── validate_input_data.py       # Kiểm tra và làm sạch dữ liệu input
├── batch_analysis_robust.py     # Phân tích batch với error handling
└── update_web_interface.py      # Cập nhật web interface
```

## 🔄 Các Bước Trong Workflow

### 1. **Validate Input Data** (`validate_input`)
- Kiểm tra cấu trúc thư mục input
- Validate định dạng file CSV
- Kiểm tra cột bắt buộc (date, open, high, low, close, volume)
- Phát hiện và sửa duplicate dates
- Kiểm tra kiểu dữ liệu và giá trị hợp lệ

### 2. **Clean Data** (`clean_data`)
- Tự động sửa duplicate dates
- Sắp xếp dữ liệu theo ngày
- Đảm bảo tính nhất quán của dữ liệu

### 3. **Run Analysis** (`run_analysis`)
- Chạy phân tích Wyckoff cho tất cả symbols
- Xử lý song song với multiprocessing
- Retry mechanism cho symbols thất bại
- Error handling và logging chi tiết

### 4. **Update Web Interface** (`update_web_interface`)
- Đồng bộ dữ liệu từ output sang web interface
- Validate dữ liệu web interface
- Khởi động web server tự động
- Kiểm tra tính toàn vẹn của dữ liệu

## 🚀 Cách Sử Dụng

### Chạy Toàn Bộ Workflow

```bash
# Chạy workflow đầy đủ
python scripts/wyckoff_workflow.py

# Với các tham số tùy chỉnh
python scripts/wyckoff_workflow.py \
    --input-dir input \
    --output-dir output \
    --web-dir src/vue_report \
    --scripts-dir scripts
```

### Chạy Từng Bước Riêng Lẻ

```bash
# Chỉ validate dữ liệu input
python scripts/wyckoff_workflow.py --step validate_input

# Chỉ chạy phân tích
python scripts/wyckoff_workflow.py --step run_analysis

# Chỉ cập nhật web interface
python scripts/wyckoff_workflow.py --step update_web_interface
```

### Bỏ Qua Một Số Bước

```bash
# Bỏ qua validation và clean data
python scripts/wyckoff_workflow.py --skip-steps validate_input clean_data
```

## 📊 Sử Dụng Các Script Riêng Lẻ

### 1. Validate Input Data

```bash
# Validate tất cả files
python scripts/validate_input_data.py

# Validate một symbol cụ thể
python scripts/validate_input_data.py --symbol VCB

# Với thư mục input tùy chỉnh
python scripts/validate_input_data.py --input-dir /path/to/input
```

### 2. Batch Analysis

```bash
# Chạy phân tích batch
python scripts/batch_analysis_robust.py

# Với số workers tùy chỉnh
python scripts/batch_analysis_robust.py --workers 8

# Retry các symbols thất bại
python scripts/batch_analysis_robust.py --retry-failed
```

### 3. Update Web Interface

```bash
# Cập nhật web interface
python scripts/update_web_interface.py

# Không khởi động web server
python scripts/update_web_interface.py --no-server

# Với port tùy chỉnh
python scripts/update_web_interface.py --port 3000
```

## 📁 Cấu Trúc Dữ Liệu

### Input Directory
```
input/
├── VCB_daily_2010-01-01_2025-10-20_full.csv
├── VIC_daily_2010-01-01_2025-10-20_full.csv
└── ...
```

### Output Directory
```
output/
├── VCB/
│   ├── VCB_analysis.csv
│   ├── VCB_summary.json
│   ├── VCB_recommendations.json
│   └── VCB_phase_history.json
├── VIC/
│   └── ...
└── dashboard_data.json
```

### Web Interface Directory
```
src/vue_report/
├── index.html
├── output/          # Được đồng bộ từ output/
│   ├── VCB/
│   ├── VIC/
│   └── dashboard_data.json
└── ...
```

## 🔧 Xử Lý Lỗi

### Lỗi Duplicate Dates
```bash
# Script sẽ tự động sửa duplicate dates
python scripts/validate_input_data.py
```

### Symbols Thất Bại
```bash
# Retry các symbols thất bại
python scripts/batch_analysis_robust.py --retry-failed
```

### Web Interface Không Cập Nhật
```bash
# Cập nhật lại web interface
python scripts/update_web_interface.py
```

## 📝 Logging

Tất cả scripts đều có logging chi tiết:

- `validation.log` - Log của validate_input_data.py
- `batch_analysis.log` - Log của batch_analysis_robust.py  
- `web_update.log` - Log của update_web_interface.py
- `wyckoff_workflow.log` - Log của wyckoff_workflow.py

## ⚡ Performance Tips

### 1. Số Workers Song Song
```bash
# Sử dụng số workers phù hợp với CPU
python scripts/batch_analysis_robust.py --workers 4
```

### 2. Bỏ Qua Các Bước Không Cần Thiết
```bash
# Nếu dữ liệu đã clean, bỏ qua validation
python scripts/wyckoff_workflow.py --skip-steps validate_input clean_data
```

### 3. Chạy Riêng Lẻ Các Bước
```bash
# Chạy validation trước
python scripts/wyckoff_workflow.py --step validate_input

# Sau đó chạy analysis
python scripts/wyckoff_workflow.py --step run_analysis
```

## 🎯 Best Practices

### 1. Luôn Validate Trước Khi Phân Tích
```bash
python scripts/validate_input_data.py
```

### 2. Kiểm Tra Kết Quả Sau Mỗi Bước
```bash
# Kiểm tra dashboard_data.json
cat output/dashboard_data.json | jq '.successful_analysis'
```

### 3. Backup Dữ Liệu Quan Trọng
```bash
# Backup trước khi chạy workflow
cp -r output output_backup_$(date +%Y%m%d_%H%M%S)
```

### 4. Monitor Log Files
```bash
# Theo dõi log real-time
tail -f wyckoff_workflow.log
```

## 🚨 Troubleshooting

### Lỗi "Index must be unique"
```bash
# Chạy validation để sửa duplicate dates
python scripts/validate_input_data.py
```

### Web Server Không Khởi Động
```bash
# Kiểm tra port đang sử dụng
lsof -i :8080

# Khởi động với port khác
python scripts/update_web_interface.py --port 3000
```

### Memory Issues
```bash
# Giảm số workers
python scripts/batch_analysis_robust.py --workers 2
```

## 📞 Support

Nếu gặp vấn đề:

1. Kiểm tra log files để xem chi tiết lỗi
2. Chạy từng bước riêng lẻ để isolate vấn đề
3. Kiểm tra cấu trúc dữ liệu input
4. Đảm bảo có đủ quyền ghi trong các thư mục

## 🎉 Kết Quả Mong Đợi

Sau khi workflow hoàn tất thành công:

- ✅ Tất cả symbols đã được phân tích
- ✅ Web interface đã được cập nhật
- ✅ Web server đang chạy trên http://localhost:8080
- ✅ Có thể truy cập dashboard để xem kết quả

---

**Lưu ý**: Workflow này được thiết kế để đảm bảo tính nhất quán và không bị thiếu sót. Luôn chạy đầy đủ các bước để có kết quả tốt nhất.
