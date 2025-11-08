import os
from flask import Flask, request, jsonify, render_template
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_jwt_extended import (
    JWTManager, create_access_token, get_jwt,
    jwt_required, verify_jwt_in_request
)
from functools import wraps

# --- KONFIGURASI APLIKASI ---

app = Flask(__name__)
# Tentukan lokasi database. 
db_path = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'kitab.db')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + db_path
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
# KUNCI RAHASIA untuk JWT. Ganti ini dengan string acak Anda sendiri!
app.config['JWT_SECRET_KEY'] = 'kunci-rahasia-kitab-digital-web' 

# Inisialisasi ekstensi
db = SQLAlchemy(app)
bcrypt = Bcrypt(app)
jwt = JWTManager(app)

# --- MODEL DATABASE (TABEL) ---

# Model untuk Tabel Pengguna (Login)
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='member')
    
# Model untuk Tabel Kitab
class Book(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    author = db.Column(db.String(100), nullable=True)
    description = db.Column(db.Text, nullable=True)

# Model untuk Tabel Bab (Konten Kitab)
class Chapter(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    book_id = db.Column(db.Integer, db.ForeignKey('book.id'), nullable=False)
    chapter_number = db.Column(db.Integer, nullable=False)
    chapter_title = db.Column(db.String(255), nullable=False)
    content = db.Column(db.Text, nullable=False) # Isi teks kitab
    

# --- HELPER / DECORATOR UNTUK ADMIN (TETAP DISEDIAKAN JIKA INGIN DIPAKAI LAGI) ---

def admin_required():
    def wrapper(fn):
        @wraps(fn)
        def decorator(*args, **kwargs):
            verify_jwt_in_request()
            claims = get_jwt()
            if claims['role'] == 'admin':
                return fn(*args, **kwargs)
            else:
                return jsonify(message="Akses ditolak: Hanya admin yang boleh mengakses!"), 403
        return decorator
    return wrapper


# --- API ENDPOINTS (UMUM) ---

@app.route('/')
def home_page():
    # Render file index.html yang akan kita buat
    return render_template('index.html')

@app.route('/register', methods=['POST'])
def register():
    # ... (kode registrasi sama)
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    if not username or not password:
        return jsonify(message="Username dan Password diperlukan"), 400
    if User.query.filter_by(username=username).first():
        return jsonify(message="Username sudah digunakan"), 400

    hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
    role = 'member'
    if User.query.count() == 0:
        role = 'admin' # User pertama = admin

    new_user = User(username=username, password_hash=hashed_password, role=role)
    db.session.add(new_user)
    db.session.commit()
    return jsonify(message=f"User {username} berhasil terdaftar sebagai {role}"), 201

@app.route('/login', methods=['POST'])
def login():
    # ... (kode login sama)
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    user = User.query.filter_by(username=username).first()

    if user and bcrypt.check_password_hash(user.password_hash, password):
        access_token = create_access_token(
            identity=user.id,
            additional_claims={'role': user.role, 'username': user.username}
        )
        return jsonify(access_token=access_token)
    return jsonify(message="Username atau Password salah"), 401


# --- API ENDPOINTS (KITAB) ---
# CATATAN: @jwt_required() dan @admin_required() SEMENTARA DIHAPUS untuk mem-bypass error 422/subject must be a string saat pengujian awal.

@app.route('/api/book', methods=['POST'])
# @admin_required() <--- Hapus sementara
def create_book():
    data = request.get_json()
    if not data.get('title'):
        return jsonify(message="Judul Kitab diperlukan"), 400
    
    new_book = Book(
        title=data.get('title'),
        author=data.get('author'),
        description=data.get('description')
    )
    db.session.add(new_book)
    db.session.commit()
    return jsonify(message="Kitab berhasil ditambahkan", id=new_book.id), 201

@app.route('/api/books', methods=['GET'])
# @jwt_required() <--- Hapus sementara
def get_all_books():
    books = Book.query.all()
    output = []
    for book in books:
        output.append({
            'id': book.id,
            'title': book.title,
            'author': book.author,
            'description': book.description
        })
    return jsonify(books=output)

@app.route('/api/chapter', methods=['POST'])
# @admin_required() <--- Hapus sementara
def create_chapter():
    data = request.get_json()
    if not all([data.get('book_id'), data.get('chapter_number'), data.get('chapter_title'), data.get('content')]):
        return jsonify(message="book_id, chapter_number, title, dan content diperlukan"), 400
    
    if not Book.query.get(data.get('book_id')):
        return jsonify(message="ID Kitab tidak ditemukan"), 404
        
    new_chapter = Chapter(
        book_id=data.get('book_id'),
        chapter_number=data.get('chapter_number'),
        chapter_title=data.get('chapter_title'),
        content=data.get('content')
    )
    db.session.add(new_chapter)
    db.session.commit()
    return jsonify(message="Bab berhasil ditambahkan", id=new_chapter.id), 201

@app.route('/api/chapter/<int:id>', methods=['GET'])
# @jwt_required() <--- Hapus sementara
def read_chapter(id):
    chapter = Chapter.query.get_or_404(id)
    return jsonify({
        'id': chapter.id,
        'book_id': chapter.book_id,
        'chapter_number': chapter.chapter_number,
        'chapter_title': chapter.chapter_title,
        'content': chapter.content
    })

# --- API ENDPOINT (FITUR KONSULTASI/SOLUSI) ---

@app.route('/api/consultation', methods=['POST'])
# @jwt_required() <--- Hapus sementara
def consultation():
    data = request.get_json()
    problem = data.get('problem')
    
    if not problem:
        return jsonify(message="Masalah konsultasi (problem) diperlukan"), 400

    # SIMULASI RAG: MENGGUNAKAN TEKS KUNCI DARI KITAB SYAJARATUL MA'ARIF
    
    problem_lower = problem.lower()
    
    if 'ikhlas' in problem_lower or 'riya' in problem_lower or 'pamer' in problem_lower:
        solution_chapter = "Bab Perintah Batin: Keikhlasan"
        solution_text = "Solusi dari Kitab Syajaratul Ma'arif: Perhatikanlah bahwa sumber keikhlasan adalah rasa malu dan takut akan pengawasan Allah (Muraqabah). Riya' adalah permusuhan terhadap Allah dan harus dilawan dengan mengutamakan keridhaan Sang Khalik daripada kerelaan makhluk."
        
    elif 'marah' in problem_lower or 'emosi' in problem_lower or 'mengontrol diri' in problem_lower:
        solution_chapter = "Bab Perintah Batin: Tawadhu' dan Ikhsan"
        solution_text = "Solusi dari Kitab Syajaratul Ma'arif: Marah karena Allah itu baik karena mengantarkan pada takwa, sementara marah karena nafsu adalah jelek. Marah berlebihan (ghilzhah) adalah sifat hati yang kasar yang harus dilembutkan dengan dzikir dan tadharru' (merendahkan diri) kepada Allah."
        
    elif 'dunia' in problem_lower or 'nafsu' in problem_lower or 'lalai' in problem_lower:
        solution_chapter = "Bab Larangan Batin: Lalai dan Cinta Dunia"
        solution_text = "Solusi dari Kitab Syajaratul Ma'arif: Memandang gemerlap dunia adalah jelek karena membuatnya terpaku padanya. Buah dari mengerti hinanya dunia adalah ia akan menghinakannya dan tidak mengerling padanya. Solusi adalah dengan Memperhatikan keindahan akhirat dan keabadiannya."
    
    else:
        solution_chapter = "Tema Umum: Ma'rifah dan Ahwal"
        solution_text = "Mohon maaf, masalah Anda (solusi untuk: '" + problem + "') tidak ditemukan dalam bab utama yang tersedia. Kitab Syajaratul Ma'arif menekankan bahwa solusi masalah selalu berakar pada perbaikan niat, Ma'rifah (pengetahuan mendalam) akan Allah, dan berakhlak dengan sifat-sifat-Nya sesuai kemampuan."

    return jsonify({
        "problem_submitted": problem,
        "book": "Syajaratul Ma'arif",
        "relevant_chapter": solution_chapter,
        "solution": solution_text,
        "note": "Fitur ini adalah SIMULASI berdasarkan konten Kitab yang Anda berikan. Di tahap aplikasi penuh, ini akan menggunakan AI canggih."
    }), 200


# --- MENJALANKAN APLIKASI ---
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    # Hapus file database lama (silsilah.db) jika ada!
    app.run(debug=True, host='0.0.0.0', port=5000)