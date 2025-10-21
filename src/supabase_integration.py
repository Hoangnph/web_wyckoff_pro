"""
Supabase integration module for Wyckoff Analysis
Handles database operations for storing and retrieving analysis data
"""

import os
import json
from datetime import datetime
from typing import Dict, List, Optional, Any
from dotenv import load_dotenv
from supabase import create_client, Client

# Load environment variables
load_dotenv()

class SupabaseManager:
    """Manages Supabase database operations for Wyckoff Analysis"""
    
    def __init__(self):
        """Initialize Supabase client"""
        self.url = os.getenv("SUPABASE_URL")
        self.service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        
        if not self.url or not self.service_key:
            raise ValueError("Supabase URL and Service Role Key must be set in .env file")
        
        self.supabase: Client = create_client(self.url, self.service_key)
        
    def test_connection(self) -> bool:
        """Test Supabase connection"""
        try:
            # Try to query a simple table or create a test query
            result = self.supabase.table("_test").select("*").limit(1).execute()
            return True
        except Exception as e:
            print(f"Supabase connection test failed: {e}")
            return False
    
    def create_tables(self) -> bool:
        """Create necessary tables for Wyckoff analysis data"""
        try:
            # Create stocks table
            stocks_table_sql = """
            CREATE TABLE IF NOT EXISTS stocks (
                id SERIAL PRIMARY KEY,
                symbol VARCHAR(10) UNIQUE NOT NULL,
                name VARCHAR(100),
                sector VARCHAR(50),
                created_at TIMESTAMP DEFAULT NOW(),
                updated_at TIMESTAMP DEFAULT NOW()
            );
            """
            
            # Create analysis_results table
            analysis_table_sql = """
            CREATE TABLE IF NOT EXISTS analysis_results (
                id SERIAL PRIMARY KEY,
                symbol VARCHAR(10) NOT NULL,
                analysis_date DATE NOT NULL,
                wyckoff_phase VARCHAR(50),
                event_score DECIMAL(5,2),
                risk_level VARCHAR(20),
                tr_confidence DECIMAL(5,2),
                tr_low DECIMAL(10,2),
                tr_high DECIMAL(10,2),
                last_close DECIMAL(10,2),
                market_regime JSONB,
                recommendations JSONB,
                phase_history JSONB,
                analysis_data JSONB,
                created_at TIMESTAMP DEFAULT NOW(),
                updated_at TIMESTAMP DEFAULT NOW(),
                UNIQUE(symbol, analysis_date)
            );
            """
            
            # Create dashboard_data table
            dashboard_table_sql = """
            CREATE TABLE IF NOT EXISTS dashboard_data (
                id SERIAL PRIMARY KEY,
                data_type VARCHAR(50) NOT NULL,
                data_content JSONB NOT NULL,
                last_updated TIMESTAMP DEFAULT NOW(),
                UNIQUE(data_type)
            );
            """
            
            # Execute table creation (Note: Supabase uses RPC for DDL)
            print("Tables creation would be done via Supabase Dashboard SQL Editor")
            print("Please run the following SQL in Supabase Dashboard:")
            print("\n" + "="*50)
            print(stocks_table_sql)
            print("\n" + "="*50)
            print(analysis_table_sql)
            print("\n" + "="*50)
            print(dashboard_table_sql)
            print("\n" + "="*50)
            
            return True
            
        except Exception as e:
            print(f"Error creating tables: {e}")
            return False
    
    def save_stock_analysis(self, symbol: str, analysis_data: Dict[str, Any]) -> bool:
        """Save stock analysis data to Supabase"""
        try:
            # Prepare data for insertion
            data = {
                "symbol": symbol,
                "analysis_date": datetime.now().date(),
                "wyckoff_phase": analysis_data.get("wyckoff_phase", ""),
                "event_score": analysis_data.get("event_score", 0),
                "risk_level": analysis_data.get("risk_level", ""),
                "tr_confidence": analysis_data.get("tr_confidence", 0),
                "tr_low": analysis_data.get("tr_low", 0),
                "tr_high": analysis_data.get("tr_high", 0),
                "last_close": analysis_data.get("last_close", 0),
                "market_regime": analysis_data.get("market_regime", {}),
                "recommendations": analysis_data.get("recommendations", {}),
                "phase_history": analysis_data.get("phase_history", []),
                "analysis_data": analysis_data.get("analysis_data", [])
            }
            
            # Insert or update analysis result
            result = self.supabase.table("analysis_results").upsert(data).execute()
            
            if result.data:
                print(f"✅ Successfully saved analysis for {symbol}")
                return True
            else:
                print(f"❌ Failed to save analysis for {symbol}")
                return False
                
        except Exception as e:
            print(f"❌ Error saving analysis for {symbol}: {e}")
            return False
    
    def get_stock_analysis(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get latest analysis data for a stock"""
        try:
            result = self.supabase.table("analysis_results")\
                .select("*")\
                .eq("symbol", symbol)\
                .order("analysis_date", desc=True)\
                .limit(1)\
                .execute()
            
            if result.data:
                return result.data[0]
            return None
            
        except Exception as e:
            print(f"❌ Error getting analysis for {symbol}: {e}")
            return None
    
    def get_all_analyses(self) -> List[Dict[str, Any]]:
        """Get all analysis data"""
        try:
            result = self.supabase.table("analysis_results")\
                .select("*")\
                .order("analysis_date", desc=True)\
                .execute()
            
            return result.data if result.data else []
            
        except Exception as e:
            print(f"❌ Error getting all analyses: {e}")
            return []
    
    def save_dashboard_data(self, data: Dict[str, Any]) -> bool:
        """Save dashboard data"""
        try:
            dashboard_data = {
                "data_type": "dashboard",
                "data_content": data,
                "last_updated": datetime.now().isoformat()
            }
            
            result = self.supabase.table("dashboard_data")\
                .upsert(dashboard_data)\
                .execute()
            
            if result.data:
                print("✅ Successfully saved dashboard data")
                return True
            else:
                print("❌ Failed to save dashboard data")
                return False
                
        except Exception as e:
            print(f"❌ Error saving dashboard data: {e}")
            return False
    
    def get_dashboard_data(self) -> Optional[Dict[str, Any]]:
        """Get dashboard data"""
        try:
            result = self.supabase.table("dashboard_data")\
                .select("*")\
                .eq("data_type", "dashboard")\
                .order("last_updated", desc=True)\
                .limit(1)\
                .execute()
            
            if result.data:
                return result.data[0]["data_content"]
            return None
            
        except Exception as e:
            print(f"❌ Error getting dashboard data: {e}")
            return None

def main():
    """Test Supabase integration"""
    print("🔧 Testing Supabase Integration...")
    
    try:
        # Initialize Supabase manager
        db = SupabaseManager()
        
        # Test connection
        print("1. Testing connection...")
        if db.test_connection():
            print("✅ Supabase connection successful!")
        else:
            print("❌ Supabase connection failed!")
            return
        
        # Show table creation SQL
        print("\n2. Creating tables...")
        db.create_tables()
        
        # Test with sample data
        print("\n3. Testing data operations...")
        sample_analysis = {
            "wyckoff_phase": "Accumulation (Tích lũy)",
            "event_score": 0.75,
            "risk_level": "Low",
            "tr_confidence": 0.85,
            "tr_low": 25.50,
            "tr_high": 30.00,
            "last_close": 27.25,
            "market_regime": {"regime": "Risk-On", "volatility": "Normal"},
            "recommendations": {"action": "Buy", "confidence": 0.8},
            "phase_history": [{"phase": "Accumulation", "date": "2024-01-01"}],
            "analysis_data": [{"date": "2024-01-01", "close": 27.25}]
        }
        
        # Test save operation
        if db.save_stock_analysis("TEST", sample_analysis):
            print("✅ Sample data saved successfully!")
            
            # Test retrieve operation
            retrieved = db.get_stock_analysis("TEST")
            if retrieved:
                print("✅ Sample data retrieved successfully!")
                print(f"   Symbol: {retrieved['symbol']}")
                print(f"   Phase: {retrieved['wyckoff_phase']}")
                print(f"   Event Score: {retrieved['event_score']}")
            else:
                print("❌ Failed to retrieve sample data")
        else:
            print("❌ Failed to save sample data")
        
        print("\n🎉 Supabase integration test completed!")
        
    except Exception as e:
        print(f"❌ Integration test failed: {e}")

if __name__ == "__main__":
    main()

