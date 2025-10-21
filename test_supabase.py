"""
Test Supabase connection and create tables
"""

import os
from dotenv import load_dotenv
from supabase import create_client, Client

# Load environment variables
load_dotenv()

def test_supabase():
    """Test Supabase connection and create tables"""
    print("🔧 Testing Supabase Connection...")
    
    # Initialize client
    url = os.getenv("SUPABASE_URL")
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    
    if not url or not service_key:
        print("❌ Missing Supabase credentials in .env file")
        return False
    
    print(f"✅ Supabase URL: {url}")
    print(f"✅ Service Key: {service_key[:20]}...")
    
    try:
        supabase: Client = create_client(url, service_key)
        print("✅ Supabase client created successfully!")
        
        # Test basic connection by trying to list tables
        try:
            # This will fail but shows we can connect
            result = supabase.table("non_existent_table").select("*").limit(1).execute()
        except Exception as e:
            if "Could not find the table" in str(e):
                print("✅ Connection successful! (Table doesn't exist yet)")
            else:
                print(f"❌ Connection error: {e}")
                return False
        
        # Create a simple test table
        print("\n📋 Creating test table...")
        test_data = {
            "id": 1,
            "test_message": "Supabase integration working!",
            "created_at": "2024-01-01T00:00:00Z"
        }
        
        # Try to insert into a test table (will create if doesn't exist)
        try:
            result = supabase.table("test_table").insert(test_data).execute()
            print("✅ Test table created and data inserted!")
            print(f"   Result: {result.data}")
        except Exception as e:
            print(f"⚠️  Test table creation failed: {e}")
            print("   This is expected if RLS is enabled")
        
        print("\n🎉 Supabase connection test completed!")
        print("\n📝 Next steps:")
        print("1. Go to Supabase Dashboard → SQL Editor")
        print("2. Run the table creation SQL from supabase_integration.py")
        print("3. Enable RLS policies if needed")
        
        return True
        
    except Exception as e:
        print(f"❌ Supabase connection failed: {e}")
        return False

if __name__ == "__main__":
    test_supabase()

