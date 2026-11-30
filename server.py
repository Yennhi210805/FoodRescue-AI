"""FoodRescue AI - zero-dependency Python / SQLite demo server."""
from __future__ import annotations
import csv
import io
import json
import os
import sqlite3
import threading
import uuid
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
WEB = ROOT / 'web'
DB_PATH = Path(os.environ.get('FOODRESCUE_DB', ROOT / 'data' / 'foodrescue.sqlite3'))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
LOCK = threading.RLock()
UNITS = {'suất', 'phần', 'cái', 'kg', 'hộp', 'chai', 'gói'}

def utcnow():
    return datetime.now(timezone.utc)

def iso(dt):
    return dt.isoformat(timespec='seconds').replace('+00:00','Z')

def connect():
    c = sqlite3.connect(DB_PATH, timeout=15)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    return c

def init_db():
    with LOCK, connect() as con:
        con.executescript('''
        CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, qty REAL NOT NULL CHECK(qty>0), unit TEXT NOT NULL, expiry TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS proposals(id TEXT PRIMARY KEY, item_id INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE, name TEXT NOT NULL, qty REAL NOT NULL, unit TEXT NOT NULL, kind TEXT NOT NULL, explanation TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected')), created_at TEXT NOT NULL, reviewed_at TEXT);
        CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY AUTOINCREMENT, proposal_id TEXT, action TEXT NOT NULL, name TEXT NOT NULL, kind TEXT NOT NULL, time TEXT NOT NULL);
        ''')
        if con.execute('SELECT count(*) FROM items').fetchone()[0] == 0 and con.execute('SELECT count(*) FROM history').fetchone()[0] == 0:
            seed(con)

def seed(con):
    examples = [('Cơm gà',20,'suất',4),('Bánh mì',18,'cái',8),('Salad rau củ',9,'phần',19),('Sữa chua',24,'hộp',55),('Mì xào',8,'suất',-2)]
    now = utcnow()
    con.executemany('INSERT INTO items(name,qty,unit,expiry,created_at) VALUES(?,?,?,?,?)',[(name,qty,unit,iso(now+timedelta(hours=hours)),iso(now)) for name,qty,unit,hours in examples])

def item_status(expiry):
    try:
        hours = (datetime.fromisoformat(expiry.replace('Z','+00:00')) - utcnow()).total_seconds()/3600
    except (ValueError, TypeError):
        return 'unknown'
    return 'expired' if hours < 0 else 'urgent' if hours <= 24 else 'ok'

def state():
    with LOCK, connect() as con:
        items = [dict(r) for r in con.execute('SELECT id,name,qty,unit,expiry FROM items ORDER BY id DESC')]
        proposals = [{**dict(r), 'itemId':r['item_id'], 'created':r['created_at']} for r in con.execute('SELECT * FROM proposals ORDER BY created_at DESC')]
        history = [dict(r) for r in con.execute('SELECT action,name,kind,time FROM history ORDER BY id DESC LIMIT 1000')]
    return {'items':items,'proposals':proposals,'history':history}

def add_item(data):
    name = str(data.get('name','')).strip()
    unit = data.get('unit')
    try:
        qty = float(data.get('qty'))
        exp = datetime.fromisoformat(str(data.get('expiry','')).replace('Z','+00:00'))
    except (ValueError,TypeError,OverflowError) as e:
        raise ValueError('Số lượng hoặc hạn dùng không hợp lệ') from e
    if not 1 <= len(name) <= 70 or not 0 < qty <= 99999 or unit not in UNITS or exp.tzinfo is None:
        raise ValueError('Dữ liệu không hợp lệ. Cần tên, số lượng >0, đơn vị và thời điểm có múi giờ.')
    with LOCK, connect() as con:
        cur=con.execute('INSERT INTO items(name,qty,unit,expiry,created_at) VALUES(?,?,?,?,?)',(name,qty,unit,iso(exp.astimezone(timezone.utc)),iso(utcnow())))
        return cur.lastrowid

def delete_item(item_id):
    with LOCK, connect() as con:
        cur=con.execute('DELETE FROM items WHERE id=?',(item_id,))
        return cur.rowcount>0

def analyze():
    count=0
    with LOCK, connect() as con:
        for r in con.execute('SELECT * FROM items ORDER BY id').fetchall():
            stat=item_status(r['expiry'])
            if stat=='ok': continue
            existing=con.execute("SELECT 1 FROM proposals WHERE item_id=? AND status='pending'",(r['id'],)).fetchone()
            if existing: continue
            kind='Kiểm tra và cách ly' if stat=='expired' else 'Xem xét ưu đãi cuối ngày'
            detail=('Lô đã qua thời điểm khai báo. Không đề xuất bán, tặng hoặc tiêu thụ; cần nhân viên kiểm tra và xử lý theo quy trình an toàn thực phẩm.' if stat=='expired' else 'Lô sắp tới thời điểm cần kiểm tra. Chỉ xem xét ưu đãi nếu nhân viên xác nhận đủ điều kiện an toàn và phân phối.')
            con.execute('INSERT INTO proposals(id,item_id,name,qty,unit,kind,explanation,status,created_at) VALUES(?,?,?,?,?,?,?,?,?)',(uuid.uuid4().hex,r['id'],r['name'],r['qty'],r['unit'],kind,detail,'pending',iso(utcnow())))
            count+=1
    return count

def review(proposal_id,decision):
    if decision not in ('approved','rejected'): raise ValueError('Quyết định không hợp lệ')
    with LOCK, connect() as con:
        row=con.execute('SELECT * FROM proposals WHERE id=?',(proposal_id,)).fetchone()
        if not row: return 'missing'
        if row['status']!='pending': return 'already'
        now=iso(utcnow())
        con.execute('UPDATE proposals SET status=?,reviewed_at=? WHERE id=? AND status=?',(decision,now,proposal_id,'pending'))
        con.execute('INSERT INTO history(proposal_id,action,name,kind,time) VALUES(?,?,?,?,?)',(proposal_id,decision,row['name'],row['kind'],now))
    return 'ok'

def reset():
    with LOCK, connect() as con:
        con.execute('DELETE FROM history')
        con.execute('DELETE FROM proposals')
        con.execute('DELETE FROM items')
        seed(con)

def csv_text(name):
    s=state(); buf=io.StringIO(); w=csv.writer(buf)
    if name=='inventory':
        w.writerow(['Mã lô','Tên','Số lượng','Đơn vị','Hạn dùng','Trạng thái'])
        for r in s['items']: w.writerow([r['id'],r['name'],r['qty'],r['unit'],r['expiry'],item_status(r['expiry'])])
    else:
        w.writerow(['Thời điểm','Hành động','Thực phẩm','Đề xuất'])
        for r in s['history']: w.writerow([r['time'],r['action'],r['name'],r['kind']])
    return '\ufeff'+buf.getvalue()

class Handler(BaseHTTPRequestHandler):
    server_version='FoodRescueDemo/1.0'
    def send_data(self,status,obj):
        data=json.dumps(obj,ensure_ascii=False).encode('utf8')
        self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(data)
    def read_json(self):
        try:
            n=int(self.headers.get('Content-Length','0'))
            if n<=0 or n>16_384: raise ValueError('Dữ liệu gửi lên quá lớn hoặc trống')
            return json.loads(self.rfile.read(n).decode('utf-8'))
        except (UnicodeError,json.JSONDecodeError) as e: raise ValueError('JSON không hợp lệ') from e
    def do_GET(self):
        path=urlsplit(self.path).path
        if path=='/api/health': return self.send_data(200,{'ok':True,'database':'sqlite','mode':'rule-based-demo'})
        if path=='/api/state': return self.send_data(200,state())
        if path in ('/api/export/inventory','/api/export/history'):
            content=csv_text(path.rsplit('/',1)[1]).encode('utf-8');self.send_response(200);self.send_header('Content-Type','text/csv; charset=utf-8');self.send_header('Content-Disposition','attachment; filename="foodrescue-'+path.rsplit('/',1)[1]+'.csv"');self.send_header('Content-Length',str(len(content)));self.end_headers();return self.wfile.write(content)
        if path=='/': path='/index.html'
        if path not in ('/index.html','/app.js','/style.css'):
            return self.send_data(404,{'error':'Không tìm thấy'})
        data=(WEB/path.lstrip('/')).read_bytes()
        mime={'.html':'text/html; charset=utf-8','.css':'text/css; charset=utf-8','.js':'text/javascript; charset=utf-8'}[Path(path).suffix]
        self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
    def do_POST(self):
        path=urlsplit(self.path).path
        try:
            data=self.read_json()
            if path=='/api/items': return self.send_data(201,{'id':add_item(data)})
            if path=='/api/analyze': return self.send_data(200,{'created':analyze()})
            if path=='/api/reset':reset();return self.send_data(200,{'ok':True})
            if path.startswith('/api/proposals/') and path.endswith('/review'):
                pid=path.split('/')[3];r=review(pid,data.get('decision'))
                return self.send_data(200 if r=='ok' else 409 if r=='already' else 404,{'result':r})
            return self.send_data(404,{'error':'Không tìm thấy'})
        except ValueError as e: return self.send_data(400,{'error':str(e)})
        except sqlite3.Error: return self.send_data(500,{'error':'Lỗi truy cập cơ sở dữ liệu'})
    def do_DELETE(self):
        path=urlsplit(self.path).path
        if path.startswith('/api/items/'):
            try: num=int(path.split('/')[3]);return self.send_data(200 if delete_item(num) else 404,{'ok':True})
            except (ValueError,IndexError):return self.send_data(400,{'error':'Mã lô không hợp lệ'})
        return self.send_data(404,{'error':'Không tìm thấy'})

def main():
    init_db()
    port=int(os.environ.get('PORT','8080'))
    httpd=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    print(f'FoodRescue AI đang chạy: http://localhost:{port}',flush=True)
    try:httpd.serve_forever()
    except KeyboardInterrupt: print('\nĐã dừng server')
    finally:httpd.server_close()

if __name__=='__main__':main()
