"""
Batch processing script for analyzing multiple stocks in parallel.
"""

from __future__ import annotations

import os
import json
import glob
import multiprocessing
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Tuple
import pandas as pd
from tqdm import tqdm

from ..pipeline.analyze import analyze_file
from ..recommendations.generator import generate_recommendations, determine_wyckoff_phase, assess_risk_level
from ..io.loader import load_ohlcv_csv
from ..validation.checks import validate_ohlcv, sanitize_ohlcv
from ..features.feature_engineering import add_basic_features
from ..tr.tr_detection import detect_tr_candidate
from ..events.wyckoff_events import score_events
from ..filters.regime_filters import add_regime_flags


def extract_symbol_from_filename(filename: str) -> str:
    """Extract stock symbol from filename pattern: {SYMBOL}_daily_*.csv"""
    basename = os.path.basename(filename)
    return basename.split('_')[0]


def generate_phase_history(df: pd.DataFrame, summary: Dict[str, Any], symbol: str) -> List[Dict[str, Any]]:
    """
    Generate phase history from backend analysis.
    
    Args:
        df: Analysis dataframe with features and event scores
        summary: Summary statistics
        symbol: Stock symbol
        
    Returns:
        List of phase history entries
    """
    try:
        if df.empty:
            return []
        
        tr_low = summary.get('tr_low', 0)
        tr_high = summary.get('tr_high', 0)
        tr_confidence = summary.get('tr_confidence', 0)
        
        phase_history = []
        current_phase = None
        phase_start_date = None
        
        # Analyze each day to detect phase changes
        for i, (date, row) in enumerate(df.iterrows()):
            # Determine phase for this day
            daily_summary = {
                'tr_low': tr_low,
                'tr_high': tr_high,
                'tr_confidence': tr_confidence,
                'last_event_score': float(row.get('event_score', 0)),
                'risk_on': bool(row.get('risk_on', False)),
                'high_volatility': bool(row.get('high_volatility', False))
            }
            
            # Create a mini dataframe for this day
            daily_df = df.iloc[:i+1] if i > 0 else df.iloc[:1]
            
            try:
                phase = determine_wyckoff_phase(daily_df, daily_summary, row)
            except:
                phase = "Chưa xác định"
            
            # Check for phase change
            if phase != current_phase:
                # End previous phase
                if current_phase is not None and phase_start_date is not None:
                    prev_row = df.iloc[i-1] if i > 0 else row
                    start_row = df.loc[phase_start_date] if phase_start_date in df.index else row
                    phase_history.append({
                        'phase': current_phase,
                        'start_date': phase_start_date.strftime('%Y-%m-%d'),
                        'end_date': date.strftime('%Y-%m-%d'),
                        'duration_days': (date - phase_start_date).days + 1,  # +1 để bao gồm cả ngày bắt đầu và kết thúc
                        'start_price': float(start_row['close']),
                        'end_price': float(prev_row['close']),
                        'end_event_score': float(prev_row.get('event_score', 0)),
                        'end_risk_level': assess_risk_level(current_phase, tr_confidence, float(prev_row.get('event_score', 0))),
                        'tr_confidence': float(tr_confidence)
                    })
                
                # Start new phase
                current_phase = phase
                phase_start_date = date
        
        # Add final phase
        if current_phase is not None and phase_start_date is not None:
            last_row = df.iloc[-1]
            start_row = df.loc[phase_start_date] if phase_start_date in df.index else last_row
            phase_history.append({
                'phase': current_phase,
                'start_date': phase_start_date.strftime('%Y-%m-%d'),
                'end_date': df.index[-1].strftime('%Y-%m-%d'),
                'duration_days': (df.index[-1] - phase_start_date).days + 1,  # +1 để bao gồm cả ngày bắt đầu và kết thúc
                'start_price': float(start_row['close']),
                'end_price': float(last_row['close']),
                'end_event_score': float(last_row.get('event_score', 0)),
                'end_risk_level': assess_risk_level(current_phase, tr_confidence, float(last_row.get('event_score', 0))),
                'tr_confidence': float(tr_confidence)
            })
        
        return phase_history
        
    except Exception as e:
        print(f"Error generating phase history for {symbol}: {e}")
        return []


def analyze_single_stock(args: Tuple[str, str, str]) -> Dict[str, Any]:
    """
    Analyze a single stock file.
    
    Args:
        args: Tuple of (input_file, symbol, output_dir)
        
    Returns:
        Dictionary with analysis results or error info
    """
    input_file, symbol, output_dir = args
    
    try:
        # Run full analysis pipeline
        df = load_ohlcv_csv(input_file)
        ok, errs = validate_ohlcv(df)
        if not ok:
            # Attempt sanitization for minor inconsistencies
            df, adjusted = sanitize_ohlcv(df)
            ok2, errs2 = validate_ohlcv(df)
            if not ok2:
                raise ValueError(f"Validation errors after sanitization: {errs2}; adjusted_rows={adjusted}")

        df = add_basic_features(df)
        tr = detect_tr_candidate(df)
        
        # Create summary
        summary = {
            'tr_low': None,
            'tr_high': None,
            'tr_confidence': 0.0,
            'last_event_score': 0.0,
            'risk_on': False,
            'high_volatility': False
        }
        
        if tr is not None:
            df = score_events(df, tr_low=tr.low, tr_high=tr.high)
            df = add_regime_flags(df)
            last = df.iloc[-1]
            summary.update({
                'tr_low': tr.low,
                'tr_high': tr.high,
                'tr_confidence': tr.confidence,
                'last_event_score': float(last.get("event_score", 0.0)),
                'risk_on': bool(last.get("risk_on", False)),
                'high_volatility': bool(last.get("high_volatility", False)),
            })
        else:
            df = add_regime_flags(df)
        
        if df.empty:
            return {
                "symbol": symbol,
                "error": "No data after analysis",
                "has_data": False
            }
        
        # Generate recommendations
        recommendations = generate_recommendations(df, summary, symbol)
        
        # Generate phase history from backend
        phase_history = generate_phase_history(df, summary, symbol)
        
        # Create output directory
        symbol_output_dir = os.path.join(output_dir, symbol)
        os.makedirs(symbol_output_dir, exist_ok=True)
        
        # Save analysis results
        df.to_csv(os.path.join(symbol_output_dir, f"{symbol}_analysis.csv"), index=True)
        
        with open(os.path.join(symbol_output_dir, f"{symbol}_summary.json"), 'w', encoding='utf-8') as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        
        with open(os.path.join(symbol_output_dir, f"{symbol}_recommendations.json"), 'w', encoding='utf-8') as f:
            json.dump(recommendations, f, ensure_ascii=False, indent=2)
        
        # Save phase history
        with open(os.path.join(symbol_output_dir, f"{symbol}_phase_history.json"), 'w', encoding='utf-8') as f:
            json.dump(phase_history, f, ensure_ascii=False, indent=2)
        
        # Return summary for dashboard
        latest = df.iloc[-1]
        return {
            "symbol": symbol,
            "phase": recommendations.get("wyckoff_phase", "Chưa xác định"),
            "last_close": float(latest['close']),
            "event_score": float(latest.get('event_score', 0)),
            "risk_level": recommendations.get("risk_level", "Chưa xác định"),
            "tr_confidence": float(summary.get('tr_confidence', 0)),
            "last_updated": datetime.now().strftime("%Y-%m-%d"),
            "has_data": True,
            "tr_low": float(summary.get('tr_low', 0)),
            "tr_high": float(summary.get('tr_high', 0)),
            "market_regime": recommendations.get("market_regime", {})
        }
        
    except Exception as e:
        return {
            "symbol": symbol,
            "error": str(e),
            "has_data": False
        }


def run_batch_analysis(input_dir: str, output_dir: str, max_workers: int = None) -> Dict[str, Any]:
    """
    Run Wyckoff analysis on all CSV files in input directory.
    
    Args:
        input_dir: Directory containing CSV files
        output_dir: Directory to save analysis results
        max_workers: Maximum number of parallel workers (default: CPU count)
        
    Returns:
        Dictionary with batch analysis results
    """
    # Find all CSV files
    csv_pattern = os.path.join(input_dir, "*_daily_*.csv")
    csv_files = glob.glob(csv_pattern)
    
    if not csv_files:
        raise ValueError(f"No CSV files found in {input_dir}")
    
    print(f"Found {len(csv_files)} CSV files to analyze")
    
    # Prepare arguments for parallel processing
    args_list = []
    symbols = []
    
    for csv_file in csv_files:
        symbol = extract_symbol_from_filename(csv_file)
        symbols.append(symbol)
        args_list.append((csv_file, symbol, output_dir))
    
    # Set up multiprocessing
    if max_workers is None:
        max_workers = min(multiprocessing.cpu_count(), len(csv_files))
    
    print(f"Using {max_workers} parallel workers")
    
    # Run analysis in parallel
    results = []
    failed_symbols = []
    
    with multiprocessing.Pool(max_workers) as pool:
        # Use tqdm for progress bar
        with tqdm(total=len(args_list), desc="Analyzing stocks") as pbar:
            for result in pool.imap(analyze_single_stock, args_list):
                results.append(result)
                if not result.get("has_data", False):
                    failed_symbols.append(result["symbol"])
                pbar.update(1)
    
    # Separate successful and failed results
    successful_results = [r for r in results if r.get("has_data", False)]
    failed_results = [r for r in results if not r.get("has_data", False)]
    
    # Create dashboard data
    dashboard_data = {
        "symbols": successful_results,
        "failed_symbols": failed_results,
        "total_symbols": len(symbols),
        "successful_analysis": len(successful_results),
        "failed_analysis": len(failed_results),
        "generated_at": datetime.now().isoformat(),
        "input_directory": input_dir,
        "output_directory": output_dir
    }
    
    # Save dashboard data
    dashboard_file = os.path.join(output_dir, "dashboard_data.json")
    with open(dashboard_file, 'w', encoding='utf-8') as f:
        json.dump(dashboard_data, f, ensure_ascii=False, indent=2)
    
    # Print summary
    print(f"\nBatch analysis completed!")
    print(f"Total symbols: {len(symbols)}")
    print(f"Successful: {len(successful_results)}")
    print(f"Failed: {len(failed_results)}")
    
    if failed_symbols:
        print(f"Failed symbols: {', '.join(failed_symbols)}")
    
    print(f"Dashboard data saved to: {dashboard_file}")
    
    return dashboard_data


def main():
    """Command line interface for batch analysis."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Run Wyckoff analysis on multiple stocks")
    parser.add_argument("--input-dir", "-i", 
                       default="/Users/macintoshhd/Project/Project/stock_playing/wyckoff_analystis/input",
                       help="Input directory containing CSV files")
    parser.add_argument("--output-dir", "-o",
                       default="/Users/macintoshhd/Project/Project/stock_playing/wyckoff_analystis/output",
                       help="Output directory for analysis results")
    parser.add_argument("--workers", "-w", type=int,
                       help="Number of parallel workers (default: CPU count)")
    
    args = parser.parse_args()
    
    # Validate input directory
    if not os.path.exists(args.input_dir):
        print(f"Error: Input directory {args.input_dir} does not exist")
        return 1
    
    # Create output directory if it doesn't exist
    os.makedirs(args.output_dir, exist_ok=True)
    
    try:
        dashboard_data = run_batch_analysis(args.input_dir, args.output_dir, args.workers)
        return 0
    except Exception as e:
        print(f"Error during batch analysis: {e}")
        return 1


if __name__ == "__main__":
    exit(main())
