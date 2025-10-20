#!/usr/bin/env bash
"""
Quick Start Script cho Wyckoff Analysis Workflow
Script này cung cấp các lệnh nhanh để chạy workflow một cách dễ dàng.
"""

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Default paths
INPUT_DIR="input"
OUTPUT_DIR="output"
WEB_DIR="src/vue_report"
SCRIPTS_DIR="scripts"

# Function to print colored output
print_info() {
    echo -e "${BLUE}ℹ️  $1${NC}"
}

print_success() {
    echo -e "${GREEN}✅ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠️  $1${NC}"
}

print_error() {
    echo -e "${RED}❌ $1${NC}"
}

# Function to check if Python is available
check_python() {
    if ! command -v python3 &> /dev/null; then
        print_error "Python3 không được tìm thấy. Vui lòng cài đặt Python3."
        exit 1
    fi
    print_success "Python3 đã sẵn sàng"
}

# Function to check if required directories exist
check_directories() {
    print_info "Kiểm tra cấu trúc thư mục..."
    
    if [ ! -d "$INPUT_DIR" ]; then
        print_error "Thư mục input không tồn tại: $INPUT_DIR"
        exit 1
    fi
    
    if [ ! -d "$SCRIPTS_DIR" ]; then
        print_error "Thư mục scripts không tồn tại: $SCRIPTS_DIR"
        exit 1
    fi
    
    if [ ! -d "$WEB_DIR" ]; then
        print_error "Thư mục web interface không tồn tại: $WEB_DIR"
        exit 1
    fi
    
    print_success "Cấu trúc thư mục hợp lệ"
}

# Function to run full workflow
run_full_workflow() {
    print_info "🚀 Bắt đầu Wyckoff Analysis Workflow..."
    echo "=================================================="
    
    python3 "$SCRIPTS_DIR/wyckoff_workflow.py" \
        --input-dir "$INPUT_DIR" \
        --output-dir "$OUTPUT_DIR" \
        --web-dir "$WEB_DIR" \
        --scripts-dir "$SCRIPTS_DIR"
    
    if [ $? -eq 0 ]; then
        print_success "Workflow hoàn tất thành công!"
        print_info "🌐 Truy cập web interface: http://localhost:8080"
    else
        print_error "Workflow có lỗi. Kiểm tra log để xem chi tiết."
        exit 1
    fi
}

# Function to validate input data only
validate_input() {
    print_info "🔍 Validate dữ liệu input..."
    
    python3 "$SCRIPTS_DIR/validate_input_data.py" --input-dir "$INPUT_DIR"
    
    if [ $? -eq 0 ]; then
        print_success "Validation hoàn tất!"
    else
        print_error "Validation có lỗi."
        exit 1
    fi
}

# Function to run analysis only
run_analysis() {
    print_info "📊 Chạy phân tích batch..."
    
    python3 "$SCRIPTS_DIR/batch_analysis_robust.py" \
        --input-dir "$INPUT_DIR" \
        --output-dir "$OUTPUT_DIR"
    
    if [ $? -eq 0 ]; then
        print_success "Phân tích hoàn tất!"
    else
        print_error "Phân tích có lỗi."
        exit 1
    fi
}

# Function to update web interface only
update_web() {
    print_info "🌐 Cập nhật web interface..."
    
    python3 "$SCRIPTS_DIR/update_web_interface.py" \
        --output-dir "$OUTPUT_DIR" \
        --web-dir "$WEB_DIR"
    
    if [ $? -eq 0 ]; then
        print_success "Web interface đã được cập nhật!"
        print_info "🌐 Truy cập: http://localhost:8080"
    else
        print_error "Cập nhật web interface có lỗi."
        exit 1
    fi
}

# Function to retry failed symbols
retry_failed() {
    print_info "🔄 Thử lại các symbols thất bại..."
    
    python3 "$SCRIPTS_DIR/batch_analysis_robust.py" \
        --input-dir "$INPUT_DIR" \
        --output-dir "$OUTPUT_DIR" \
        --retry-failed
    
    if [ $? -eq 0 ]; then
        print_success "Retry hoàn tất!"
    else
        print_error "Retry có lỗi."
        exit 1
    fi
}

# Function to show status
show_status() {
    print_info "📊 Trạng thái hiện tại:"
    echo "=================================================="
    
    # Count input files
    INPUT_COUNT=$(find "$INPUT_DIR" -name "*_daily_*.csv" | wc -l)
    print_info "📁 Input files: $INPUT_COUNT"
    
    # Count output directories
    OUTPUT_COUNT=$(find "$OUTPUT_DIR" -maxdepth 1 -type d -name "[A-Z]*" | wc -l)
    print_info "📊 Output symbols: $OUTPUT_COUNT"
    
    # Check web interface
    if [ -f "$WEB_DIR/output/dashboard_data.json" ]; then
        WEB_COUNT=$(python3 -c "import json; data=json.load(open('$WEB_DIR/output/dashboard_data.json')); print(data.get('successful_analysis', 0))")
        print_info "🌐 Web interface symbols: $WEB_COUNT"
    else
        print_warning "Web interface chưa được cập nhật"
    fi
    
    # Check if web server is running
    if lsof -i :8080 &> /dev/null; then
        print_success "Web server đang chạy trên port 8080"
    else
        print_warning "Web server chưa chạy"
    fi
}

# Function to show help
show_help() {
    echo "Wyckoff Analysis Workflow - Quick Start"
    echo "======================================"
    echo ""
    echo "Usage: $0 [COMMAND]"
    echo ""
    echo "Commands:"
    echo "  full        Chạy toàn bộ workflow (default)"
    echo "  validate    Chỉ validate dữ liệu input"
    echo "  analyze     Chỉ chạy phân tích batch"
    echo "  web         Chỉ cập nhật web interface"
    echo "  retry       Thử lại các symbols thất bại"
    echo "  status      Hiển thị trạng thái hiện tại"
    echo "  help        Hiển thị hướng dẫn này"
    echo ""
    echo "Examples:"
    echo "  $0 full     # Chạy workflow đầy đủ"
    echo "  $0 validate # Chỉ validate input"
    echo "  $0 status   # Xem trạng thái"
    echo ""
}

# Main function
main() {
    # Check prerequisites
    check_python
    check_directories
    
    # Parse command
    COMMAND=${1:-full}
    
    case $COMMAND in
        "full")
            run_full_workflow
            ;;
        "validate")
            validate_input
            ;;
        "analyze")
            run_analysis
            ;;
        "web")
            update_web
            ;;
        "retry")
            retry_failed
            ;;
        "status")
            show_status
            ;;
        "help"|"-h"|"--help")
            show_help
            ;;
        *)
            print_error "Lệnh không hợp lệ: $COMMAND"
            show_help
            exit 1
            ;;
    esac
}

# Run main function
main "$@"
