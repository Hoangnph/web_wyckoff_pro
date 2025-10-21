#!/usr/bin/env python3
"""
Inspect Supabase Data
====================

Script to inspect and analyze data currently stored in Supabase.
This will help us understand:
1. What symbols are available
2. Date ranges for each symbol
3. Data quality (precision, completeness)
4. Schema validation
"""

import os
import sys
from datetime import datetime, timedelta
from dotenv import load_dotenv
from supabase import create_client, Client
import pandas as pd
from typing import Dict, List, Any

# Load environment
env_path = "supabase/supabase.env"
load_dotenv(env_path)

def init_supabase_client() -> Client:
    """Initialize Supabase client"""
    url = os.getenv('SUPABASE_URL')
    key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')  # Use service role for full access
    
    if not url or not key:
        raise ValueError(f"Missing Supabase credentials in {env_path}")
    
    return create_client(url, key)

def inspect_database_schema(client: Client):
    """Inspect database schema and tables"""
    print("\n" + "="*80)
    print("DATABASE SCHEMA INSPECTION")
    print("="*80)
    
    # Try to get table info by querying
    tables_to_check = ['stock_data', 'vn100_symbols', 'vnindex_data', 'data_sources']
    
    for table in tables_to_check:
        try:
            result = client.table(table).select('*').limit(1).execute()
            print(f"\n✅ Table '{table}' exists")
            if result.data:
                print(f"   Sample columns: {list(result.data[0].keys())}")
        except Exception as e:
            print(f"\n❌ Table '{table}' error: {e}")

def inspect_stock_data_summary(client: Client):
    """Get summary statistics for stock_data table"""
    print("\n" + "="*80)
    print("STOCK DATA SUMMARY")
    print("="*80)
    
    try:
        # Get all unique symbols
        result = client.table('stock_data').select('symbol').execute()
        
        if not result.data:
            print("\n❌ No data found in stock_data table")
            return
        
        # Extract unique symbols
        symbols = sorted(list(set([row['symbol'] for row in result.data])))
        print(f"\n📊 Total symbols: {len(symbols)}")
        print(f"   Symbols: {', '.join(symbols[:20])}")
        if len(symbols) > 20:
            print(f"   ... and {len(symbols) - 20} more")
        
        return symbols
        
    except Exception as e:
        print(f"\n❌ Error getting stock data summary: {e}")
        return []

def inspect_symbol_details(client: Client, symbol: str):
    """Get detailed info for a specific symbol"""
    print(f"\n{'─'*80}")
    print(f"Symbol: {symbol}")
    print(f"{'─'*80}")
    
    try:
        # Get all data for this symbol
        result = client.table('stock_data')\
            .select('*')\
            .eq('symbol', symbol)\
            .order('date', desc=False)\
            .execute()
        
        if not result.data:
            print(f"   ❌ No data found")
            return None
        
        df = pd.DataFrame(result.data)
        
        # Basic stats
        print(f"   📈 Total records: {len(df)}")
        print(f"   📅 Date range: {df['date'].min()} to {df['date'].max()}")
        
        # Check for missing dates
        df['date'] = pd.to_datetime(df['date'])
        date_range = pd.date_range(df['date'].min(), df['date'].max(), freq='D')
        business_days = date_range[date_range.dayofweek < 5]  # Mon-Fri
        actual_dates = set(df['date'].dt.date)
        expected_dates = set(business_days.date)
        missing_dates = expected_dates - actual_dates
        
        if missing_dates:
            print(f"   ⚠️  Missing dates: {len(missing_dates)} business days")
            # Show first 5 missing dates
            missing_sorted = sorted(list(missing_dates))[:5]
            print(f"      Examples: {', '.join(str(d) for d in missing_sorted)}")
        else:
            print(f"   ✅ No missing business days")
        
        # Check data precision
        sample_row = df.iloc[-1]  # Most recent row
        print(f"\n   📊 Most recent data ({sample_row['date'].strftime('%Y-%m-%d')}):")
        print(f"      Open:   {sample_row['open']}")
        print(f"      High:   {sample_row['high']}")
        print(f"      Low:    {sample_row['low']}")
        print(f"      Close:  {sample_row['close']}")
        print(f"      Volume: {sample_row['volume']:,}")
        
        # Check precision (decimal places)
        close_str = str(sample_row['close'])
        if '.' in close_str:
            decimal_places = len(close_str.split('.')[1])
            print(f"\n   🔍 Price precision: {decimal_places} decimal places")
            if decimal_places < 2:
                print(f"      ⚠️  WARNING: Low precision! Should be at least 2 decimal places")
        
        # Check for data quality issues
        issues = []
        
        # High >= Low
        if (df['high'] < df['low']).any():
            issues.append("High < Low in some rows")
        
        # Close in range [Low, High]
        if ((df['close'] < df['low']) | (df['close'] > df['high'])).any():
            issues.append("Close outside [Low, High] range")
        
        # Open in range [Low, High]
        if ((df['open'] < df['low']) | (df['open'] > df['high'])).any():
            issues.append("Open outside [Low, High] range")
        
        # Non-negative values
        if (df[['open', 'high', 'low', 'close']].min().min() <= 0):
            issues.append("Negative or zero prices detected")
        
        # Volume >= 0
        if (df['volume'] < 0).any():
            issues.append("Negative volume detected")
        
        if issues:
            print(f"\n   ❌ Data quality issues:")
            for issue in issues:
                print(f"      - {issue}")
        else:
            print(f"\n   ✅ No data quality issues detected")
        
        return df
        
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return None

def check_data_continuity(client: Client, symbols: List[str], sample_size: int = 5):
    """Check data continuity for sample symbols"""
    print("\n" + "="*80)
    print(f"DATA CONTINUITY CHECK (Sample: {min(sample_size, len(symbols))} symbols)")
    print("="*80)
    
    for symbol in symbols[:sample_size]:
        inspect_symbol_details(client, symbol)

def compare_with_csv(client: Client, symbol: str, csv_path: str):
    """Compare Supabase data with CSV file for validation"""
    print("\n" + "="*80)
    print(f"COMPARING {symbol}: Supabase vs CSV")
    print("="*80)
    
    try:
        # Load from Supabase
        result = client.table('stock_data')\
            .select('date,open,high,low,close,volume')\
            .eq('symbol', symbol)\
            .order('date', desc=False)\
            .execute()
        
        if not result.data:
            print(f"❌ No data in Supabase for {symbol}")
            return
        
        supabase_df = pd.DataFrame(result.data)
        supabase_df['date'] = pd.to_datetime(supabase_df['date'])
        supabase_df = supabase_df.set_index('date')
        
        # Load from CSV
        if not os.path.exists(csv_path):
            print(f"❌ CSV file not found: {csv_path}")
            return
        
        csv_df = pd.read_csv(csv_path, index_col=0, parse_dates=True)
        
        print(f"\n📊 Data comparison:")
        print(f"   Supabase rows: {len(supabase_df)}")
        print(f"   CSV rows: {len(csv_df)}")
        
        # Find common date range
        common_start = max(supabase_df.index.min(), csv_df.index.min())
        common_end = min(supabase_df.index.max(), csv_df.index.max())
        
        supabase_common = supabase_df.loc[common_start:common_end]
        csv_common = csv_df.loc[common_start:common_end]
        
        print(f"\n   Common date range: {common_start.date()} to {common_end.date()}")
        print(f"   Supabase (common): {len(supabase_common)} rows")
        print(f"   CSV (common): {len(csv_common)} rows")
        
        # Compare close prices
        if len(supabase_common) > 0 and len(csv_common) > 0:
            # Merge on date
            merged = pd.merge(
                supabase_common[['close']], 
                csv_common[['close']], 
                left_index=True, 
                right_index=True, 
                suffixes=('_supabase', '_csv'),
                how='inner'
            )
            
            if len(merged) > 0:
                # Calculate differences
                merged['diff'] = merged['close_supabase'] - merged['close_csv']
                merged['diff_pct'] = (merged['diff'] / merged['close_csv'] * 100)
                
                print(f"\n   📊 Price comparison (close):")
                print(f"      Matching dates: {len(merged)}")
                print(f"      Max difference: {merged['diff'].abs().max():.6f}")
                print(f"      Mean difference: {merged['diff'].mean():.6f}")
                print(f"      Max % difference: {merged['diff_pct'].abs().max():.4f}%")
                
                # Check if differences are significant
                if merged['diff'].abs().max() > 0.01:
                    print(f"\n   ⚠️  WARNING: Significant price differences detected!")
                    print(f"      Top 5 differences:")
                    top_diff = merged.nlargest(5, 'diff')
                    for date, row in top_diff.iterrows():
                        print(f"      {date.date()}: Supabase={row['close_supabase']:.2f}, CSV={row['close_csv']:.2f}, Diff={row['diff']:.4f}")
                else:
                    print(f"\n   ✅ Price data matches within tolerance")
            else:
                print(f"\n   ❌ No overlapping dates found")
        
    except Exception as e:
        print(f"❌ Error comparing data: {e}")
        import traceback
        traceback.print_exc()

def main():
    """Main inspection routine"""
    print("\n" + "="*80)
    print("SUPABASE DATA INSPECTION")
    print("="*80)
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    try:
        # Initialize client
        client = init_supabase_client()
        print("\n✅ Supabase client initialized")
        
        # 1. Inspect schema
        inspect_database_schema(client)
        
        # 2. Get stock data summary
        symbols = inspect_stock_data_summary(client)
        
        if not symbols:
            print("\n❌ No symbols found. Exiting.")
            return
        
        # 3. Check data continuity for sample symbols
        check_data_continuity(client, symbols, sample_size=5)
        
        # 4. Compare with CSV if available
        print("\n" + "="*80)
        print("CSV COMPARISON (Optional)")
        print("="*80)
        
        # Check if we have CSV files to compare
        input_dir = "input"
        if os.path.exists(input_dir):
            csv_files = [f for f in os.listdir(input_dir) if f.endswith('.csv')]
            if csv_files:
                # Pick first symbol that exists in both
                for symbol in symbols[:5]:
                    csv_file = f"{symbol}_2010_2025.csv"
                    csv_path = os.path.join(input_dir, csv_file)
                    if os.path.exists(csv_path):
                        compare_with_csv(client, symbol, csv_path)
                        break  # Just compare one for now
        
        print("\n" + "="*80)
        print("INSPECTION COMPLETE")
        print("="*80)
        
    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()

