from http.server import BaseHTTPRequestHandler
import json
import sys
sys.path.append('/var/task')
from supabase_client import get_supabase_client
from datetime import datetime

supabase = get_supabase_client()

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        """Get all vegetables"""
        try:
            response = supabase.table('vegetables').select('*').order('name').execute()
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            
            result = {
                'success': True,
                'data': response.data
            }
            self.wfile.write(json.dumps(result).encode())
            
        except Exception as e:
            self.send_response(500)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            
            result = {'success': False, 'error': str(e)}
            self.wfile.write(json.dumps(result).encode())
    
    def do_POST(self):
        """Add or update vegetable"""
        try:
            content_length = int(self.headers.get('Content-Length', 0))
            post_data = self.rfile.read(content_length)
            data = json.loads(post_data.decode('utf-8'))
            
            name = data.get('name', '').strip()
            price = float(data.get('price', 0))
            
            if not name or price < 0:
                self.send_response(400)
                self.send_header('Content-type', 'application/json')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                
                result = {'success': False, 'error': 'Invalid name or price'}
                self.wfile.write(json.dumps(result).encode())
                return
            
            # Check if vegetable exists
            existing = supabase.table('vegetables').select('*').eq('name', name).execute()
            
            if existing.data:
                # Update existing
                response = supabase.table('vegetables').update({
                    'price': price,
                    'updated_at': datetime.utcnow().isoformat()
                }).eq('name', name).execute()
                message = f'Updated {name} price to ₹{price}'
            else:
                # Add new
                response = supabase.table('vegetables').insert({
                    'name': name,
                    'price': price
                }).execute()
                message = f'Added new vegetable: {name} at ₹{price}/kg'
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            
            result = {
                'success': True,
                'message': message,
                'data': response.data
            }
            self.wfile.write(json.dumps(result).encode())
            
        except Exception as e:
            self.send_response(500)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            
            result = {'success': False, 'error': str(e)}
            self.wfile.write(json.dumps(result).encode())
    
    def do_DELETE(self):
        """Delete vegetable"""
        try:
            # Parse URL to get vegetable ID
            path_parts = self.path.split('/')
            if len(path_parts) >= 3:
                veg_id = int(path_parts[-1])
            else:
                raise ValueError("Invalid vegetable ID")
            
            # Get vegetable name first
            veg_response = supabase.table('vegetables').select('name').eq('id', veg_id).execute()
            if not veg_response.data:
                self.send_response(404)
                self.send_header('Content-type', 'application/json')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                
                result = {'success': False, 'error': 'Vegetable not found'}
                self.wfile.write(json.dumps(result).encode())
                return
            
            veg_name = veg_response.data[0]['name']
            
            # Delete vegetable
            supabase.table('vegetables').delete().eq('id', veg_id).execute()
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            
            result = {
                'success': True,
                'message': f'Deleted vegetable: {veg_name}'
            }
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
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()