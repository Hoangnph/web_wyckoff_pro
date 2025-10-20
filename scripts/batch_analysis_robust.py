#!/usr/bin/env python3
"""
Script phân tích batch với error handling và retry mechanism.
Đảm bảo phân tích thành công tất cả symbols với xử lý lỗi thông minh.
"""

import os
import sys
import json
import time
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime
import multiprocessing
from concurrent.futures import ProcessPoolExecutor, as_completed
import traceback

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from cli.batch_run import analyze_single_stock, extract_symbol_from_filename
from validation.checks import validate_ohlcv, sanitize_ohlcv
from io.loader import load_ohlcv_csv

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('batch_analysis.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class BatchAnalyzer:
    """Class để chạy phân tích batch với error handling."""
    
    def __init__(self, input_dir: str = "input", output_dir: str = "output"):
        self.input_dir = Path(input_dir)
        self.output_dir = Path(output_dir)
        self.max_retries = 3
        self.retry_delay = 2  # seconds
        
        # Tạo output directory nếu chưa có
        self.output_dir.mkdir(exist_ok=True)
        
        self.results = {
            'total_symbols': 0,
            'successful': 0,
            'failed': 0,
            'retried': 0,
            'symbols': [],
            'failed_symbols': [],
            'start_time': None,
            'end_time': None,
            'duration': None
        }
    
    def get_input_files(self) -> List[str]:
        """Lấy danh sách file input."""
        csv_pattern = str(self.input_dir / "*_daily_*.csv")
        csv_files = []
        
        for file_path in Path(self.input_dir).glob("*_daily_*.csv"):
            csv_files.append(str(file_path))
        
        logger.info(f"📁 Tìm thấy {len(csv_files)} file CSV để phân tích")
        return sorted(csv_files)
    
    def analyze_with_retry(self, input_file: str, symbol: str, max_retries: int = 3) -> Dict[str, Any]:
        """Phân tích một symbol với retry mechanism."""
        logger.info(f"🔄 Bắt đầu phân tích {symbol}...")
        
        for attempt in range(max_retries + 1):
            try:
                if attempt > 0:
                    logger.warning(f"🔄 Retry {attempt}/{max_retries} cho {symbol}")
                    time.sleep(self.retry_delay * attempt)
                
                # Chạy phân tích
                result = analyze_single_stock((input_file, symbol, str(self.output_dir)))
                
                if result.get("has_data", False):
                    logger.info(f"✅ {symbol}: Phân tích thành công")
                    return result
                else:
                    logger.warning(f"⚠️ {symbol}: Phân tích không có dữ liệu - {result.get('error', 'Unknown error')}")
                    
                    # Thử sửa lỗi duplicate dates nếu có
                    if "Index must be unique" in str(result.get('error', '')):
                        logger.info(f"🔧 Thử sửa duplicate dates cho {symbol}...")
                        self._fix_duplicate_dates(input_file)
                        continue
                    
                    return result
                    
            except Exception as e:
                logger.error(f"❌ {symbol}: Lỗi attempt {attempt + 1} - {str(e)}")
                
                if attempt == max_retries:
                    return {
                        "symbol": symbol,
                        "error": f"Failed after {max_retries + 1} attempts: {str(e)}",
                        "has_data": False,
                        "traceback": traceback.format_exc()
                    }
        
        return {
            "symbol": symbol,
            "error": "Max retries exceeded",
            "has_data": False
        }
    
    def _fix_duplicate_dates(self, file_path: str) -> bool:
        """Sửa duplicate dates trong file."""
        try:
            df = pd.read_csv(file_path)
            initial_rows = len(df)
            initial_unique_dates = df['date'].nunique()
            
            if initial_rows != initial_unique_dates:
                logger.info(f"🔧 Sửa {initial_rows - initial_unique_dates} duplicate dates")
                df.drop_duplicates(subset=['date'], inplace=True)
                df.sort_values(by='date', inplace=True)
                df.to_csv(file_path, index=False)
                return True
            return False
        except Exception as e:
            logger.error(f"❌ Lỗi khi sửa duplicate dates: {e}")
            return False
    
    def run_parallel_analysis(self, max_workers: Optional[int] = None) -> Dict[str, Any]:
        """Chạy phân tích song song với error handling."""
        logger.info("🚀 Bắt đầu phân tích batch...")
        logger.info("=" * 60)
        
        # Lấy danh sách files
        csv_files = self.get_input_files()
        if not csv_files:
            raise ValueError("Không tìm thấy file CSV nào để phân tích")
        
        # Chuẩn bị arguments
        args_list = []
        symbols = []
        
        for csv_file in csv_files:
            symbol = extract_symbol_from_filename(csv_file)
            symbols.append(symbol)
            args_list.append((csv_file, symbol))
        
        self.results['total_symbols'] = len(symbols)
        self.results['start_time'] = datetime.now()
        
        # Set up parallel processing
        if max_workers is None:
            max_workers = min(multiprocessing.cpu_count(), len(symbols))
        
        logger.info(f"🔧 Sử dụng {max_workers} workers song song")
        
        # Chạy phân tích song song
        successful_results = []
        failed_results = []
        
        with ProcessPoolExecutor(max_workers=max_workers) as executor:
            # Submit all tasks
            future_to_symbol = {
                executor.submit(self.analyze_with_retry, csv_file, symbol): symbol
                for csv_file, symbol in args_list
            }
            
            # Process completed tasks
            for future in as_completed(future_to_symbol):
                symbol = future_to_symbol[future]
                try:
                    result = future.result()
                    
                    if result.get("has_data", False):
                        successful_results.append(result)
                        self.results['successful'] += 1
                    else:
                        failed_results.append(result)
                        self.results['failed'] += 1
                        
                except Exception as e:
                    logger.error(f"❌ {symbol}: Lỗi không xử lý được - {e}")
                    failed_results.append({
                        "symbol": symbol,
                        "error": str(e),
                        "has_data": False
                    })
                    self.results['failed'] += 1
        
        # Cập nhật kết quả
        self.results['symbols'] = successful_results
        self.results['failed_symbols'] = failed_results
        self.results['end_time'] = datetime.now()
        self.results['duration'] = (self.results['end_time'] - self.results['start_time']).total_seconds()
        
        # Tạo dashboard data
        dashboard_data = {
            "symbols": successful_results,
            "failed_symbols": failed_results,
            "total_symbols": len(symbols),
            "successful_analysis": len(successful_results),
            "failed_analysis": len(failed_results),
            "generated_at": self.results['end_time'].isoformat(),
            "input_directory": str(self.input_dir),
            "output_directory": str(self.output_dir),
            "analysis_duration_seconds": self.results['duration']
        }
        
        # Lưu dashboard data
        dashboard_file = self.output_dir / "dashboard_data.json"
        with open(dashboard_file, 'w', encoding='utf-8') as f:
            json.dump(dashboard_data, f, ensure_ascii=False, indent=2)
        
        # In kết quả
        self._print_summary()
        
        return dashboard_data
    
    def _print_summary(self):
        """In tóm tắt kết quả."""
        logger.info("=" * 60)
        logger.info("📊 KẾT QUẢ PHÂN TÍCH BATCH:")
        logger.info(f"   📁 Tổng số symbols: {self.results['total_symbols']}")
        logger.info(f"   ✅ Thành công: {self.results['successful']}")
        logger.info(f"   ❌ Thất bại: {self.results['failed']}")
        logger.info(f"   ⏱️ Thời gian: {self.results['duration']:.2f} giây")
        logger.info(f"   📈 Tỷ lệ thành công: {(self.results['successful']/self.results['total_symbols']*100):.1f}%")
        
        if self.results['failed_symbols']:
            logger.warning("⚠️ Symbols thất bại:")
            for failed in self.results['failed_symbols']:
                logger.warning(f"   - {failed['symbol']}: {failed.get('error', 'Unknown error')}")
        
        logger.info("=" * 60)
    
    def retry_failed_symbols(self) -> Dict[str, Any]:
        """Thử lại các symbols thất bại."""
        if not self.results['failed_symbols']:
            logger.info("✅ Không có symbols nào thất bại để retry")
            return self.results
        
        logger.info(f"🔄 Thử lại {len(self.results['failed_symbols'])} symbols thất bại...")
        
        retry_results = []
        for failed_symbol in self.results['failed_symbols']:
            symbol = failed_symbol['symbol']
            
            # Tìm file input
            csv_files = list(self.input_dir.glob(f"{symbol}_daily_*.csv"))
            if not csv_files:
                logger.error(f"❌ Không tìm thấy file input cho {symbol}")
                continue
            
            # Thử phân tích lại
            result = self.analyze_with_retry(str(csv_files[0]), symbol, max_retries=2)
            
            if result.get("has_data", False):
                logger.info(f"✅ {symbol}: Retry thành công!")
                retry_results.append(result)
                self.results['successful'] += 1
                self.results['failed'] -= 1
            else:
                logger.error(f"❌ {symbol}: Retry vẫn thất bại - {result.get('error', 'Unknown error')}")
        
        # Cập nhật danh sách symbols thành công
        self.results['symbols'].extend(retry_results)
        
        # Loại bỏ symbols đã retry thành công khỏi danh sách thất bại
        retry_symbols = [r['symbol'] for r in retry_results]
        self.results['failed_symbols'] = [
            f for f in self.results['failed_symbols'] 
            if f['symbol'] not in retry_symbols
        ]
        
        logger.info(f"🎉 Retry hoàn thành! {len(retry_results)} symbols đã được sửa")
        
        return self.results


def main():
    """Main function."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Chạy phân tích batch Wyckoff với error handling")
    parser.add_argument("--input-dir", "-i", default="input",
                       help="Thư mục chứa dữ liệu input (default: input)")
    parser.add_argument("--output-dir", "-o", default="output",
                       help="Thư mục lưu kết quả phân tích (default: output)")
    parser.add_argument("--workers", "-w", type=int,
                       help="Số workers song song (default: CPU count)")
    parser.add_argument("--retry-failed", action="store_true",
                       help="Thử lại các symbols thất bại")
    
    args = parser.parse_args()
    
    try:
        analyzer = BatchAnalyzer(args.input_dir, args.output_dir)
        
        if args.retry_failed:
            # Chỉ retry các symbols thất bại
            results = analyzer.retry_failed_symbols()
        else:
            # Chạy phân tích batch đầy đủ
            results = analyzer.run_parallel_analysis(args.workers)
        
        # Kiểm tra kết quả
        if results['failed_analysis'] == 0:
            logger.info("🎉 Tất cả symbols đã được phân tích thành công!")
            return 0
        else:
            logger.warning(f"⚠️ Còn {results['failed_analysis']} symbols thất bại")
            logger.info("💡 Sử dụng --retry-failed để thử lại các symbols thất bại")
            return 1
            
    except Exception as e:
        logger.error(f"❌ Lỗi trong quá trình phân tích batch: {e}")
        logger.error(traceback.format_exc())
        return 1


if __name__ == "__main__":
    exit(main())
