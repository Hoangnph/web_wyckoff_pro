#!/usr/bin/env python3
"""
Script cập nhật web interface với dữ liệu phân tích mới.
Đảm bảo web interface luôn có dữ liệu mới nhất và đồng bộ.
"""

import os
import sys
import json
import shutil
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime
import subprocess

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('web_update.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class WebInterfaceUpdater:
    """Class để cập nhật web interface."""
    
    def __init__(self, output_dir: str = "output", web_dir: str = "src/vue_report"):
        self.output_dir = Path(output_dir)
        self.web_dir = Path(web_dir)
        self.web_output_dir = self.web_dir / "output"
        
        # Tạo web output directory nếu chưa có
        self.web_output_dir.mkdir(exist_ok=True)
    
    def check_web_interface_exists(self) -> bool:
        """Kiểm tra web interface có tồn tại không."""
        index_file = self.web_dir / "index.html"
        return index_file.exists()
    
    def get_analysis_results(self) -> Dict[str, Any]:
        """Lấy kết quả phân tích từ output directory."""
        dashboard_file = self.output_dir / "dashboard_data.json"
        
        if not dashboard_file.exists():
            logger.error("❌ Không tìm thấy dashboard_data.json")
            return {}
        
        try:
            with open(dashboard_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            logger.info(f"📊 Đã tải dashboard data: {data.get('successful_analysis', 0)} symbols thành công")
            return data
        except Exception as e:
            logger.error(f"❌ Lỗi khi đọc dashboard data: {e}")
            return {}
    
    def sync_output_data(self) -> bool:
        """Đồng bộ dữ liệu từ output sang web interface."""
        logger.info("🔄 Bắt đầu đồng bộ dữ liệu...")
        
        try:
            # Xóa dữ liệu cũ trong web interface
            if self.web_output_dir.exists():
                shutil.rmtree(self.web_output_dir)
                logger.info("🗑️ Đã xóa dữ liệu cũ trong web interface")
            
            # Tạo lại directory
            self.web_output_dir.mkdir(exist_ok=True)
            
            # Copy tất cả dữ liệu từ output sang web interface
            if self.output_dir.exists():
                # Copy tất cả thư mục symbols
                symbol_dirs = [d for d in self.output_dir.iterdir() if d.is_dir() and d.name != "__pycache__"]
                
                for symbol_dir in symbol_dirs:
                    dest_dir = self.web_output_dir / symbol_dir.name
                    shutil.copytree(symbol_dir, dest_dir)
                    logger.debug(f"📁 Đã copy {symbol_dir.name}")
                
                # Copy dashboard_data.json
                dashboard_file = self.output_dir / "dashboard_data.json"
                if dashboard_file.exists():
                    shutil.copy2(dashboard_file, self.web_output_dir / "dashboard_data.json")
                    logger.info("📊 Đã copy dashboard_data.json")
                
                logger.info(f"✅ Đã đồng bộ {len(symbol_dirs)} symbols vào web interface")
                return True
            else:
                logger.error("❌ Thư mục output không tồn tại")
                return False
                
        except Exception as e:
            logger.error(f"❌ Lỗi khi đồng bộ dữ liệu: {e}")
            return False
    
    def validate_web_data(self) -> Dict[str, Any]:
        """Validate dữ liệu trong web interface."""
        logger.info("🔍 Kiểm tra dữ liệu web interface...")
        
        validation_result = {
            'total_symbols': 0,
            'valid_symbols': 0,
            'missing_files': 0,
            'errors': []
        }
        
        # Kiểm tra dashboard_data.json
        dashboard_file = self.web_output_dir / "dashboard_data.json"
        if not dashboard_file.exists():
            validation_result['errors'].append("Thiếu dashboard_data.json")
            return validation_result
        
        try:
            with open(dashboard_file, 'r', encoding='utf-8') as f:
                dashboard_data = json.load(f)
            
            symbols = dashboard_data.get('symbols', [])
            validation_result['total_symbols'] = len(symbols)
            
            # Kiểm tra từng symbol
            for symbol_info in symbols:
                symbol = symbol_info.get('symbol', '')
                symbol_dir = self.web_output_dir / symbol
                
                if not symbol_dir.exists():
                    validation_result['errors'].append(f"Thiếu thư mục cho {symbol}")
                    validation_result['missing_files'] += 1
                    continue
                
                # Kiểm tra các file cần thiết
                required_files = [
                    f"{symbol}_analysis.csv",
                    f"{symbol}_summary.json",
                    f"{symbol}_recommendations.json",
                    f"{symbol}_phase_history.json"
                ]
                
                missing_files = []
                for file_name in required_files:
                    file_path = symbol_dir / file_name
                    if not file_path.exists():
                        missing_files.append(file_name)
                
                if missing_files:
                    validation_result['errors'].append(f"{symbol}: Thiếu files {missing_files}")
                    validation_result['missing_files'] += 1
                else:
                    validation_result['valid_symbols'] += 1
            
            logger.info(f"📊 Validation kết quả:")
            logger.info(f"   📁 Tổng symbols: {validation_result['total_symbols']}")
            logger.info(f"   ✅ Symbols hợp lệ: {validation_result['valid_symbols']}")
            logger.info(f"   ❌ Symbols lỗi: {validation_result['missing_files']}")
            
            return validation_result
            
        except Exception as e:
            validation_result['errors'].append(f"Lỗi đọc dashboard data: {e}")
            logger.error(f"❌ Lỗi khi validate web data: {e}")
            return validation_result
    
    def start_web_server(self, port: int = 8080) -> bool:
        """Khởi động web server."""
        logger.info(f"🌐 Khởi động web server trên port {port}...")
        
        try:
            # Kiểm tra xem server đã chạy chưa
            import socket
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            result = sock.connect_ex(('localhost', port))
            sock.close()
            
            if result == 0:
                logger.info(f"✅ Web server đã chạy trên port {port}")
                logger.info(f"🌐 Truy cập: http://localhost:{port}")
                return True
            
            # Khởi động server mới
            cmd = [
                sys.executable, "-m", "http.server", str(port),
                "--directory", str(self.web_dir)
            ]
            
            # Chạy server trong background
            process = subprocess.Popen(cmd, 
                                    stdout=subprocess.PIPE, 
                                    stderr=subprocess.PIPE)
            
            # Đợi một chút để server khởi động
            import time
            time.sleep(2)
            
            # Kiểm tra server có chạy không
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            result = sock.connect_ex(('localhost', port))
            sock.close()
            
            if result == 0:
                logger.info(f"✅ Web server đã khởi động thành công trên port {port}")
                logger.info(f"🌐 Truy cập: http://localhost:{port}")
                return True
            else:
                logger.error(f"❌ Không thể khởi động web server trên port {port}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Lỗi khi khởi động web server: {e}")
            return False
    
    def update_web_interface(self, start_server: bool = True, port: int = 8080) -> bool:
        """Cập nhật web interface hoàn chỉnh."""
        logger.info("🚀 Bắt đầu cập nhật web interface...")
        logger.info("=" * 60)
        
        # Kiểm tra web interface có tồn tại không
        if not self.check_web_interface_exists():
            logger.error("❌ Web interface không tồn tại. Vui lòng kiểm tra đường dẫn.")
            return False
        
        # Kiểm tra có dữ liệu phân tích không
        analysis_data = self.get_analysis_results()
        if not analysis_data:
            logger.error("❌ Không có dữ liệu phân tích để cập nhật")
            return False
        
        # Đồng bộ dữ liệu
        if not self.sync_output_data():
            logger.error("❌ Không thể đồng bộ dữ liệu")
            return False
        
        # Validate dữ liệu
        validation_result = self.validate_web_data()
        
        if validation_result['missing_files'] > 0:
            logger.warning(f"⚠️ Có {validation_result['missing_files']} symbols có vấn đề")
            for error in validation_result['errors']:
                logger.warning(f"   - {error}")
        else:
            logger.info("✅ Tất cả dữ liệu web interface đều hợp lệ")
        
        # Khởi động web server nếu được yêu cầu
        if start_server:
            if not self.start_web_server(port):
                logger.warning("⚠️ Không thể khởi động web server, nhưng dữ liệu đã được cập nhật")
        
        # In tóm tắt
        logger.info("=" * 60)
        logger.info("📊 TÓM TẮT CẬP NHẬT WEB INTERFACE:")
        logger.info(f"   📁 Symbols đã cập nhật: {validation_result['valid_symbols']}")
        logger.info(f"   ❌ Symbols có vấn đề: {validation_result['missing_files']}")
        logger.info(f"   🌐 Web server: {'Đã khởi động' if start_server else 'Không khởi động'}")
        
        if validation_result['missing_files'] == 0:
            logger.info("🎉 Web interface đã được cập nhật thành công!")
            return True
        else:
            logger.warning("⚠️ Web interface đã được cập nhật nhưng có một số vấn đề")
            return False


def main():
    """Main function."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Cập nhật web interface với dữ liệu phân tích")
    parser.add_argument("--output-dir", "-o", default="output",
                       help="Thư mục chứa kết quả phân tích (default: output)")
    parser.add_argument("--web-dir", "-w", default="src/vue_report",
                       help="Thư mục web interface (default: src/vue_report)")
    parser.add_argument("--port", "-p", type=int, default=8080,
                       help="Port cho web server (default: 8080)")
    parser.add_argument("--no-server", action="store_true",
                       help="Không khởi động web server")
    
    args = parser.parse_args()
    
    try:
        updater = WebInterfaceUpdater(args.output_dir, args.web_dir)
        
        success = updater.update_web_interface(
            start_server=not args.no_server,
            port=args.port
        )
        
        if success:
            logger.info("🎉 Cập nhật web interface hoàn tất!")
            return 0
        else:
            logger.error("❌ Cập nhật web interface có vấn đề")
            return 1
            
    except Exception as e:
        logger.error(f"❌ Lỗi trong quá trình cập nhật web interface: {e}")
        return 1


if __name__ == "__main__":
    exit(main())
