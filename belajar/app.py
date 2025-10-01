from flask import Flask, render_template, request, redirect, url_for, jsonify, session, flash, send_from_directory, after_this_request
import os
import json
from datetime import datetime
import secrets

# Import modul kriptografi yang diperlukan
from Crypto.Cipher import AES, DES3, ChaCha20
from Crypto.Util.Padding import pad, unpad
from Crypto.Random import get_random_bytes
from Crypto.Protocol.KDF import PBKDF2
from Crypto.Hash import SHA512 # Digunakan untuk PBKDF2

from werkzeug.utils import secure_filename

app = Flask(__name__)
# Gunakan kunci rahasia yang kuat untuk sesi Flask. Ambil dari variabel lingkungan jika ada, jika tidak, buat yang acak.
app.secret_key = os.environ.get('FLASK_SECRET_KEY', secrets.token_hex(24)) # Meningkatkan panjang kunci

# Konfigurasi folder untuk menyimpan file yang diunggah dan file hasil sementara
UPLOAD_FOLDER = 'uploads'
TEMP_DOWNLOAD_FOLDER = 'temp_processed_files'

# Path untuk menyimpan data user dan history
USERS_FILE = 'users.json'
HISTORY_FILE = 'history.json'

# Daftar ekstensi file yang diizinkan untuk diunggah
ALLOWED_EXTENSIONS = {'txt', 'pdf', 'png', 'jpg', 'jpeg', 'gif', 'docx', 'xlsx', 'pptx', 'enc', '3des', 'chacha'}

def allowed_file(filename):
    """Memeriksa apakah ekstensi file diizinkan."""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# --- Fungsi Pembantu untuk User dan History ---
def load_users():
    """Memuat data pengguna dari file JSON. Jika file tidak ada atau korup, buat pengguna default."""
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, 'r') as f:
            try:
                users = json.load(f)
                # Pastikan ada pengguna default jika file kosong atau tidak memiliki admin
                if not users or "admin" not in users:
                    print(f"WARNING: {USERS_FILE} is empty or missing 'admin'. Creating default user.")
                    users = {"admin": {"password": "password123"}}
                    save_users(users) # Simpan pengguna default jika dibuat
                return users
            except json.JSONDecodeError:
                print(f"WARNING: {USERS_FILE} is empty or corrupt. Creating default user.")
                users = {"admin": {"password": "password123"}}
                save_users(users)
                return users
    print(f"INFO: {USERS_FILE} not found. Creating default user.")
    users = {"admin": {"password": "password123"}}
    save_users(users)
    return users

def save_users(users_data):
    """Menyimpan data pengguna ke file JSON."""
    with open(USERS_FILE, 'w') as f:
        json.dump(users_data, f, indent=4)

def load_history():
    """Memuat riwayat aktivitas dari file JSON."""
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, 'r') as f:
            try:
                return json.load(f)
            except json.JSONDecodeError:
                print(f"WARNING: {HISTORY_FILE} is empty or corrupt. Returning empty history.")
                return []
    print(f"INFO: {HISTORY_FILE} not found. Returning empty history.")
    return []

def save_history(history_data):
    """Menyimpan riwayat aktivitas ke file JSON."""
    with open(HISTORY_FILE, 'w') as f:
        json.dump(history_data, f, indent=4)

def add_history_entry(entry):
    """Menambahkan entri baru ke riwayat aktivitas."""
    history = load_history()
    history.append(entry)
    save_history(history)

# --- Fungsionalitas Enkripsi/Dekripsi AES dengan PBKDF2 ---
def encrypt_aes_cbc(file_path, password, output_folder):
    """Enkripsi file menggunakan AES-256 CBC dengan PBKDF2 untuk derivasi kunci."""
    try:
        salt = get_random_bytes(16)
        key = PBKDF2(password.encode('utf-8'), salt, dkLen=32, count=100000, hmac_hash_module=SHA512)
        iv = get_random_bytes(AES.block_size) # AES.block_size adalah 16 bytes

        cipher = AES.new(key, AES.MODE_CBC, iv)

        with open(file_path, 'rb') as f_input:
            plaintext = f_input.read()

        ciphertext = cipher.encrypt(pad(plaintext, AES.block_size))

        original_filename = os.path.basename(file_path)
        filename_base, file_extension = os.path.splitext(original_filename)
        encrypted_filename = f"{secure_filename(filename_base)}{file_extension}.enc"
        output_file_path = os.path.join(output_folder, encrypted_filename)

        with open(output_file_path, 'wb') as f_output:
            f_output.write(salt)
            f_output.write(iv)
            f_output.write(ciphertext)

        print(f"DEBUG ENCRYPT AES: File '{original_filename}' encrypted to '{encrypted_filename}'.")
        return True, encrypted_filename, output_file_path
    except Exception as e:
        print(f"ERROR: Error during AES encryption of '{os.path.basename(file_path)}': {e}")
        return False, str(e), None

def decrypt_aes_cbc(file_path, password, output_folder):
    """Dekripsi file menggunakan AES-256 CBC dengan PBKDF2."""
    try:
        with open(file_path, 'rb') as f_input:
            salt = f_input.read(16)
            iv = f_input.read(AES.block_size)
            ciphertext = f_input.read()

        if len(salt) != 16 or len(iv) != AES.block_size:
            raise ValueError("Ukuran salt atau IV tidak valid. File mungkin korup atau bukan file terenkripsi yang valid.")

        key = PBKDF2(password.encode('utf-8'), salt, dkLen=32, count=100000, hmac_hash_module=SHA512)

        cipher = AES.new(key, AES.MODE_CBC, iv)
        plaintext = unpad(cipher.decrypt(ciphertext), AES.block_size)

        original_filename = os.path.basename(file_path)
        filename_base, ext_enc = os.path.splitext(original_filename)

        # Menentukan nama file hasil dekripsi dengan benar
        if ext_enc == '.enc':
            # Coba ambil ekstensi asli jika ada (misal: .txt.enc -> .txt)
            original_base_name, original_ext = os.path.splitext(filename_base)
            if original_ext == '': # Jika tidak ada ekstensi asli, tambahkan _decrypted
                decrypted_filename = f"{secure_filename(original_base_name)}_decrypted"
            else: # Jika ada ekstensi asli, gunakan itu
                decrypted_filename = f"{secure_filename(original_base_name)}_decrypted{original_ext}"
        else: # Jika ekstensi bukan .enc, tambahkan _decrypted dan pertahankan ekstensi saat ini
            decrypted_filename = f"{secure_filename(filename_base)}_decrypted{ext_enc}"

        output_file_path = os.path.join(output_folder, decrypted_filename)

        with open(output_file_path, 'wb') as f_output:
            f_output.write(plaintext)

        print(f"DEBUG DECRYPT AES: File '{original_filename}' decrypted to '{decrypted_filename}'.")
        return True, decrypted_filename, output_file_path
    except ValueError as e:
        print(f"ERROR: Decryption failed (ValueError) for '{os.path.basename(file_path)}': {e}")
        if "Padding is incorrect" in str(e):
            return False, "Dekripsi gagal: Kata sandi mungkin salah atau file rusak.", None
        return False, f"Dekripsi gagal: File mungkin korup atau bukan file terenkripsi yang valid. ({e})", None
    except Exception as e:
        print(f"ERROR: An unexpected error occurred during AES decryption of '{os.path.basename(file_path)}': {e}")
        return False, str(e), None

# --- Fungsionalitas Enkripsi/Dekripsi 3DES CBC ---
def encrypt_3des_cbc(file_path, password, output_folder):
    """Enkripsi file menggunakan 3DES CBC dengan PBKDF2."""
    try:
        salt = get_random_bytes(16)
        # 3DES menggunakan kunci 24-byte (192 bits)
        key = PBKDF2(password.encode('utf-8'), salt, dkLen=24, count=100000, hmac_hash_module=SHA512)
        iv = get_random_bytes(DES3.block_size) # DES3.block_size adalah 8 bytes

        cipher = DES3.new(key, DES3.MODE_CBC, iv)

        with open(file_path, 'rb') as f_input:
            plaintext = f_input.read()

        ciphertext = cipher.encrypt(pad(plaintext, DES3.block_size))

        original_filename = os.path.basename(file_path)
        filename_base, file_extension = os.path.splitext(original_filename)
        encrypted_filename = f"{secure_filename(filename_base)}{file_extension}.3des" # Ekstensi baru
        output_file_path = os.path.join(output_folder, encrypted_filename)

        with open(output_file_path, 'wb') as f_output:
            f_output.write(salt)
            f_output.write(iv)
            f_output.write(ciphertext)

        print(f"DEBUG ENCRYPT 3DES: File '{original_filename}' encrypted to '{encrypted_filename}'.")
        return True, encrypted_filename, output_file_path
    except Exception as e:
        print(f"ERROR: Error during 3DES encryption of '{os.path.basename(file_path)}': {e}")
        return False, str(e), None

def decrypt_3des_cbc(file_path, password, output_folder):
    """Dekripsi file menggunakan 3DES CBC dengan PBKDF2."""
    try:
        with open(file_path, 'rb') as f_input:
            salt = f_input.read(16)
            iv = f_input.read(DES3.block_size)
            ciphertext = f_input.read()

        if len(salt) != 16 or len(iv) != DES3.block_size:
            raise ValueError("Ukuran salt atau IV tidak valid. File mungkin korup atau bukan file terenkripsi 3DES yang valid.")

        key = PBKDF2(password.encode('utf-8'), salt, dkLen=24, count=100000, hmac_hash_module=SHA512)

        cipher = DES3.new(key, DES3.MODE_CBC, iv)
        plaintext = unpad(cipher.decrypt(ciphertext), DES3.block_size)

        original_filename = os.path.basename(file_path)
        filename_base, ext_3des = os.path.splitext(original_filename)

        if ext_3des == '.3des':
            original_base_name, original_ext = os.path.splitext(filename_base)
            if original_ext == '':
                decrypted_filename = f"{secure_filename(original_base_name)}_decrypted"
            else:
                decrypted_filename = f"{secure_filename(original_base_name)}_decrypted{original_ext}"
        else:
            decrypted_filename = f"{secure_filename(filename_base)}_decrypted{ext_3des}"

        output_file_path = os.path.join(output_folder, decrypted_filename)

        with open(output_file_path, 'wb') as f_output:
            f_output.write(plaintext)

        print(f"DEBUG DECRYPT 3DES: File '{original_filename}' decrypted to '{decrypted_filename}'.")
        return True, decrypted_filename, output_file_path
    except ValueError as e:
        print(f"ERROR: Decryption failed (ValueError) for '{os.path.basename(file_path)}': {e}")
        if "Padding is incorrect" in str(e):
            return False, "Dekripsi gagal: Kata sandi mungkin salah atau file rusak.", None
        return False, f"Dekripsi gagal: File mungkin korup atau bukan file terenkripsi 3DES yang valid. ({e})", None
    except Exception as e:
        print(f"ERROR: An unexpected error occurred during 3DES decryption of '{os.path.basename(file_path)}': {e}")
        return False, str(e), None

# --- Fungsionalitas Enkripsi/Dekripsi ChaCha20-Poly1305 ---
def encrypt_chacha20_poly1305(file_path, password, output_folder):
    """Enkripsi file menggunakan ChaCha20-Poly1305 dengan PBKDF2."""
    try:
        salt = get_random_bytes(16)
        # ChaCha20 menggunakan kunci 32-byte (256 bits)
        key = PBKDF2(password.encode('utf-8'), salt, dkLen=32, count=100000, hmac_hash_module=SHA512)
        nonce = get_random_bytes(12) # ChaCha20-Poly1305 menggunakan nonce 12-byte

        cipher = ChaCha20.new(key=key, nonce=nonce)

        with open(file_path, 'rb') as f_input:
            plaintext = f_input.read()

        # Enkripsi dan hasilkan tag otentikasi
        ciphertext, tag = cipher.encrypt_and_digest(plaintext)

        original_filename = os.path.basename(file_path)
        filename_base, file_extension = os.path.splitext(original_filename)
        encrypted_filename = f"{secure_filename(filename_base)}{file_extension}.chacha" # Ekstensi baru
        output_file_path = os.path.join(output_folder, encrypted_filename)

        with open(output_file_path, 'wb') as f_output:
            f_output.write(salt)
            f_output.write(nonce)
            f_output.write(tag)
            f_output.write(ciphertext)

        print(f"DEBUG ENCRYPT ChaCha20: File '{original_filename}' encrypted to '{encrypted_filename}'.")
        return True, encrypted_filename, output_file_path
    except Exception as e:
        print(f"ERROR: Error during ChaCha20-Poly1305 encryption of '{os.path.basename(file_path)}': {e}")
        return False, str(e), None

def decrypt_chacha20_poly1305(file_path, password, output_folder):
    """Dekripsi file menggunakan ChaCha20-Poly1305 dengan PBKDF2."""
    try:
        with open(file_path, 'rb') as f_input:
            salt = f_input.read(16)
            nonce = f_input.read(12) # 12 bytes nonce
            tag = f_input.read(16)  # Poly1305 tag adalah 16 bytes
            ciphertext = f_input.read()

        if len(salt) != 16 or len(nonce) != 12 or len(tag) != 16:
            raise ValueError("Ukuran salt, nonce, atau tag tidak valid. File mungkin korup atau bukan file terenkripsi ChaCha20 yang valid.")

        key = PBKDF2(password.encode('utf-8'), salt, dkLen=32, count=100000, hmac_hash_module=SHA512)

        cipher = ChaCha20.new(key=key, nonce=nonce)
        plaintext = cipher.decrypt_and_verify(ciphertext, tag) # Verifikasi tag dan dekripsi

        original_filename = os.path.basename(file_path)
        filename_base, ext_chacha = os.path.splitext(original_filename)

        if ext_chacha == '.chacha':
            original_base_name, original_ext = os.path.splitext(filename_base)
            if original_ext == '':
                decrypted_filename = f"{secure_filename(original_base_name)}_decrypted"
            else:
                decrypted_filename = f"{secure_filename(original_base_name)}_decrypted{original_ext}"
        else:
            decrypted_filename = f"{secure_filename(filename_base)}_decrypted{ext_chacha}"

        output_file_path = os.path.join(output_folder, decrypted_filename)

        with open(output_file_path, 'wb') as f_output:
            f_output.write(plaintext)

        print(f"DEBUG DECRYPT ChaCha20: File '{original_filename}' decrypted to '{decrypted_filename}'.")
        return True, decrypted_filename, output_file_path
    except ValueError as e:
        print(f"ERROR: Decryption failed (ValueError) for '{os.path.basename(file_path)}': {e}")
        if "MAC check failed" in str(e):
            return False, "Dekripsi gagal: Kata sandi mungkin salah, file rusak, atau telah dimodifikasi.", None
        return False, f"Dekripsi gagal: File mungkin korup atau bukan file terenkripsi ChaCha20 yang valid. ({e})", None
    except Exception as e:
        print(f"ERROR: An unexpected error occurred during ChaCha20 decryption of '{os.path.basename(file_path)}': {e}")
        return False, str(e), None

# --- ROUTES APLIKASI WEB ---

@app.route('/')
def index():
    """Halaman utama aplikasi. Mengarahkan ke dashboard jika sudah login."""
    if 'logged_in' in session and session['logged_in']:
        print("DEBUG: User already logged in, redirecting to dashboard from index.")
        return redirect(url_for('dashboard'))
    print("DEBUG: Rendering index.html (welcome and login page).")
    return render_template('index.html')

@app.route('/login', methods=['POST'])
def login():
    """Menangani permintaan login pengguna."""
    username = request.form.get('username')
    password = request.form.get('password')

    print(f"DEBUG: Attempting login for username: '{username}'")

    users = load_users()
    user_data = users.get(username)

    if user_data and user_data['password'] == password:
        session['logged_in'] = True
        session['username'] = username
        print(f"DEBUG: session['logged_in'] set to {session.get('logged_in')}")
        print("DEBUG: Login successful. Responding with redirect URL.")
        return jsonify({'success': True, 'redirect_url': url_for('dashboard')})
    else:
        print("DEBUG: Login failed. Incorrect credentials.")
        return jsonify({'success': False, 'message': 'Username atau Password salah!'})

@app.route('/dashboard')
def dashboard():
    """Halaman dashboard utama setelah login."""
    if not session.get('logged_in'):
        print("DEBUG: Not logged in, redirecting to index from dashboard route.")
        flash('Anda perlu login terlebih dahulu.', 'error') # Menggunakan flash untuk pesan
        return redirect(url_for('index'))

    print(f"DEBUG: User '{session.get('username')}' logged in. Rendering dashboard.html.")
    return render_template('dashboard.html', username=session.get('username'))

# --- ROUTES UNTUK KONTEN DASHBOARD YANG DIMUAT VIA AJAX ---
# Route ini hanya mengembalikan fragmen HTML, bukan halaman penuh.
@app.route('/dashboard_home_content')
def dashboard_home_content():
    """Mengembalikan konten HTML untuk halaman beranda dashboard."""
    if not session.get('logged_in'):
        return "Unauthorized", 401
    print("DEBUG: Serving dashboard_home.html content.")
    return render_template('dashboard_home.html', username=session.get('username'))

@app.route('/encrypt_content')
def encrypt_content():
    """Mengembalikan konten HTML untuk halaman enkripsi."""
    if not session.get('logged_in'):
        return "Unauthorized", 401
    print("DEBUG: Serving encrypt.html content.")
    return render_template('encrypt.html')

@app.route('/decrypt_content')
def decrypt_content():
    """Mengembalikan konten HTML untuk halaman dekripsi."""
    if not session.get('logged_in'):
        return "Unauthorized", 401
    print("DEBUG: Serving decrypt.html content.")
    return render_template('decrypt.html')

@app.route('/history_content')
def history_content():
    """Mengembalikan konten HTML untuk halaman riwayat. Data tabel akan dimuat oleh JavaScript."""
    if not session.get('logged_in'):
        return "Unauthorized", 401
    print("DEBUG: Serving history.html content (empty table frame).")
    # PENTING: Route ini HANYA merender kerangka HTML untuk tabel riwayat.
    # Data tabel akan diambil secara terpisah oleh JavaScript di frontend dari /api/history.
    return render_template('history.html')

@app.route('/logout_action')
def logout_action():
    """Menangani proses logout pengguna."""
    session.pop('logged_in', None)
    session.pop('username', None)
    print("DEBUG: User logged out.")
    return jsonify({'success': True, 'message': 'Logout berhasil.', 'redirect_url': url_for('index')})

# --- API ENDPOINTS ---
# Endpoint ini mengembalikan data JSON untuk dikonsumsi oleh JavaScript di frontend.

@app.route('/api/encrypt', methods=['POST'])
def api_encrypt():
    """API untuk melakukan enkripsi file."""
    if not session.get('logged_in'):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    if 'file' not in request.files:
        return jsonify({'success': False, 'message': 'Tidak ada file yang diunggah.'}), 400

    file = request.files['file']
    password = request.form.get('password') # Ambil kata sandi sebenarnya
    algorithm = request.form.get('algorithm')

    if file.filename == '':
        return jsonify({'success': False, 'message': 'Nama file kosong.'}), 400
    if not allowed_file(file.filename):
        return jsonify({'success': False, 'message': 'Jenis file tidak diizinkan.'}), 400
    
    # KODE INI SUDAH MENANGANI KONDISI "TANPA KATA SANDI" DENGAN MENGGUNAKAN DEFAULT INTERNAL
    if not password:
        password_used_for_crypto = "_NO_PASSWORD_PROVIDED_SECURELY_INSECURE_DEFAULT_" # Untuk operasi kripto
        password_for_history = "Tidak Ada kata sandi" # Untuk tampilan riwayat
        print("WARNING: No password provided for encryption. Using insecure default password for crypto operation.")
    else:
        password_used_for_crypto = password # Gunakan password asli untuk operasi kripto
        # BARIS INI SUDAH DIUBAH: Sekarang menyimpan kata sandi asli ke riwayat
        password_for_history = password # <--- UBAHAN ADA DI SINI

    if not algorithm:
        return jsonify({'success': False, 'message': 'Algoritma belum dipilih.'}), 400

    original_filename = secure_filename(file.filename)
    file_path_on_server = os.path.join(UPLOAD_FOLDER, original_filename)
    file.save(file_path_on_server)

    operation_type_base = "Enkripsi"    
    actual_algorithm = algorithm    

    success, result_message, output_file_path = False, "Algoritma tidak didukung.", None
    if algorithm == 'AES 256 CBC':
        success, result_message, output_file_path = encrypt_aes_cbc(file_path_on_server, password_used_for_crypto, TEMP_DOWNLOAD_FOLDER)
    elif algorithm == '3DES CBC':
        success, result_message, output_file_path = encrypt_3des_cbc(file_path_on_server, password_used_for_crypto, TEMP_DOWNLOAD_FOLDER)
    elif algorithm == 'ChaCha20-Poly1305':
        success, result_message, output_file_path = encrypt_chacha20_poly1305(file_path_on_server, password_used_for_crypto, TEMP_DOWNLOAD_FOLDER)
    
    # Hapus file yang diunggah setelah diproses
    try:
        os.remove(file_path_on_server)
        print(f"DEBUG: Deleted uploaded file: {file_path_on_server}")
    except Exception as e:
        print(f"ERROR: Error deleting uploaded file {file_path_on_server}: {e}")

    # Gabungkan tipe operasi dan algoritma untuk entri riwayat
    history_type_display = f"{operation_type_base} {actual_algorithm}"

    if success:
        output_file_name = os.path.basename(output_file_path)
        download_url = url_for('download_file', filename=output_file_name)
        add_history_entry({
            'tanggal': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'tipe': history_type_display, # Sekarang mencakup algoritma
            'nama_file': original_filename,
            'password_used': password_for_history, # Sekarang kata sandi asli atau "Tidak Ada kata sandi"
            'status': 'Berhasil',
            'output_file': output_file_name
        })
        return jsonify({
            'success': True,
            'message': f'{operation_type_base} {actual_algorithm} berhasil! Siap untuk diunduh: {output_file_name}',
            'download_url': download_url
        })
    else:
        add_history_entry({
            'tanggal': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'tipe': history_type_display, # Sekarang mencakup algoritma
            'nama_file': original_filename,
            'password_used': password_for_history, # Sekarang kata sandi asli atau "Tidak Ada kata sandi"
            'status': 'Gagal: ' + result_message
        })
        return jsonify({'success': False, 'message': f'Gagal melakukan {operation_type_base.lower()} {actual_algorithm.lower()}: {result_message}'}), 500

@app.route('/api/decrypt', methods=['POST'])
def api_decrypt():
    """API untuk melakukan dekripsi file."""
    if not session.get('logged_in'):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    if 'file' not in request.files:
        return jsonify({'success': False, 'message': 'Tidak ada file yang diunggah.'}), 400

    file = request.files['file']
    password = request.form.get('password') # Ambil kata sandi sebenarnya
    algorithm = request.form.get('algorithm')

    if file.filename == '':
        return jsonify({'success': False, 'message': 'Nama file kosong.'}), 400
    
    file_ext = file.filename.rsplit('.', 1)[1].lower()
    if file_ext not in ['enc', '3des', 'chacha']:
        return jsonify({'success': False, 'message': 'Jenis file tidak diizinkan untuk didekripsi. Pastikan ini file terenkripsi (.enc, .3des, .chacha).'}), 400
            
    # KODE INI SUDAH MENANGANI KONDISI "TANPA KATA SANDI" DENGAN MENGGUNAKAN DEFAULT INTERNAL
    if not password:
        password_used_for_crypto = "_NO_PASSWORD_PROVIDED_SECURELY_INSECURE_DEFAULT_" # Untuk operasi kripto
        password_for_history = "Tidak Ada kata sandi" # Untuk tampilan riwayat
        print("WARNING: No password provided for decryption. Attempting with insecure default password for crypto operation.")
    else:
        password_used_for_crypto = password # Gunakan password asli untuk operasi kripto
        # BARIS INI SUDAH DIUBAH: Sekarang menyimpan kata sandi asli ke riwayat
        password_for_history = password # <--- UBAHAN ADA DI SINI

    if not algorithm:
        return jsonify({'success': False, 'message': 'Algoritma belum dipilih.'}), 400

    original_filename = secure_filename(file.filename)
    file_path_on_server = os.path.join(UPLOAD_FOLDER, original_filename)
    file.save(file_path_on_server)

    operation_type_base = "Dekripsi"    
    actual_algorithm = algorithm    

    success, result_message, output_file_path = False, "Algoritma tidak didukung untuk dekripsi.", None
    if algorithm == 'AES 256 CBC':
        success, result_message, output_file_path = decrypt_aes_cbc(file_path_on_server, password_used_for_crypto, TEMP_DOWNLOAD_FOLDER)
    elif algorithm == '3DES CBC':
        success, result_message, output_file_path = decrypt_3des_cbc(file_path_on_server, password_used_for_crypto, TEMP_DOWNLOAD_FOLDER)
    elif algorithm == 'ChaCha20-Poly1305':
        success, result_message, output_file_path = decrypt_chacha20_poly1305(file_path_on_server, password_used_for_crypto, TEMP_DOWNLOAD_FOLDER)
        
    try:
        os.remove(file_path_on_server)
        print(f"DEBUG: Deleted uploaded file: {file_path_on_server}")
    except Exception as e:
        print(f"ERROR: Error deleting uploaded file {file_path_on_server}: {e}")

    # Gabungkan tipe operasi dan algoritma untuk entri riwayat
    history_type_display = f"{operation_type_base} {actual_algorithm}"

    if success:
        output_file_name = os.path.basename(output_file_path)
        add_history_entry({
            'tanggal': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'tipe': history_type_display, # Sekarang mencakup algoritma
            'nama_file': original_filename,
            'password_used': password_for_history, # Sekarang kata sandi asli atau "Tidak Ada kata sandi"
            'status': 'Berhasil',
            'output_file': output_file_name
        })
        return jsonify({
            'success': True,
            'message': f'File berhasil didekripsi menggunakan {actual_algorithm}! Siap untuk diunduh: {output_file_name}',
            'download_url': url_for('download_file', filename=output_file_name)
        })
    else:
        add_history_entry({
            'tanggal': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'tipe': history_type_display, # Sekarang mencakup algoritma
            'nama_file': original_filename,
            'password_used': password_for_history, # Sekarang kata sandi asli atau "Tidak Ada kata sandi"
            'status': 'Gagal: ' + result_message
        })
        return jsonify({'success': False, 'message': f'Gagal mendekripsi file dengan {actual_algorithm}: {result_message}'}), 500

@app.route('/api/history', methods=['GET'])
def api_history():
    """API untuk mendapatkan data riwayat aktivitas dalam format JSON."""
    if not session.get('logged_in'):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401
    history = load_history()
    # Pastikan untuk mengembalikan data riwayat dalam format JSON
    return jsonify({'success': True, 'history': history})

# --- API for deleting history entry ---
@app.route('/api/history/delete', methods=['POST'])
def api_delete_history():
    """API untuk menghapus entri riwayat berdasarkan indeks."""
    if not session.get('logged_in'):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    try:
        data = request.get_json()
        index_to_delete = data.get('index_to_delete')

        if index_to_delete is None:
            return jsonify({'success': False, 'message': 'Indeks untuk dihapus tidak diberikan.'}), 400

        history = load_history()
        
        if not (0 <= index_to_delete < len(history)):
            return jsonify({'success': False, 'message': 'Indeks tidak valid.'}), 400
        
        # Remove the entry
        deleted_entry = history.pop(index_to_delete)
        save_history(history)
        print(f"DEBUG: History entry at index {index_to_delete} deleted: {deleted_entry}")

        return jsonify({'success': True, 'message': 'Entri riwayat berhasil dihapus.'})

    except Exception as e:
        print(f"ERROR: Error deleting history entry: {e}")
        return jsonify({'success': False, 'message': f'Terjadi kesalahan saat menghapus entri riwayat: {str(e)}'}), 500

@app.route('/download/<filename>')
def download_file(filename):
    """Mengizinkan pengguna mengunduh file yang diproses sementara."""
    if not session.get('logged_in'):
        return "Unauthorized", 401

    file_path = os.path.join(TEMP_DOWNLOAD_FOLDER, filename)

    # Validasi jalur file untuk mencegah Path Traversal
    if not os.path.exists(file_path) or not os.path.isfile(file_path) or \
       not os.path.commonprefix([os.path.realpath(file_path), os.path.realpath(TEMP_DOWNLOAD_FOLDER)]) == os.path.realpath(TEMP_DOWNLOAD_FOLDER):
        print(f"DEBUG: File not found or invalid path for download: {file_path}")
        return "File not found or invalid path", 404

    @after_this_request
    def remove_file(response):
        """Fungsi callback untuk menghapus file setelah diunduh."""
        try:
            os.remove(file_path)
            print(f"DEBUG: Deleted temporary file: {file_path}")
        except Exception as e:
            print(f"ERROR: Error deleting temporary file {file_path}: {e}")
        return response

    print(f"DEBUG: Sending file for download: {file_path}")
    return send_from_directory(TEMP_DOWNLOAD_FOLDER, filename, as_attachment=True)


if __name__ == '__main__':
    # Inisialisasi folder dan pengguna default saat aplikasi pertama kali dijalankan
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    os.makedirs(TEMP_DOWNLOAD_FOLDER, exist_ok=True)

    # Memuat pengguna dan riwayat sekali saat startup
    users = load_users()
    history = load_history()

    print("\n---------------------------------------------------------")
    print("Starting Flask application for Data Security Website...\n")
    print("Visit: http://127.0.0.1:5000")
    print("Default Admin Login: Username 'admin', Password 'password123'")
    print("---------------------------------------------------------\n")
    # app.run(debug=True) # Dalam produksi, set debug=False dan gunakan WSGI server
    app.run(debug=True, host='0.0.0.0', port=5000) # Menambahkan host dan port untuk akses eksternal jika diperlukan