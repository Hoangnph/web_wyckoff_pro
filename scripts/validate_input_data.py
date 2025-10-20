#!/usr/bin/env python3
"""
Script kiểm tra và làm sạch dữ liệu input trước khi phân tích.
Đảm bảo dữ liệu đúng định dạng và không có lỗi duplicate dates.
"""

import os
import sys
import pandas as pd
import glob
from pathlib import Path
from typing import List, Dict, Tuple, Optional
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('validation.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class InputDataValidator:
    """Class để validate và làm sạch dữ liệu input."""
    
    def __init__(self, input_dir: str = "input"):
        self.input_dir = Path(input_dir)
        self.validation_results = {
            'total_files': 0,
            'valid_files': 0,
            'invalid_files': 0,
            'duplicate_fixed': 0,
            'errors': []
        }
    
    def validate_file_structure(self) -> List[str]:
        """Kiểm tra cấu trúc thư mục input."""
        logger.info("🔍 Kiểm tra cấu trúc thư mục input...")
        
        if not self.input_dir.exists():
            raise FileNotFoundError(f"Thư mục input không tồn tại: {self.input_dir}")
        
        # Tìm tất cả file CSV
        csv_files = list(self.input_dir.glob("*_daily_*.csv"))
        logger.info(f"📁 Tìm thấy {len(csv_files)} file CSV")
        
        if not csv_files:
            raise ValueError("Không tìm thấy file CSV nào trong thư mục input")
        
        return [str(f) for f in csv_files]
    
    def check_file_format(self, file_path: str) -> Tuple[bool, List[str]]:
        """Kiểm tra định dạng file CSV."""
        errors = []
        
        try:
            # Kiểm tra encoding
            try:
                df = pd.read_csv(file_path, encoding='utf-8')
            except UnicodeDecodeError:
                try:
                    df = pd.read_csv(file_path, encoding='latin-1')
                except UnicodeDecodeError:
                    errors.append("Không thể đọc file với encoding UTF-8 hoặc Latin-1")
                    return False, errors
            
            # Kiểm tra cột bắt buộc
            required_columns = ['date', 'open', 'high', 'low', 'close', 'volume']
            missing_columns = [col for col in required_columns if col not in df.columns]
            if missing_columns:
                errors.append(f"Thiếu cột bắt buộc: {missing_columns}")
            
            # Kiểm tra dữ liệu rỗng
            if df.empty:
                errors.append("File không có dữ liệu")
            
            # Kiểm tra kiểu dữ liệu
            if not df.empty:
                if not pd.api.types.is_datetime64_any_dtype(df['date']):
                    try:
                        df['date'] = pd.to_datetime(df['date'])
                    except:
                        errors.append("Cột 'date' không thể chuyển đổi thành datetime")
                
                # Kiểm tra giá trị âm
                price_columns = ['open', 'high', 'low', 'close']
                for col in price_columns:
                    if col in df.columns and (df[col] < 0).any():
                        errors.append(f"Cột '{col}' có giá trị âm")
                
                # Kiểm tra volume âm
                if 'volume' in df.columns and (df['volume'] < 0).any():
                    errors.append("Cột 'volume' có giá trị âm")
            
            return len(errors) == 0, errors
            
        except Exception as e:
            errors.append(f"Lỗi khi đọc file: {str(e)}")
            return False, errors
    
    def check_duplicate_dates(self, file_path: str) -> Tuple[bool, int]:
        """Kiểm tra và sửa duplicate dates."""
        try:
            df = pd.read_csv(file_path)
            initial_rows = len(df)
            initial_unique_dates = df['date'].nunique()
            
            if initial_rows != initial_unique_dates:
                logger.warning(f"🔧 {os.path.basename(file_path)}: Tìm thấy {initial_rows - initial_unique_dates} dòng trùng lặp")
                
                # Sửa duplicate dates
                df.drop_duplicates(subset=['date'], inplace=True)
                df.sort_values(by='date', inplace=True)
                df.to_csv(file_path, index=False)
                
                logger.info(f"✅ {os.path.basename(file_path)}: Đã sửa thành công")
                logger.info(f"   - Trước: {initial_rows} dòng, {initial_unique_dates} ngày unique")
                logger.info(f"   - Sau: {len(df)} dòng, {df['date'].nunique()} ngày unique")
                
                return True, initial_rows - initial_unique_dates
            else:
                logger.info(f"✅ {os.path.basename(file_path)}: Không có duplicate dates")
                return False, 0
                
        except Exception as e:
            logger.error(f"❌ Lỗi khi kiểm tra duplicate dates cho {file_path}: {e}")
            return False, 0
    
    def validate_single_file(self, file_path: str) -> Dict[str, any]:
        """Validate một file duy nhất."""
        filename = os.path.basename(file_path)
        result = {
            'file': filename,
            'valid': False,
            'duplicate_fixed': False,
            'errors': []
        }
        
        try:
            # Kiểm tra định dạng
            is_valid, errors = self.check_file_format(file_path)
            result['errors'] = errors
            
            if not is_valid:
                logger.error(f"❌ {filename}: Lỗi định dạng - {errors}")
                return result
            
            # Kiểm tra duplicate dates
            has_duplicates, fixed_count = self.check_duplicate_dates(file_path)
            result['duplicate_fixed'] = has_duplicates
            
            result['valid'] = True
            logger.info(f"✅ {filename}: File hợp lệ")
            
        except Exception as e:
            result['errors'].append(f"Lỗi không xác định: {str(e)}")
            logger.error(f"❌ {filename}: {e}")
        
        return result
    
    def validate_all_files(self) -> Dict[str, any]:
        """Validate tất cả files trong thư mục input."""
        logger.info("🚀 Bắt đầu validation dữ liệu input...")
        logger.info("=" * 60)
        
        # Lấy danh sách files
        csv_files = self.validate_file_structure()
        self.validation_results['total_files'] = len(csv_files)
        
        # Validate từng file
        for file_path in csv_files:
            result = self.validate_single_file(file_path)
            
            if result['valid']:
                self.validation_results['valid_files'] += 1
            else:
                self.validation_results['invalid_files'] += 1
                self.validation_results['errors'].append(result)
            
            if result['duplicate_fixed']:
                self.validation_results['duplicate_fixed'] += 1
        
        # In kết quả tổng hợp
        logger.info("=" * 60)
        logger.info("📊 KẾT QUẢ VALIDATION:")
        logger.info(f"   📁 Tổng số files: {self.validation_results['total_files']}")
        logger.info(f"   ✅ Files hợp lệ: {self.validation_results['valid_files']}")
        logger.info(f"   ❌ Files lỗi: {self.validation_results['invalid_files']}")
        logger.info(f"   🔧 Files đã sửa duplicate: {self.validation_results['duplicate_fixed']}")
        
        if self.validation_results['invalid_files'] > 0:
            logger.warning("⚠️ Có files lỗi, vui lòng kiểm tra:")
            for error in self.validation_results['errors']:
                logger.warning(f"   - {error['file']}: {error['errors']}")
        
        return self.validation_results
    
    def get_clean_symbols(self) -> List[str]:
        """Lấy danh sách symbols đã được validate."""
        csv_files = self.validate_file_structure()
        symbols = []
        
        for file_path in csv_files:
            filename = os.path.basename(file_path)
            symbol = filename.split('_')[0]
            symbols.append(symbol)
        
        return sorted(symbols)


def main():
    """Main function."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Validate và làm sạch dữ liệu input")
    parser.add_argument("--input-dir", "-i", default="input",
                       help="Thư mục chứa dữ liệu input (default: input)")
    parser.add_argument("--symbol", "-s", 
                       help="Validate chỉ một symbol cụ thể")
    
    args = parser.parse_args()
    
    try:
        validator = InputDataValidator(args.input_dir)
        
        if args.symbol:
            # Validate một symbol cụ thể
            file_pattern = f"{args.symbol}_daily_*.csv"
            files = list(Path(args.input_dir).glob(file_pattern))
            
            if not files:
                logger.error(f"Không tìm thấy file cho symbol: {args.symbol}")
                return 1
            
            result = validator.validate_single_file(str(files[0]))
            if result['valid']:
                logger.info(f"✅ Symbol {args.symbol} đã sẵn sàng cho phân tích")
                return 0
            else:
                logger.error(f"❌ Symbol {args.symbol} có lỗi: {result['errors']}")
                return 1
        else:
            # Validate tất cả files
            results = validator.validate_all_files()
            
            if results['invalid_files'] == 0:
                logger.info("🎉 Tất cả dữ liệu đã sẵn sàng cho phân tích!")
                return 0
            else:
                logger.error(f"❌ Có {results['invalid_files']} files lỗi cần sửa")
                return 1
                
    except Exception as e:
        logger.error(f"❌ Lỗi trong quá trình validation: {e}")
        return 1


if __name__ == "__main__":
    exit(main())
