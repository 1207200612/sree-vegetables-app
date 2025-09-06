from supabase import create_client, Client

# Supabase configuration (from your project)
SUPABASE_URL = "https://umaaiskokqbtylzthbhu.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InVtYWFpc2tva3FidHlsenRoYmh1Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3NTcwODg5ODksImV4cCI6MjA3MjY2NDk4OX0.LCS7mLd-Hdo6gpgl9YNgye-FyfAhT4V7Rob0aROKTCM"  # anon/public key

# Create Supabase client
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

def get_supabase_client():
    return supabase
