from http.server import BaseHTTPRequestHandler
import json
import sys
sys.path.append('/var/task')
from supabase_client import get_supabase_client

supabase = get_supabase_client()

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        """Get dashboard data based on user type"""
        try:
            # Parse query parameters
            from urllib.parse import urlparse, parse_qs
            parsed_url = urlparse(self.path)
            query_params = parse_qs(parsed_url.query)
            
            user_type = query_params.get('type', ['customer'])[0]
            user_id = query_params.get('user_id', [None])[0]
            
            if user_type == 'owner':
                # Get owner dashboard data
                customers_response = supabase.table('users').select('*').order('fullname').execute()
                customers = customers_response.data
                
                vegetables_response = supabase.table('vegetables').select('*').order('name').execute()
                vegetables = vegetables_response.data
                
                bills_response = supabase.table('bills').select('*').execute()
                bills = bills_response.data
                
                total_customers = len(customers)
                total_bills = len(bills)
                total_revenue = sum(bill['total'] for bill in bills)
                
                result = {
                    'success': True,
                    'data': {
                        'customers': customers,
                        'vegetables': vegetables,
                        'total_customers': total_customers,
                        'total_bills': total_bills,
                        'total_revenue': total_revenue
                    }
                }
            
            elif user_type == 'customer' and user_id:
                # Get customer dashboard data
                user_response = supabase.table('users').select('*').eq('id', user_id).execute()
                user = user_response.data[0] if user_response.data else None
                
                if not user:
                    self.send_response(404)
                    self.send_header('Content-type', 'application/json')
                    self.send_header('Access-Control-Allow-Origin', '*')
                    self.end_headers()
                    
                    result = {'success': False, 'error': 'User not found'}
                    self.wfile.write(json.dumps(result).encode())
                    return
                
                # Get user bills
                bills_response = supabase.table('bills').select('*').eq('user_id', user_id).order('date', desc=True).execute()
                bills = bills_response.data
                
                # Get vegetables
                vegetables_response = supabase.table('vegetables').select('*').order('name').execute()
                vegetables = vegetables_response.data
                
                # Process bills
                display_bills = []
                total_amount = 0
                
                for bill in bills:
                    try:
                        items_list = json.loads(bill['items']) if isinstance(bill['items'], str) else bill['items']
                    except:
                        items_list = []
                    
                    display_bills.append({
                        'id': bill['id'],
                        'date': bill['date'],
                        'total': bill['total'],
                        'items': items_list,
                        'bill_file': bill.get('bill_file')
                    })
                    total_amount += bill['total']
                
                result = {
                    'success': True,
                    'data': {
                        'user': user,
                        'vegetables': vegetables,
                        'bills': display_bills,
                        'total_amount': total_amount
                    }
                }
            
            else:
                self.send_response(400)
                self.send_header('Content-type', 'application/json')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                
                result = {'success': False, 'error': 'Invalid request parameters'}
                self.wfile.write(json.dumps(result).encode())
                return
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            
            self.wfile.write(json.dumps(result).encode())
            
        except Exception as e:
            self.send_response(500)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            
            result = {'success': False, 'error': str(e)}
            self.wfile.write(json.dumps(result).encode())
    
    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()