"""
Integrate existing Wyckoff analysis data with Supabase
"""

import os
import json
import glob
from datetime import datetime
from dotenv import load_dotenv
from supabase import create_client, Client

# Load environment variables
load_dotenv()

class WyckoffSupabaseSync:
    """Sync Wyckoff analysis data with Supabase"""
    
    def __init__(self):
        """Initialize Supabase client"""
        self.url = os.getenv("SUPABASE_URL")
        self.service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        
        if not self.url or not self.service_key:
            raise ValueError("Supabase credentials not found in .env file")
        
        self.supabase: Client = create_client(self.url, self.service_key)
    
    def load_existing_data(self, symbol: str) -> dict:
        """Load existing analysis data for a symbol"""
        try:
            # Load analysis data
            analysis_file = f"output/{symbol}/{symbol}_analysis.csv"
            summary_file = f"output/{symbol}/{symbol}_summary.json"
            recommendations_file = f"output/{symbol}/{symbol}_recommendations.json"
            phase_history_file = f"output/{symbol}/{symbol}_phase_history.json"
            
            data = {}
            
            # Load summary
            if os.path.exists(summary_file):
                with open(summary_file, 'r', encoding='utf-8') as f:
                    data['summary'] = json.load(f)
            
            # Load recommendations
            if os.path.exists(recommendations_file):
                with open(recommendations_file, 'r', encoding='utf-8') as f:
                    data['recommendations'] = json.load(f)
            
            # Load phase history
            if os.path.exists(phase_history_file):
                with open(phase_history_file, 'r', encoding='utf-8') as f:
                    data['phase_history'] = json.load(f)
            
            return data
            
        except Exception as e:
            print(f"❌ Error loading data for {symbol}: {e}")
            return {}
    
    def sync_symbol_to_supabase(self, symbol: str) -> bool:
        """Sync a single symbol's data to Supabase"""
        try:
            print(f"📊 Syncing {symbol}...")
            
            # Load existing data
            data = self.load_existing_data(symbol)
            
            if not data:
                print(f"⚠️  No data found for {symbol}")
                return False
            
            # Prepare data for Supabase
            summary = data.get('summary', {})
            recommendations = data.get('recommendations', {})
            phase_history = data.get('phase_history', [])
            
            # Extract key information
            supabase_data = {
                "symbol": symbol,
                "analysis_date": datetime.now().date().isoformat(),
                "wyckoff_phase": recommendations.get("wyckoff_phase", "Unknown"),
                "event_score": float(summary.get("avg_event_score", 0)),
                "risk_level": recommendations.get("risk_level", "Unknown"),
                "tr_confidence": float(summary.get("tr_confidence", 0)),
                "tr_low": float(summary.get("tr_low", 0)),
                "tr_high": float(summary.get("tr_high", 0)),
                "last_close": float(summary.get("last_close", 0)),
                "market_regime": recommendations.get("market_regime", {}),
                "recommendations": recommendations,
                "phase_history": phase_history,
                "analysis_data": summary
            }
            
            # Insert into Supabase
            result = self.supabase.table("analysis_results").upsert(supabase_data).execute()
            
            if result.data:
                print(f"✅ {symbol} synced successfully!")
                return True
            else:
                print(f"❌ Failed to sync {symbol}")
                return False
                
        except Exception as e:
            print(f"❌ Error syncing {symbol}: {e}")
            return False
    
    def sync_all_symbols(self) -> dict:
        """Sync all available symbols to Supabase"""
        print("🚀 Starting bulk sync to Supabase...")
        
        # Get all symbols from output directory
        output_dirs = glob.glob("output/*/")
        symbols = [os.path.basename(d.rstrip('/')) for d in output_dirs]
        
        print(f"📋 Found {len(symbols)} symbols to sync")
        
        results = {
            "success": [],
            "failed": [],
            "total": len(symbols)
        }
        
        for symbol in symbols:
            if self.sync_symbol_to_supabase(symbol):
                results["success"].append(symbol)
            else:
                results["failed"].append(symbol)
        
        print(f"\n📊 Sync Results:")
        print(f"   ✅ Success: {len(results['success'])}")
        print(f"   ❌ Failed: {len(results['failed'])}")
        print(f"   📈 Total: {results['total']}")
        
        if results["failed"]:
            print(f"\n⚠️  Failed symbols: {', '.join(results['failed'])}")
        
        return results
    
    def sync_dashboard_data(self) -> bool:
        """Sync dashboard data to Supabase"""
        try:
            print("📊 Syncing dashboard data...")
            
            # Load dashboard data
            dashboard_file = "output/dashboard_data.json"
            if not os.path.exists(dashboard_file):
                print("❌ Dashboard data file not found")
                return False
            
            with open(dashboard_file, 'r', encoding='utf-8') as f:
                dashboard_data = json.load(f)
            
            # Prepare for Supabase
            supabase_data = {
                "data_type": "dashboard",
                "data_content": dashboard_data,
                "last_updated": datetime.now().isoformat()
            }
            
            # Insert into Supabase
            result = self.supabase.table("dashboard_data").upsert(supabase_data).execute()
            
            if result.data:
                print("✅ Dashboard data synced successfully!")
                return True
            else:
                print("❌ Failed to sync dashboard data")
                return False
                
        except Exception as e:
            print(f"❌ Error syncing dashboard data: {e}")
            return False

def main():
    """Main sync function"""
    print("🔄 Wyckoff Analysis → Supabase Sync")
    print("=" * 50)
    
    try:
        # Initialize sync manager
        sync = WyckoffSupabaseSync()
        
        # Sync all symbols
        symbol_results = sync.sync_all_symbols()
        
        # Sync dashboard data
        dashboard_success = sync.sync_dashboard_data()
        
        print("\n🎉 Sync completed!")
        print(f"   Symbols synced: {len(symbol_results['success'])}/{symbol_results['total']}")
        print(f"   Dashboard synced: {'✅' if dashboard_success else '❌'}")
        
    except Exception as e:
        print(f"❌ Sync failed: {e}")

if __name__ == "__main__":
    main()

