from http.server import BaseHTTPRequestHandler
import json
import os
from urllib.parse import parse_qs
from werkzeug.security import generate_password_hash, check_password_hash
import sys
sys.path.append('/var/task')
from supabase_client import get_supabase_client

supabase = get_supabase_client()

class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            content_length = int(self.headers.get('Content-Length', 0))
            post_data = self.rfile.read(content_length)
            data = json.loads(post_data.decode('utf-8'))
            
            action = data.get('action')
            
            if action == 'login':
                username = data.get('username')
                password = data.get('password')
                user_type = data.get('user_type', 'customer')  # customer or owner
                
                if user_type == 'owner':
                    response = supabase.table('owners').select('*').eq('username', username).execute()
                    user = response.data[0] if response.data else None
                else:
                    response = supabase.table('users').select('*').eq('username', username).execute()
                    user = response.data[0] if response.data else None
                
                if user and check_password_hash(user['password'], password):
                    self.send_response(200)
                    self.send_header('Content-type', 'application/json')
                    self.send_header('Access-Control-Allow-Origin', '*')
                    self.end_headers()
                    
                    result = {
                        'success': True,
                        'user': user,
                        'user_type': user_type,
                        'message': f'Welcome back, {user.get("fullname", user.get("username", ""))}'
                    }
                    self.wfile.write(json.dumps(result).encode())
                else:
                    self.send_response(401)
                    self.send_header('Content-type', 'application/json')
                    self.send_header('Access-Control-Allow-Origin', '*')
                    self.end_headers()
                    
                    result = {'success': False, 'error': 'Invalid credentials'}
                    self.wfile.write(json.dumps(result).encode())
            
            elif action == 'register':
                fullname = data.get('fullname')
                phone = data.get('phone')
                address = data.get('address')
                username = data.get('username')
                password = data.get('password')
                
                if not all([fullname, phone, address, username, password]):
                    self.send_response(400)
                    self.send_header('Content-type', 'application/json')
                    self.send_header('Access-Control-Allow-Origin', '*')
                    self.end_headers()
                    
                    result = {'success': False, 'error': 'All fields are required'}
                    self.wfile.write(json.dumps(result).encode())
                    return
                
                # Check if username exists
                user_check = supabase.table('users').select('*').eq('username', username).execute()
                if user_check.data:
                    self.send_response(400)
                    self.send_header('Content-type', 'application/json')
                    self.send_header('Access-Control-Allow-Origin', '*')
                    self.end_headers()
                    
                    result = {'success': False, 'error': 'Username already exists'}
                    self.wfile.write(json.dumps(result).encode())
                    return
                
                # Check if phone exists
                phone_check = supabase.table('users').select('*').eq('phone', phone).execute()
                if phone_check.data:
                    self.send_response(400)
                    self.send_header('Content-type', 'application/json')
                    self.send_header('Access-Control-Allow-Origin', '*')
                    self.end_headers()
                    
                    result = {'success': False, 'error': 'Phone number already registered'}
                    self.wfile.write(json.dumps(result).encode())
                    return
                
                # Create user
                hashed_pw = generate_password_hash(password)
                response = supabase.table('users').insert({
                    'fullname': fullname,
                    'phone': phone,
                    'address': address,
                    'username': username,
                    'password': hashed_pw
                }).execute()
                
                if response.data:
                    self.send_response(201)
                    self.send_header('Content-type', 'application/json')
                    self.send_header('Access-Control-Allow-Origin', '*')
                    self.end_headers()
                    
                    result = {
                        'success': True,
                        'message': 'Account created successfully',
                        'user': response.data[0]
                    }
                    self.wfile.write(json.dumps(result).encode())
                else:
                    self.send_response(500)
                    self.send_header('Content-type', 'application/json')
                    self.send_header('Access-Control-Allow-Origin', '*')
                    self.end_headers()
                    
                    result = {'success': False, 'error': 'Error creating account'}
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
        self.send_header('Access-Control-Allow-Methods', 'POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()