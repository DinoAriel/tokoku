from flask import Flask, render_template, request, jsonify, session
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
import oracledb

app = Flask(__name__)
app.secret_key = 'tokoku_secret_123'
CORS(app)

# ==========================================
# INISIALISASI POOL KONEKSI DATABASE (Oracle)
# ==========================================
pool = None

def init_db_pool():
    global pool
    try:
        pool = oracledb.create_pool(
            user     = "toko",
            password = "toko123",
            dsn      = "localhost:1521/XEPDB1",
            min      = 1,
            max      = 10,
            increment= 1
        )
        print("Database connection pool initialized successfully.")
    except Exception as e:
        print(f"Error initializing database connection pool: {e}")

# Panggil pool saat server berjalan
init_db_pool()

def get_connection():
    if pool is None:
        raise Exception("Database connection pool is not initialized.")
    return pool.acquire()

# ==========================================
# ROUTE HALAMAN UTAMA & LAINNYA
# ==========================================
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/produk')
def produk_page():
    return render_template('produk.html')

@app.route('/keranjang')
def keranjang_page():
    return render_template('keranjang.html')

@app.route('/checkout')
def checkout_page():
    return render_template('checkout.html')

@app.route('/pesanan-saya')
def pesanan_saya_page():
    return render_template('pesanan_saya.html')

# ==========================================
# ROUTE - AMBIL SEMUA PRODUK
# ==========================================
@app.route('/api/produk')
def get_produk():
    conn = None
    cursor = None
    try:
        conn   = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT p.product_id,
                   p.product_name,
                   p.price,
                   p.stock,
                   c.category_name
            FROM   products   p,
                   categories c
            WHERE  p.category_id = c.category_id
            ORDER BY p.product_id
        """)
        produk = []
        for row in cursor.fetchall():
            produk.append({
                'id'      : row[0],
                'nama'    : row[1],
                'harga'   : float(row[2]),
                'stok'    : row[3],
                'kategori': row[4]
            })
        return jsonify(produk)
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

# ==========================================
# ROUTE - AMBIL DETAIL PRODUK INDIVIDUAL
# ==========================================
@app.route('/api/produk/<int:product_id>')
def get_produk_detail(product_id):
    conn = None
    cursor = None
    try:
        conn   = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT p.product_id,
                   p.product_name,
                   p.price,
                   p.stock,
                   c.category_name
            FROM   products   p,
                   categories c
            WHERE  p.category_id = c.category_id
            AND    p.product_id = :1
        """, (product_id,))
        row = cursor.fetchone()
        if row:
            return jsonify({
                'id'      : row[0],
                'nama'    : row[1],
                'harga'   : float(row[2]),
                'stok'    : row[3],
                'kategori': row[4]
            })
        else:
            return jsonify({'error': 'Produk tidak ditemukan!'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

# ==========================================
# ROUTE - AMBIL SEMUA PESANAN
# ==========================================
@app.route('/api/pesanan')
def get_pesanan():
    conn = None
    cursor = None
    try:
        conn   = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT o.order_id,
                   c.first_name || ' ' || c.last_name,
                   o.total_amount,
                   o.status,
                   o.order_date
            FROM   orders    o,
                   customers c
            WHERE  o.customer_id = c.customer_id
            ORDER BY o.order_id
        """)
        pesanan = []
        for row in cursor.fetchall():
            pesanan.append({
                'id'       : row[0],
                'pelanggan': row[1],
                'total'    : float(row[2]),
                'status'   : row[3],
                'tanggal'  : str(row[4])
            })
        return jsonify(pesanan)
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

# ==========================================
# ROUTE - DAFTAR PELANGGAN BARU
# ==========================================
@app.route('/api/daftar', methods=['POST'])
def daftar():
    conn = None
    cursor = None
    try:
        data   = request.json
        conn   = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT COUNT(*) FROM customers
            WHERE email = :1
        """, (data['email'],))
        if cursor.fetchone()[0] > 0:
            return jsonify({'error': 'Email sudah terdaftar!'}), 400
            
        hashed_password = generate_password_hash(data['password'])
        cursor.execute("""
            INSERT INTO customers
                (customer_id, first_name, last_name,
                 email, phone, address, city,
                 postal_code, password)
            VALUES
                ((SELECT NVL(MAX(customer_id),0)+1
                  FROM customers),
                :1, :2, :3, :4, :5, :6, :7, :8)
        """, (data['first_name'], data['last_name'],
              data['email'],      data['phone'],
              data['address'],    data['city'],
              data['postal_code'],hashed_password))
        conn.commit()
        return jsonify({'message': 'Pendaftaran berhasil! Silakan login.'})
    except Exception as e:
        if conn:
            conn.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

# ==========================================
# ROUTE - LOGIN
# ==========================================
@app.route('/api/login', methods=['POST'])
def login():
    conn = None
    cursor = None
    try:
        data   = request.json
        conn   = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT customer_id,
                   first_name,
                   last_name,
                   email,
                   password
            FROM   customers
            WHERE  email = :1
        """, (data['email'],))
        user = cursor.fetchone()
        if user and check_password_hash(user[4], data['password']):
            session['customer_id'] = user[0]
            session['nama']        = user[1] + ' ' + user[2]
            session['email']       = user[3]
            return jsonify({
                'message': 'Login berhasil!',
                'nama'   : session['nama']
            })
        else:
            return jsonify({'error': 'Email atau password salah!'}), 401
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

# ==========================================
# ROUTE - LOGOUT
# ==========================================
@app.route('/api/logout')
def logout():
    session.clear()
    return jsonify({'message': 'Logout berhasil!'})

# ==========================================
# ROUTE - CEK STATUS LOGIN
# ==========================================
@app.route('/api/cek-login')
def cek_login():
    if 'customer_id' in session:
        return jsonify({
            'login': True,
            'nama' : session['nama'],
            'email': session['email']
        })
    return jsonify({'login': False})

# ==========================================
# ROUTE - KERANJANG: TAMBAH PRODUK
# ==========================================
@app.route('/api/keranjang/tambah', methods=['POST'])
def tambah_keranjang():
    if 'customer_id' not in session:
        return jsonify({'error': 'Silakan login dulu!'}), 401
    try:
        data = request.json
        if 'keranjang' not in session:
            session['keranjang'] = []
        keranjang = session['keranjang']
        for item in keranjang:
            if item['product_id'] == data['product_id']:
                item['quantity'] += 1
                session.modified = True
                return jsonify({'message': 'Jumlah produk ditambah!'})
        keranjang.append({
            'product_id': data['product_id'],
            'nama'      : data['nama'],
            'harga'     : data['harga'],
            'quantity'  : 1
        })
        session['keranjang'] = keranjang
        return jsonify({'message': 'Produk ditambahkan ke keranjang!'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ==========================================
# ROUTE - KERANJANG: KURANGI JUMLAH PRODUK
# ==========================================
@app.route('/api/keranjang/kurang', methods=['POST'])
def kurang_keranjang():
    if 'customer_id' not in session:
        return jsonify({'error': 'Silakan login dulu!'}), 401
    try:
        data = request.json
        if 'keranjang' not in session:
            return jsonify({'error': 'Keranjang kosong!'}), 400
        keranjang = session['keranjang']
        for item in keranjang:
            if item['product_id'] == data['product_id']:
                item['quantity'] -= 1
                if item['quantity'] <= 0:
                    keranjang.remove(item)
                session.modified = True
                return jsonify({'message': 'Jumlah produk dikurangi!'})
        return jsonify({'error': 'Produk tidak ditemukan di keranjang!'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ==========================================
# ROUTE - KERANJANG: HAPUS PRODUK
# ==========================================
@app.route('/api/keranjang/hapus', methods=['POST'])
def hapus_keranjang():
    if 'customer_id' not in session:
        return jsonify({'error': 'Silakan login dulu!'}), 401
    try:
        data = request.json
        if 'keranjang' not in session:
            return jsonify({'error': 'Keranjang kosong!'}), 400
        keranjang = session['keranjang']
        for item in keranjang:
            if item['product_id'] == data['product_id']:
                keranjang.remove(item)
                session.modified = True
                return jsonify({'message': 'Produk dihapus dari keranjang!'})
        return jsonify({'error': 'Produk tidak ditemukan di keranjang!'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ==========================================
# ROUTE - KERANJANG: LIHAT ISI
# ==========================================
@app.route('/api/keranjang')
def lihat_keranjang():
    if 'customer_id' not in session:
        return jsonify({'error': 'Silakan login dulu!'}), 401
    keranjang = session.get('keranjang', [])
    total = sum(item['harga'] * item['quantity']
                for item in keranjang)
    return jsonify({
        'keranjang': keranjang,
        'total'    : total
    })

# ==========================================
# ROUTE - CHECKOUT
# ==========================================
@app.route('/api/checkout', methods=['POST'])
def checkout():
    if 'customer_id' not in session:
        return jsonify({'error': 'Silakan login dulu!'}), 401
    conn = None
    cursor = None
    try:
        keranjang = session.get('keranjang', [])
        if not keranjang:
            return jsonify({'error': 'Keranjang kosong!'}), 400

        data   = request.json
        conn   = get_connection()
        cursor = conn.cursor()

        # Hitung total
        total = sum(item['harga'] * item['quantity']
                    for item in keranjang)

        # Ambil order_id baru
        cursor.execute("""
            SELECT NVL(MAX(order_id),0)+1 FROM orders
        """)
        order_id = cursor.fetchone()[0]

        # Buat order baru
        cursor.execute("""
            INSERT INTO orders
                (order_id, customer_id, order_date,
                 total_amount, status,
                 shipping_address, shipping_city,
                 shipping_postal)
            VALUES
                (:1, :2, SYSDATE, :3, 'PENDING',
                 :4, :5, :6)
        """, (order_id, session['customer_id'], total,
              data['address'], data['city'],
              data['postal_code']))

        # Insert order items
        for item in keranjang:
            cursor.execute("""
                SELECT NVL(MAX(item_id),0)+1 FROM order_items
            """)
            item_id = cursor.fetchone()[0]
            cursor.execute("""
                INSERT INTO order_items
                    (item_id, order_id, product_id,
                     quantity, price)
                VALUES (:1, :2, :3, :4, :5)
            """, (item_id, order_id,
                  item['product_id'],
                  item['quantity'],
                  item['harga']))
            cursor.execute("""
                UPDATE products
                SET    stock = stock - :1
                WHERE  product_id = :2
            """, (item['quantity'], item['product_id']))

        conn.commit()
        session['keranjang'] = []
        return jsonify({
            'message' : 'Pesanan berhasil dibuat!',
            'order_id': int(order_id)
        })
    except Exception as e:
        if conn:
            conn.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

# ==========================================
# ROUTE - PESANAN SAYA
# ==========================================
@app.route('/api/pesanan-saya')
def get_pesanan_saya():
    if 'customer_id' not in session:
        return jsonify({'error': 'Silakan login dulu!'}), 401
    conn = None
    cursor = None
    try:
        conn   = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT order_id, total_amount, status, order_date, shipping_address, shipping_city
            FROM   orders
            WHERE  customer_id = :1
            ORDER BY order_id DESC
        """, (session['customer_id'],))
        pesanan = []
        for row in cursor.fetchall():
            pesanan.append({
                'id'       : row[0],
                'total'    : float(row[1]),
                'status'   : row[2],
                'tanggal'  : str(row[3]),
                'alamat'   : row[4],
                'kota'     : row[5]
            })
        return jsonify(pesanan)
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

# ==========================================
# ROUTE - DETAIL ITEM PESANAN
# ==========================================
@app.route('/api/pesanan/<int:order_id>/items')
def get_pesanan_items(order_id):
    conn = None
    cursor = None
    try:
        conn   = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT oi.quantity, oi.price, p.product_name
            FROM   order_items oi, products p
            WHERE  oi.product_id = p.product_id
            AND    oi.order_id = :1
        """, (order_id,))
        items = []
        for row in cursor.fetchall():
            items.append({
                'quantity': row[0],
                'harga'   : float(row[1]),
                'nama'    : row[2]
            })
        return jsonify(items)
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

# ==========================================
# ROUTE - HALAMAN ADMIN
# ==========================================
@app.route('/admin')
def admin():
    return render_template('admin.html')

# ==========================================
# ROUTE - ADMIN: SEMUA PESANAN
# ==========================================
@app.route('/api/admin/pesanan')
def admin_pesanan():
    conn = None
    cursor = None
    try:
        conn   = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT o.order_id,
                   c.first_name || ' ' || c.last_name,
                   o.total_amount,
                   o.status,
                   o.order_date
            FROM   orders    o,
                   customers c
            WHERE  o.customer_id = c.customer_id
            ORDER BY o.order_id DESC
        """)
        pesanan = []
        for row in cursor.fetchall():
            pesanan.append({
                'id'       : row[0],
                'pelanggan': row[1],
                'total'    : float(row[2]),
                'status'   : row[3],
                'tanggal'  : str(row[4])
            })
        return jsonify(pesanan)
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

# ==========================================
# ROUTE - ADMIN: SEMUA PRODUK
# ==========================================
@app.route('/api/admin/produk')
def admin_produk():
    conn = None
    cursor = None
    try:
        conn   = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT p.product_id,
                   p.product_name,
                   p.price,
                   p.stock,
                   c.category_name
            FROM   products   p,
                   categories c
            WHERE  p.category_id = c.category_id
            ORDER BY p.stock ASC
        """)
        produk = []
        for row in cursor.fetchall():
            produk.append({
                'id'      : row[0],
                'nama'    : row[1],
                'harga'   : float(row[2]),
                'stok'    : row[3],
                'kategori': row[4]
            })
        return jsonify(produk)
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

# ==========================================
# ROUTE - ADMIN: SEMUA PELANGGAN
# ==========================================
@app.route('/api/admin/pelanggan')
def admin_pelanggan():
    conn = None
    cursor = None
    try:
        conn   = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT customer_id,
                   first_name || ' ' || last_name,
                   email,
                   phone,
                   city,
                   created_date
            FROM   customers
            ORDER BY customer_id
        """)
        pelanggan = []
        for row in cursor.fetchall():
            pelanggan.append({
                'id'       : row[0],
                'nama'     : row[1],
                'email'    : row[2],
                'phone'    : row[3],
                'city'     : row[4],
                'tgl_daftar': str(row[5])
            })
        return jsonify(pelanggan)
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

# ==========================================
# ROUTE - ADMIN: UPDATE STATUS PESANAN
# ==========================================
@app.route('/api/admin/update-status', methods=['POST'])
def update_status():
    conn = None
    cursor = None
    try:
        data   = request.json
        conn   = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE orders
            SET    status = :1
            WHERE  order_id = :2
        """, (data['status'], data['order_id']))
        conn.commit()
        return jsonify({'message': 'Status berhasil diupdate!'})
    except Exception as e:
        if conn:
            conn.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

if __name__ == '__main__':
    app.run(debug=True)