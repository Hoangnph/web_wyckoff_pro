#!/usr/bin/env python3
"""
Workflow chính tích hợp tất cả các bước xử lý dữ liệu Wyckoff Analysis.
Đảm bảo quy trình chuẩn từ input đến web interface không bị thiếu sót.
"""

import os
import sys
import json
import logging
import argparse
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime
import subprocess

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('wyckoff_workflow.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class WyckoffWorkflow:
    """Class chính để quản lý workflow Wyckoff Analysis."""
    
    def __init__(self, 
                 input_dir: str = "input",
                 output_dir: str = "output", 
                 web_dir: str = "src/vue_report",
                 scripts_dir: str = "scripts"):
        self.input_dir = Path(input_dir)
        self.output_dir = Path(output_dir)
        self.web_dir = Path(web_dir)
        self.scripts_dir = Path(scripts_dir)
        
        # Workflow steps
        self.steps = [
            "validate_input",
            "clean_data", 
            "run_analysis",
            "update_web_interface"
        ]
        
        self.results = {
            'start_time': None,
            'end_time': None,
            'duration': None,
            'steps_completed': [],
            'steps_failed': [],
            'total_symbols': 0,
            'successful_symbols': 0,
            'failed_symbols': 0,
            'errors': []
        }
    
    def run_command(self, cmd: list, description: str) -> bool:
        """Chạy command và log kết quả."""
        logger.info(f"🔄 {description}...")
        
        try:
            result = subprocess.run(
                cmd, 
                capture_output=True, 
                text=True, 
                cwd=Path.cwd()
            )
            
            if result.returncode == 0:
                logger.info(f"✅ {description} thành công")
                if result.stdout.strip():
                    logger.debug(f"Output: {result.stdout.strip()}")
                return True
            else:
                logger.error(f"❌ {description} thất bại")
                logger.error(f"Error: {result.stderr.strip()}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Lỗi khi chạy {description}: {e}")
            return False
    
    def step_validate_input(self) -> bool:
        """Bước 1: Validate dữ liệu input."""
        logger.info("=" * 60)
        logger.info("📋 BƯỚC 1: VALIDATE DỮ LIỆU INPUT")
        logger.info("=" * 60)
        
        validate_script = self.scripts_dir / "validate_input_data.py"
        
        if not validate_script.exists():
            logger.error(f"❌ Không tìm thấy script validation: {validate_script}")
            return False
        
        cmd = [sys.executable, str(validate_script), "--input-dir", str(self.input_dir)]
        
        success = self.run_command(cmd, "Validate dữ liệu input")
        
        if success:
            self.results['steps_completed'].append("validate_input")
        else:
            self.results['steps_failed'].append("validate_input")
            self.results['errors'].append("Validation input thất bại")
        
        return success
    
    def step_clean_data(self) -> bool:
        """Bước 2: Làm sạch dữ liệu (nếu cần)."""
        logger.info("=" * 60)
        logger.info("📋 BƯỚC 2: LÀM SẠCH DỮ LIỆU")
        logger.info("=" * 60)
        
        # Kiểm tra có file duplicate không
        csv_files = list(self.input_dir.glob("*_daily_*.csv"))
        has_duplicates = False
        
        for csv_file in csv_files:
            try:
                import pandas as pd
                df = pd.read_csv(csv_file)
                if len(df) != df['date'].nunique():
                    has_duplicates = True
                    break
            except:
                continue
        
        if not has_duplicates:
            logger.info("✅ Không có duplicate dates, bỏ qua bước làm sạch")
            self.results['steps_completed'].append("clean_data")
            return True
        
        # Chạy script làm sạch
        validate_script = self.scripts_dir / "validate_input_data.py"
        cmd = [sys.executable, str(validate_script), "--input-dir", str(self.input_dir)]
        
        success = self.run_command(cmd, "Làm sạch dữ liệu")
        
        if success:
            self.results['steps_completed'].append("clean_data")
        else:
            self.results['steps_failed'].append("clean_data")
            self.results['errors'].append("Làm sạch dữ liệu thất bại")
        
        return success
    
    def step_run_analysis(self) -> bool:
        """Bước 3: Chạy phân tích batch."""
        logger.info("=" * 60)
        logger.info("📋 BƯỚC 3: CHẠY PHÂN TÍCH BATCH")
        logger.info("=" * 60)
        
        analysis_script = self.scripts_dir / "batch_analysis_robust.py"
        
        if not analysis_script.exists():
            logger.error(f"❌ Không tìm thấy script phân tích: {analysis_script}")
            return False
        
        cmd = [
            sys.executable, str(analysis_script),
            "--input-dir", str(self.input_dir),
            "--output-dir", str(self.output_dir)
        ]
        
        success = self.run_command(cmd, "Chạy phân tích batch")
        
        if success:
            # Đọc kết quả phân tích
            dashboard_file = self.output_dir / "dashboard_data.json"
            if dashboard_file.exists():
                try:
                    with open(dashboard_file, 'r', encoding='utf-8') as f:
                        dashboard_data = json.load(f)
                    
                    self.results['total_symbols'] = dashboard_data.get('total_symbols', 0)
                    self.results['successful_symbols'] = dashboard_data.get('successful_analysis', 0)
                    self.results['failed_symbols'] = dashboard_data.get('failed_analysis', 0)
                    
                    logger.info(f"📊 Kết quả phân tích:")
                    logger.info(f"   📁 Tổng symbols: {self.results['total_symbols']}")
                    logger.info(f"   ✅ Thành công: {self.results['successful_symbols']}")
                    logger.info(f"   ❌ Thất bại: {self.results['failed_symbols']}")
                    
                except Exception as e:
                    logger.warning(f"⚠️ Không thể đọc kết quả phân tích: {e}")
            
            self.results['steps_completed'].append("run_analysis")
        else:
            self.results['steps_failed'].append("run_analysis")
            self.results['errors'].append("Phân tích batch thất bại")
        
        return success
    
    def step_update_web_interface(self) -> bool:
        """Bước 4: Cập nhật web interface."""
        logger.info("=" * 60)
        logger.info("📋 BƯỚC 4: CẬP NHẬT WEB INTERFACE")
        logger.info("=" * 60)
        
        update_script = self.scripts_dir / "update_web_interface.py"
        
        if not update_script.exists():
            logger.error(f"❌ Không tìm thấy script cập nhật web: {update_script}")
            return False
        
        cmd = [
            sys.executable, str(update_script),
            "--output-dir", str(self.output_dir),
            "--web-dir", str(self.web_dir),
            "--port", "8080"
        ]
        
        success = self.run_command(cmd, "Cập nhật web interface")
        
        if success:
            self.results['steps_completed'].append("update_web_interface")
        else:
            self.results['steps_failed'].append("update_web_interface")
            self.results['errors'].append("Cập nhật web interface thất bại")
        
        return success
    
    def run_full_workflow(self, skip_steps: Optional[list] = None) -> bool:
        """Chạy toàn bộ workflow."""
        logger.info("🚀 BẮT ĐẦU WYCKOFF ANALYSIS WORKFLOW")
        logger.info("=" * 80)
        
        self.results['start_time'] = datetime.now()
        
        if skip_steps is None:
            skip_steps = []
        
        # Chạy từng bước
        step_functions = {
            "validate_input": self.step_validate_input,
            "clean_data": self.step_clean_data,
            "run_analysis": self.step_run_analysis,
            "update_web_interface": self.step_update_web_interface
        }
        
        for step in self.steps:
            if step in skip_steps:
                logger.info(f"⏭️ Bỏ qua bước: {step}")
                continue
            
            if not step_functions[step]():
                logger.error(f"❌ Workflow dừng tại bước: {step}")
                break
        
        self.results['end_time'] = datetime.now()
        self.results['duration'] = (self.results['end_time'] - self.results['start_time']).total_seconds()
        
        # In tóm tắt kết quả
        self._print_workflow_summary()
        
        return len(self.results['steps_failed']) == 0
    
    def _print_workflow_summary(self):
        """In tóm tắt kết quả workflow."""
        logger.info("=" * 80)
        logger.info("📊 TÓM TẮT WYCKOFF ANALYSIS WORKFLOW")
        logger.info("=" * 80)
        
        logger.info(f"⏱️ Thời gian bắt đầu: {self.results['start_time'].strftime('%Y-%m-%d %H:%M:%S')}")
        logger.info(f"⏱️ Thời gian kết thúc: {self.results['end_time'].strftime('%Y-%m-%d %H:%M:%S')}")
        logger.info(f"⏱️ Tổng thời gian: {self.results['duration']:.2f} giây")
        
        logger.info(f"✅ Các bước hoàn thành: {len(self.results['steps_completed'])}")
        for step in self.results['steps_completed']:
            logger.info(f"   - {step}")
        
        if self.results['steps_failed']:
            logger.info(f"❌ Các bước thất bại: {len(self.results['steps_failed'])}")
            for step in self.results['steps_failed']:
                logger.info(f"   - {step}")
        
        if self.results['total_symbols'] > 0:
            logger.info(f"📊 Kết quả phân tích:")
            logger.info(f"   📁 Tổng symbols: {self.results['total_symbols']}")
            logger.info(f"   ✅ Thành công: {self.results['successful_symbols']}")
            logger.info(f"   ❌ Thất bại: {self.results['failed_symbols']}")
            logger.info(f"   📈 Tỷ lệ thành công: {(self.results['successful_symbols']/self.results['total_symbols']*100):.1f}%")
        
        if self.results['errors']:
            logger.warning("⚠️ Các lỗi gặp phải:")
            for error in self.results['errors']:
                logger.warning(f"   - {error}")
        
        logger.info("=" * 80)
        
        if len(self.results['steps_failed']) == 0:
            logger.info("🎉 WORKFLOW HOÀN TẤT THÀNH CÔNG!")
            logger.info("🌐 Truy cập web interface: http://localhost:8080")
        else:
            logger.error("❌ WORKFLOW CÓ VẤN ĐỀ!")
            logger.info("💡 Kiểm tra log để xem chi tiết lỗi")


def main():
    """Main function."""
    parser = argparse.ArgumentParser(description="Wyckoff Analysis Workflow - Quy trình chuẩn")
    parser.add_argument("--input-dir", "-i", default="input",
                       help="Thư mục chứa dữ liệu input (default: input)")
    parser.add_argument("--output-dir", "-o", default="output",
                       help="Thư mục lưu kết quả phân tích (default: output)")
    parser.add_argument("--web-dir", "-w", default="src/vue_report",
                       help="Thư mục web interface (default: src/vue_report)")
    parser.add_argument("--scripts-dir", "-s", default="scripts",
                       help="Thư mục chứa scripts (default: scripts)")
    parser.add_argument("--skip-steps", nargs="+", 
                       choices=["validate_input", "clean_data", "run_analysis", "update_web_interface"],
                       help="Bỏ qua các bước cụ thể")
    parser.add_argument("--step", 
                       choices=["validate_input", "clean_data", "run_analysis", "update_web_interface"],
                       help="Chỉ chạy một bước cụ thể")
    
    args = parser.parse_args()
    
    try:
        workflow = WyckoffWorkflow(
            input_dir=args.input_dir,
            output_dir=args.output_dir,
            web_dir=args.web_dir,
            scripts_dir=args.scripts_dir
        )
        
        if args.step:
            # Chỉ chạy một bước
            step_functions = {
                "validate_input": workflow.step_validate_input,
                "clean_data": workflow.step_clean_data,
                "run_analysis": workflow.step_run_analysis,
                "update_web_interface": workflow.step_update_web_interface
            }
            
            success = step_functions[args.step]()
            return 0 if success else 1
        else:
            # Chạy toàn bộ workflow
            success = workflow.run_full_workflow(skip_steps=args.skip_steps or [])
            return 0 if success else 1
            
    except Exception as e:
        logger.error(f"❌ Lỗi trong workflow: {e}")
        return 1


if __name__ == "__main__":
    exit(main())
