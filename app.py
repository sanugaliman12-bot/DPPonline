from flask import Flask, request, jsonify, session
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3, json, os, random, string
from datetime import datetime

app = Flask(__name__)
app.secret_key = "dpp_secret_key_123"
ADMIN_EMAIL = "pukepaththu@gmail.com"

def init_db():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT,
        role TEXT,
        coupon TEXT,
        phone TEXT,
        email TEXT,
        address TEXT
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS dpp_data (
        section TEXT PRIMARY KEY,
        data TEXT
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS coupons (
        code TEXT PRIMARY KEY,
        discount INTEGER,
        username TEXT,
        used INTEGER DEFAULT 0
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS sales (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        year INTEGER,
        month TEXT,
        month_num INTEGER,
        amount REAL,
        items INTEGER,
        item_details TEXT
    )""")

    for col in ["coupon", "phone", "email", "address"]:
        try:
            c.execute(f"ALTER TABLE users ADD COLUMN {col} TEXT")
        except sqlite3.OperationalError:
            pass
    for col, coltype in [("year","INTEGER"), ("month","TEXT"), ("month_num","INTEGER"),
                         ("amount","REAL"), ("items","INTEGER"), ("item_details","TEXT")]:
        try:
            c.execute(f"ALTER TABLE sales ADD COLUMN {col} {coltype}")
        except sqlite3.OperationalError:
            pass

    if not c.execute("SELECT * FROM users").fetchall():
        admins = [
            ("Daniyal",  "Daniyal@2026"),
            ("Sachindu", "Sachindu@2026"),
            ("Sanuga",   "Sanuga@2026"),
            ("Chanula",  "Chanula@2026")
        ]
        staffs = [
            ("Tileesha", "Tileesha@2026"),
            ("Sadewa",   "Sadewa@2026"),
        ]
        for u, p in admins:
            c.execute("INSERT INTO users (username, password, role) VALUES (?,?,?)",
                      (u, generate_password_hash(p), "admin"))
        for u, p in staffs:
            c.execute("INSERT INTO users (username, password, role) VALUES (?,?,?)",
                      (u, generate_password_hash(p), "staff"))

    if os.path.exists("DataBase(DPP).json"):
        with open("DataBase(DPP).json", "r", encoding="utf-8") as f:
            db = json.load(f)
        for k, v in db.items():
            c.execute("INSERT OR IGNORE INTO dpp_data (section, data) VALUES (?,?)",
                      (k, json.dumps(v)))

    if not c.execute("SELECT * FROM sales WHERE year=2026 AND month_num IS NOT NULL").fetchall():
        months = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
        for idx, m in enumerate(months, start=1):
            if idx == 1:
                amt, items, det = 0.0, 0, "{}"
            else:
                items = random.randint(5, 120)
                amt = round(random.uniform(50000, 950000), 2)
                det = json.dumps({"monthly_random": items})
            c.execute("INSERT INTO sales (year, month, month_num, amount, items, item_details) VALUES (?,?,?,?,?,?)",
                      (2026, m, idx, amt, items, det))

    conn.commit()
    conn.close()

def export_db_to_json():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("SELECT section, data FROM dpp_data")
    rows = c.fetchall()
    conn.close()
    out = {r[0]: json.loads(r[1]) for r in rows}
    with open("DataBase(DPP).json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)

@app.route("/")
def index():
    with open("main.html", "r", encoding="utf-8") as f:
        return f.read()

@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json()
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("SELECT id, username, password, role, coupon, phone, email, address FROM users WHERE username=?", (data["username"],))
    user = c.fetchone()
    conn.close()
    if user and check_password_hash(user[2], data["password"]):
        session["user_id"] = user[0]
        session["role"] = user[3]
        return jsonify({
            "ok": True, "role": user[3], "username": user[1],
            "coupon": user[4], "phone": user[5] or "", "email": user[6] or "", "address": user[7] or ""
        })
    return jsonify({"error": "Invalid login"}), 401

@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json()
    code = "DPP15-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=5))
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    try:
        c.execute("INSERT INTO users (username, password, role, coupon) VALUES (?,?,?,?)",
                  (data["username"], generate_password_hash(data["password"]), "customer", code))
        c.execute("INSERT INTO coupons (code, discount, username) VALUES (?,?,?)",
                  (code, 15, data["username"]))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"error": "Username exists"}), 400
    conn.close()
    return jsonify({"ok": True, "coupon": code})

@app.route("/api/profile", methods=["POST"])
def update_profile():
    if "user_id" not in session:
        return jsonify({"error": "Login required"}), 401
    data = request.get_json()
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("UPDATE users SET phone=?, email=?, address=? WHERE id=?",
              (data.get("phone",""), data.get("email",""), data.get("address",""), session["user_id"]))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})

@app.route("/api/db")
def get_db():
    if "user_id" not in session:
        return jsonify({"error": "Login required"}), 401
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("SELECT section, data FROM dpp_data")
    rows = c.fetchall()
    conn.close()
    return jsonify({r[0]: json.loads(r[1]) for r in rows})

@app.route("/api/db/<section>", methods=["PUT"])
def update_db(section):
    if session.get("role") != "admin":
        return jsonify({"error": "Admin only"}), 403
    data = request.get_json()
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO dpp_data (section, data) VALUES (?,?)",
              (section, json.dumps(data)))
    conn.commit()
    conn.close()
    export_db_to_json()
    return jsonify({"ok": True})

@app.route("/api/me")
def me():
    if "user_id" not in session:
        return jsonify({"error": "Not logged in"}), 401
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("SELECT username, role, coupon, phone, email, address FROM users WHERE id=?", (session["user_id"],))
    row = c.fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "User not found"}), 404
    return jsonify({"id": session["user_id"], "username": row[0], "role": row[1],
                    "coupon": row[2], "phone": row[3] or "", "email": row[4] or "", "address": row[5] or ""})

@app.route("/api/change-password", methods=["POST"])
def change_password():
    if "user_id" not in session:
        return jsonify({"error": "Login required"}), 401
    data = request.get_json()
    cur = (data.get("current_password") or "").strip()
    new = (data.get("new_password") or "").strip()
    if len(new) < 6:
        return jsonify({"error": "New password must be >=6 chars"}), 400
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("SELECT password FROM users WHERE id=?", (session["user_id"],))
    row = c.fetchone()
    if not row or not check_password_hash(row[0], cur):
        conn.close()
        return jsonify({"error": "Current password incorrect"}), 401
    c.execute("UPDATE users SET password=? WHERE id=?",
              (generate_password_hash(new), session["user_id"]))
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "message": "Password reset successfully"})

@app.route("/api/coupon/check", methods=["POST"])
def check_coupon():
    data = request.get_json()
    code = (data.get("code") or "").strip().upper()
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("SELECT discount, used FROM coupons WHERE code=?", (code,))
    row = c.fetchone()
    conn.close()
    if not row or row[1]:
        return jsonify({"error": "Invalid or used coupon"}), 400
    return jsonify({"ok": True, "discount": row[0]})

@app.route("/api/coupon/create", methods=["POST"])
def create_coupon():
    if session.get("role") != "admin":
        return jsonify({"error": "Admin only"}), 403
    data = request.get_json()
    code = (data.get("code") or "").strip().upper()
    discount = int(data.get("discount") or 15)
    if len(code) < 4:
        return jsonify({"error": "Coupon code must be ≥4 chars"}), 400
    if discount < 1 or discount > 90:
        return jsonify({"error": "Discount 1–90 only"}), 400
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    try:
        c.execute("INSERT INTO coupons (code, discount, username, used) VALUES (?,?,?,0)",
                  (code, discount, "admin"))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"error": "Coupon exists"}), 400
    conn.close()
    return jsonify({"ok": True, "code": code, "discount": discount})

@app.route("/api/coupon/list")
def list_coupons():
    if session.get("role") != "admin":
        return jsonify({"error": "Admin only"}), 403
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("SELECT code, discount, used FROM coupons ORDER BY rowid DESC")
    rows = c.fetchall()
    conn.close()
    return jsonify([{"code": r[0], "discount": r[1], "used": r[2]} for r in rows])

@app.route("/api/sales")
def get_sales():
    if "user_id" not in session:
        return jsonify({"error": "Login required"}), 401
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("SELECT year, month, month_num, amount, items FROM sales WHERE year=2026 ORDER BY month_num")
    rows = c.fetchall()
    conn.close()
    return jsonify([{"year": r[0], "month": r[1], "month_num": r[2], "amount": r[3], "items": r[4]} for r in rows])

@app.route("/api/sales/add", methods=["POST"])
def add_sale():
    if "user_id" not in session:
        return jsonify({"error": "Login required"}), 401
    data = request.get_json()
    items_count = int(data.get("items", 0))
    amount = float(data.get("amount", 0))
    now = datetime.now()
    month_names = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
    m_name = month_names[now.month - 1]
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("SELECT id, items, amount FROM sales WHERE year=? AND month_num=?", (now.year, now.month))
    row = c.fetchone()
    if row:
        c.execute("UPDATE sales SET items=?, amount=? WHERE id=?", (row[1] + items_count, row[2] + amount, row[0]))
    else:
        c.execute("INSERT INTO sales (year, month, month_num, amount, items, item_details) VALUES (?,?,?,?,?,?)",
                  (now.year, m_name, now.month, amount, items_count, "{}"))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})

@app.route("/api/notify-order", methods=["POST"])
def notify_order():
    if "user_id" not in session:
        return jsonify({"error": "Login required"}), 401
    data = request.get_json()
    order_id = data.get("id", "")
    total = data.get("total", 0)
    user = data.get("user", "")
    print(f"[ORDER NOTIFICATION] to {ADMIN_EMAIL}: Order {order_id} by {user} — ${total}")
    return jsonify({"ok": True, "sent_to": ADMIN_EMAIL})

@app.route("/api/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"ok": True})

if __name__ == "__main__":
    init_db()
    import os
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
