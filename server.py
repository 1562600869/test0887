#!/usr/bin/env python3
import sqlite3
import json
import os
from http.server import HTTPServer, BaseHTTPRequestHandler
from datetime import datetime, date

DB_PATH = 'equipment_rental.db'

CATEGORIES = ['帐篷', '睡袋', '登山杖', '头灯', '炊具', '背包', '其他']
STATUSES = ['良好', '轻微损耗', '需要维修', '报废']

STATUS_ORDER = {s: i for i, s in enumerate(STATUSES)}

RENTABLE_STATUSES = ['良好', '轻微损耗']


def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS equipment (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            spec TEXT,
            purchase_price INTEGER NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    ''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS rentals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            equipment_id INTEGER NOT NULL,
            renter_name TEXT NOT NULL,
            renter_phone TEXT NOT NULL,
            rental_date TEXT NOT NULL,
            return_date TEXT,
            daily_rate INTEGER NOT NULL,
            status_before TEXT,
            status_after TEXT,
            returned INTEGER DEFAULT 0,
            FOREIGN KEY (equipment_id) REFERENCES equipment (id)
        )
    ''')
    
    conn.commit()
    conn.close()


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def row_to_dict(row):
    return dict(row)


class RequestHandler(BaseHTTPRequestHandler):
    def send_json(self, data, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))
    
    def send_static(self, content, content_type):
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.end_headers()
        self.wfile.write(content.encode('utf-8'))
    
    def get_request_data(self):
        content_length = int(self.headers.get('Content-Length', 0))
        return json.loads(self.rfile.read(content_length).decode('utf-8'))
    
    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
    
    def do_GET(self):
        path = self.path.split('?')[0]
        
        if path == '/':
            with open('index.html', 'r', encoding='utf-8') as f:
                self.send_static(f.read(), 'text/html; charset=utf-8')
            return
        
        if path == '/app.js':
            with open('app.js', 'r', encoding='utf-8') as f:
                self.send_static(f.read(), 'application/javascript; charset=utf-8')
            return
        
        if path == '/style.css':
            with open('style.css', 'r', encoding='utf-8') as f:
                self.send_static(f.read(), 'text/css; charset=utf-8')
            return
        
        if path == '/api/equipment':
            conn = get_db_connection()
            equipments = conn.execute('SELECT * FROM equipment ORDER BY id DESC').fetchall()
            conn.close()
            self.send_json([row_to_dict(e) for e in equipments])
            return
        
        if path.startswith('/api/equipment/'):
            equip_id = int(path.split('/')[-1])
            conn = get_db_connection()
            equip = conn.execute('SELECT * FROM equipment WHERE id = ?', (equip_id,)).fetchone()
            conn.close()
            if equip:
                self.send_json(row_to_dict(equip))
            else:
                self.send_json({'error': '装备不存在'}, 404)
            return
        
        if path.startswith('/api/equipment/') and '/history' in path:
            parts = path.split('/')
            equip_id = int(parts[-2])
            conn = get_db_connection()
            
            rentals = conn.execute('''
                SELECT r.*, e.name as equipment_name
                FROM rentals r
                JOIN equipment e ON r.equipment_id = e.id
                WHERE r.equipment_id = ?
                ORDER BY r.rental_date DESC
            ''', (equip_id,)).fetchall()
            
            total = conn.execute('''
                SELECT 
                    COALESCE(SUM(
                        CASE WHEN return_date IS NOT NULL 
                        THEN (julianday(return_date) - julianday(rental_date)) * daily_rate
                        ELSE 0 END
                    ), 0) as total_income
                FROM rentals
                WHERE equipment_id = ? AND returned = 1
            ''', (equip_id,)).fetchone()
            
            conn.close()
            self.send_json({
                'rentals': [row_to_dict(r) for r in rentals],
                'total_income': total['total_income']
            })
            return
        
        if path == '/api/rentals':
            conn = get_db_connection()
            rentals = conn.execute('''
                SELECT r.*, e.name as equipment_name, e.category, e.status as current_status
                FROM rentals r
                JOIN equipment e ON r.equipment_id = e.id
                ORDER BY r.id DESC
            ''').fetchall()
            conn.close()
            
            today = date.today().isoformat()
            result = []
            for r in rentals:
                rental = row_to_dict(r)
                if not rental['returned'] and rental['return_date'] and rental['return_date'] < today:
                    rental['is_overdue'] = True
                else:
                    rental['is_overdue'] = False
                result.append(rental)
            
            self.send_json(result)
            return
        
        if path == '/api/rentals/active':
            conn = get_db_connection()
            rentals = conn.execute('''
                SELECT r.*, e.name as equipment_name, e.category, e.status as current_status
                FROM rentals r
                JOIN equipment e ON r.equipment_id = e.id
                WHERE r.returned = 0
                ORDER BY r.rental_date DESC
            ''').fetchall()
            conn.close()
            
            today = date.today().isoformat()
            result = []
            for r in rentals:
                rental = row_to_dict(r)
                if rental['return_date'] and rental['return_date'] < today:
                    rental['is_overdue'] = True
                else:
                    rental['is_overdue'] = False
                result.append(rental)
            
            self.send_json(result)
            return
        
        self.send_json({'error': 'Not found'}, 404)
    
    def do_POST(self):
        path = self.path
        
        if path == '/api/equipment':
            data = self.get_request_data()
            
            if data.get('category') not in CATEGORIES:
                self.send_json({'error': f'类别无效，允许值: {", ".join(CATEGORIES)}'}, 400)
                return
            if data.get('status') not in STATUSES:
                self.send_json({'error': f'状态无效，允许值: {", ".join(STATUSES)}'}, 400)
                return
            
            conn = get_db_connection()
            cursor = conn.execute('''
                INSERT INTO equipment (name, category, spec, purchase_price, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                data['name'],
                data['category'],
                data.get('spec', ''),
                data['purchase_price'],
                data['status'],
                datetime.now().isoformat()
            ))
            conn.commit()
            equip_id = cursor.lastrowid
            equip = conn.execute('SELECT * FROM equipment WHERE id = ?', (equip_id,)).fetchone()
            conn.close()
            self.send_json(row_to_dict(equip), 201)
            return
        
        if path == '/api/rentals':
            data = self.get_request_data()
            conn = get_db_connection()
            
            equip = conn.execute('SELECT * FROM equipment WHERE id = ?', (data['equipment_id'],)).fetchone()
            if not equip:
                conn.close()
                self.send_json({'error': '装备不存在'}, 404)
                return
            
            if equip['status'] not in RENTABLE_STATUSES:
                conn.close()
                self.send_json({'error': f'装备当前状态为「{equip["status"]}」，仅「良好」或「轻微损耗」状态的装备可租借'}, 400)
                return
            
            active = conn.execute('''
                SELECT COUNT(*) as cnt FROM rentals 
                WHERE equipment_id = ? AND returned = 0
            ''', (data['equipment_id'],)).fetchone()
            if active['cnt'] > 0:
                conn.close()
                self.send_json({'error': '该装备正在租借中'}, 400)
                return
            
            cursor = conn.execute('''
                INSERT INTO rentals (equipment_id, renter_name, renter_phone, rental_date, return_date, daily_rate, status_before)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                data['equipment_id'],
                data['renter_name'],
                data['renter_phone'],
                data['rental_date'],
                data.get('return_date'),
                data['daily_rate'],
                equip['status']
            ))
            conn.commit()
            rental_id = cursor.lastrowid
            rental = conn.execute('SELECT * FROM rentals WHERE id = ?', (rental_id,)).fetchone()
            conn.close()
            self.send_json(row_to_dict(rental), 201)
            return
        
        self.send_json({'error': 'Not found'}, 404)
    
    def do_PUT(self):
        path = self.path
        
        if path.startswith('/api/equipment/'):
            equip_id = int(path.split('/')[-1])
            data = self.get_request_data()
            
            if data.get('category') not in CATEGORIES:
                self.send_json({'error': f'类别无效，允许值: {", ".join(CATEGORIES)}'}, 400)
                return
            if data.get('status') not in STATUSES:
                self.send_json({'error': f'状态无效，允许值: {", ".join(STATUSES)}'}, 400)
                return
            
            conn = get_db_connection()
            
            conn.execute('''
                UPDATE equipment 
                SET name = ?, category = ?, spec = ?, purchase_price = ?, status = ?
                WHERE id = ?
            ''', (
                data['name'],
                data['category'],
                data.get('spec', ''),
                data['purchase_price'],
                data['status'],
                equip_id
            ))
            conn.commit()
            equip = conn.execute('SELECT * FROM equipment WHERE id = ?', (equip_id,)).fetchone()
            conn.close()
            self.send_json(row_to_dict(equip))
            return
        
        if path.startswith('/api/rentals/') and '/return' in path:
            parts = path.split('/')
            rental_id = int(parts[-2])
            data = self.get_request_data()
            
            conn = get_db_connection()
            rental = conn.execute('SELECT * FROM rentals WHERE id = ?', (rental_id,)).fetchone()
            if not rental:
                conn.close()
                self.send_json({'error': '租借记录不存在'}, 404)
                return
            
            if rental['returned']:
                conn.close()
                self.send_json({'error': '该租借已归还'}, 400)
                return
            
            status_after = data['status_after']
            if status_after not in STATUSES:
                conn.close()
                self.send_json({'error': f'归还状态无效，允许值: {", ".join(STATUSES)}'}, 400)
                return
            
            actual_return_date = data.get('return_date', date.today().isoformat())
            
            conn.execute('''
                UPDATE rentals 
                SET returned = 1, status_after = ?, return_date = ?
                WHERE id = ?
            ''', (status_after, actual_return_date, rental_id))
            
            status_before = rental['status_before']
            if STATUS_ORDER.get(status_after, 999) > STATUS_ORDER.get(status_before, -1):
                conn.execute('''
                    UPDATE equipment SET status = ? WHERE id = ?
                ''', (status_after, rental['equipment_id']))
            
            conn.commit()
            rental = conn.execute('SELECT * FROM rentals WHERE id = ?', (rental_id,)).fetchone()
            conn.close()
            self.send_json(row_to_dict(rental))
            return
        
        self.send_json({'error': 'Not found'}, 404)
    
    def do_DELETE(self):
        path = self.path
        
        if path.startswith('/api/equipment/'):
            equip_id = int(path.split('/')[-1])
            conn = get_db_connection()
            
            active = conn.execute('''
                SELECT COUNT(*) as cnt FROM rentals 
                WHERE equipment_id = ? AND returned = 0
            ''', (equip_id,)).fetchone()
            if active['cnt'] > 0:
                conn.close()
                self.send_json({'error': '该装备正在租借中，无法删除'}, 400)
                return
            
            conn.execute('DELETE FROM equipment WHERE id = ?', (equip_id,))
            conn.commit()
            conn.close()
            self.send_json({'success': True})
            return
        
        self.send_json({'error': 'Not found'}, 404)
    
    def log_message(self, format, *args):
        pass


if __name__ == '__main__':
    init_db()
    server = HTTPServer(('localhost', 3300), RequestHandler)
    print('服务器运行在 http://localhost:3300')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\n服务器已停止')
        server.server_close()
