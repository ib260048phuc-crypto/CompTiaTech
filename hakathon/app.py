import base64
import csv
from datetime import datetime
import io
import os
import random
import string
from functools import wraps
from flask import (
    Flask,
    Response,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_mail import Mail, Message
import qrcode
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = 'super_secret_key_japan_it_college'

# ================= CẤU HÌNH FLASK-MAIL (SMTP GMAIL) =================
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = (
    'your_email@gmail.com'  # Thay bằng Email Gmail gửi đi của bạn
)
app.config['MAIL_PASSWORD'] = (
    'xxxx xxxx xxxx xxxx'  # Mật khẩu ứng dụng (App Password) 16 ký tự của Google
)
app.config['MAIL_DEFAULT_SENDER'] = (
    'Japan IT College',
    'your_email@gmail.com',
)

mail = Mail(app)

UPLOAD_FOLDER = os.path.join('static', 'uploads')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'pdf'}


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


# Hàm tạo mật khẩu ngẫu nhiên cho học sinh mới (8 ký tự chữ và số)
def generate_student_password(length=8):
    chars = string.ascii_letters + string.digits
    return ''.join(random.choice(chars) for _ in range(length))


# Hàm sinh ảnh mã QR (dạng Base64 để gửi qua Email hoặc hiển thị web)
def generate_qr_base64(data):
    qr = qrcode.QRCode(version=1, box_size=8, border=2)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color='black', back_color='white')

    buffered = io.BytesIO()
    img.save(buffered, format='PNG')
    return base64.b64encode(buffered.getvalue()).decode('utf-8')


# Cơ sở dữ liệu tài khoản hệ thống (Hệ thống phân quyền)
users_db = {
    'admin': {
        'password': 'K9#mX2$pL8!vN',
        'role': 'admin',
        'name': 'Quản trị viên Hệ thống',
    },
    'manager': {
        'password': 'R7#qW3$kL9p',
        'role': 'manager',
        'name': 'Quản lý Giáo vụ',
    },
    'teacher': {
        'password': 'T5#mV8$xK2',
        'role': 'teacher',
        'name': 'Giảng viên',
    },
    'ST001': {
        'password': 'St8#mX2p',
        'role': 'student',
        'name': 'Yamada Taro',
        'student_id': 'ST001',
    },
    'ST002': {
        'password': 'St8#vN9q',
        'role': 'student',
        'name': 'Nguyen Van A',
        'student_id': 'ST002',
    },
}

# Cơ sở dữ liệu học sinh (Bổ sung thêm trường 'email')
students_db = [
    {
        'id': 'ST001',
        'name': 'Yamada Taro',
        'email': 'yamada@example.com',
        'nationality': 'Japan',
        'language_school': 'Tokyo Japanese Academy',
        'phone': '080-1234-5678',
        'address': 'Tokyo, Shinjuku',
        'oc_status': '参加済み / Attended',
        'oc_date': '2026-09-30 14:00',
        'nyugaku_status': '完了 / Completed',
        'student_info_img': '',
        'tuition_status': '完了 / Paid',
        'tuition_amount': '800,000',
        'tuition_img': '',
    },
    {
        'id': 'ST002',
        'name': 'Nguyen Van A',
        'email': 'nguyenvana@example.com',
        'nationality': 'Vietnam',
        'language_school': 'Nhập học từ Việt Nam (Direct from Vietnam)',
        'phone': '+84-912-345-678',
        'address': 'Hanoi, Vietnam',
        'oc_status': '未参加 / Not Attended',
        'oc_date': '',
        'nyugaku_status': '処理中 / In Progress',
        'student_info_img': '',
        'tuition_status': '一部納付 / Partially Paid',
        'tuition_amount': '400,000',
        'tuition_img': '',
    },
]


# Decorator kiểm tra đăng nhập
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)

    return decorated_function


# Decorator kiểm tra quyền hạn
def roles_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if session.get('role') not in roles:
                return 'Bạn không có quyền truy cập vào chức năng này!', 403
            return f(*args, **kwargs)

        return decorated_function

    return decorator


@app.route('/')
def login():
    return render_template('login.html')


@app.route('/login_process', methods=['POST'])
def login_process():
    account = request.form.get('account', '').strip()
    password = request.form.get('password', '').strip()

    user = users_db.get(account)
    if user and user['password'] == password:
        session['user'] = account
        session['role'] = user['role']
        session['name'] = user['name']

        if user['role'] == 'student':
            session['student_id'] = user['student_id']
            return redirect(url_for('student_profile'))

        return redirect(url_for('dashboard'))

    return render_template('login.html', error=True)


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


@app.route('/dashboard')
@login_required
@roles_required('admin', 'manager', 'teacher')
def dashboard():
    return render_template(
        'dashboard.html', user_name=session.get('name'), role=session.get('role')
    )


# TRANG CÁ NHÂN HỌC SINH (Kèm hiển thị mã QR trực tiếp)
@app.route('/student-profile')
@login_required
@roles_required('student')
def student_profile():
    student_id = session.get('student_id')
    student = next((s for s in students_db if s['id'] == student_id), None)
    if not student:
        return 'Dữ liệu không tồn tại', 404

    # Tạo mã QR dạng Base64 cho trang cá nhân
    qr_base64 = generate_qr_base64(student_id)
    return render_template(
        'student_profile.html', student=student, qr_base64=qr_base64
    )


# 1. ĐĂNG KÝ HỌC SINH, ĐIỀN EMAIL, TẠO ACC & GỬI TỰ ĐỘNG QR QUA MAIL
@app.route('/register-student', methods=['GET', 'POST'])
@login_required
@roles_required('admin')
def register_student():
    created_acc_info = None

    if request.method == 'POST':
        student_id = request.form.get('student_id').strip()
        student_name = request.form.get('student_name').strip()
        student_email = request.form.get('student_email', '').strip()
        nationality = request.form.get('nationality').strip()
        school_type = request.form.get('school_type')
        language_school = request.form.get('language_school', '').strip()
        phone = request.form.get('phone').strip()
        address = request.form.get('address').strip()

        final_school = (
            'Nhập học từ Việt Nam (Direct from Vietnam)'
            if school_type == 'vietnam'
            else language_school
        )

        existing = next((s for s in students_db if s['id'] == student_id), None)
        if existing:
            existing.update({
                'name': student_name,
                'email': student_email,
                'nationality': nationality,
                'language_school': final_school,
                'phone': phone,
                'address': address,
            })
        else:
            students_db.append({
                'id': student_id,
                'name': student_name,
                'email': student_email,
                'nationality': nationality,
                'language_school': final_school,
                'phone': phone,
                'address': address,
                'oc_status': '未参加 / Not Attended',
                'oc_date': '',
                'nyugaku_status': '未提出 / Not Submitted',
                'student_info_img': '',
                'tuition_status': '未納 / Unpaid',
                'tuition_amount': '0',
                'tuition_img': '',
            })

        # TỰ ĐỘNG TẠO TÀI KHOẢN ĐĂNG NHẬP CHO HỌC SINH
        if student_id not in users_db:
            generated_pass = generate_student_password(8)
            users_db[student_id] = {
                'password': generated_pass,
                'role': 'student',
                'name': student_name,
                'student_id': student_id,
            }

            # GỬI EMAIL CHỨA TÀI KHOẢN & MÃ QR CHO HỌC SINH
            if student_email:
                try:
                    qr_b64 = generate_qr_base64(student_id)
                    msg = Message(
                        subject='【Open Campus】Xác nhận đăng ký & Tài khoản học sinh',
                        recipients=[student_email],
                    )
                    msg.html = f"""
                    <h2>Kính gửi {student_name} 様,</h2>
                    <p>Cảm ơn bạn đã đăng ký tham gia chương trình. Dưới đây là thông tin tài khoản đăng nhập của bạn:</p>
                    <ul>
                        <li><b>Tài khoản (ID):</b> {student_id}</li>
                        <li><b>Mật khẩu:</b> {generated_pass}</li>
                    </ul>
                    <p>Mã QR xác nhận tham gia Open Campus của bạn:</p>
                    <div style="margin: 15px 0;">
                        <img src="data:image/png;base64,{qr_b64}" alt="Open Campus QR Code" style="width: 180px; height: 180px; border: 1px solid #ccc; padding: 5px;"/>
                    </div>
                    <p><i>Vui lòng giữ mã QR này trên điện thoại để giáo viên quét điểm danh khi đến trường.</i></p>
                    """
                    mail.send(msg)
                except Exception as e:
                    print('Lỗi gửi mail:', e)

            created_acc_info = {
                'student_id': student_id,
                'password': generated_pass,
                'email': student_email,
            }

    return render_template(
        'register_student.html',
        students=students_db,
        created_acc_info=created_acc_info,
        user_role=session.get('role'),
    )


# API XỬ LÝ QUÉT MÃ QR ĐIỂM DANH TỰ ĐỘNG (Dành cho Giáo viên)
@app.route('/api/scan-qr-oc', methods=['POST'])
@login_required
@roles_required('admin', 'manager', 'teacher')
def scan_qr_oc():
    data = request.get_json() or {}
    student_id = data.get('student_id', '').strip()

    student = next((s for s in students_db if s['id'] == student_id), None)
    if not student:
        return (
            jsonify({
                'success': False,
                'message': 'Không tìm thấy thông tin học sinh!',
            }),
            404,
        )

    # Tự động lấy thời gian hệ thống hiện tại
    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    student['oc_status'] = '参加済み / Attended'
    student['oc_date'] = now_str

    return jsonify({
        'success': True,
        'message': f'Điểm danh thành công: {student["name"]}',
        'student_name': student['name'],
        'scan_time': now_str,
    })


# 2. XỬ LÝ OPEN CAMPUS
@app.route('/open-campus', methods=['GET', 'POST'])
@login_required
@roles_required('admin', 'manager', 'teacher')
def open_campus():
    search_query = request.args.get('search', '').strip().lower()

    if request.method == 'POST':
        if session.get('role') not in ['admin']:
            return 'Chỉ Admin mới có quyền cập nhật dữ liệu thủ công!', 403

        student_id = request.form.get('student_id').strip()
        student_name = request.form.get('student_name').strip()
        oc_status = request.form.get('oc_status')
        oc_date = request.form.get('oc_date', '')

        existing = next((s for s in students_db if s['id'] == student_id), None)
        if existing:
            existing['name'] = student_name
            existing['oc_status'] = oc_status
            existing['oc_date'] = oc_date

        return redirect(url_for('open_campus'))

    filtered_students = (
        [
            s
            for s in students_db
            if search_query in s['id'].lower()
            or search_query in s['name'].lower()
        ]
        if search_query
        else students_db
    )
    return render_template(
        'open_campus.html',
        students=filtered_students,
        search_query=search_query,
        user_role=session.get('role'),
    )


# BỔ SUNG: CẬP NHẬT ĐIỂM DANH OPEN CAMPUS THỦ CÔNG TỪ MODAL
@app.route('/update-oc-check', methods=['POST'])
@login_required
@roles_required('admin', 'manager', 'teacher')
def update_oc_check():
    student_id = request.form.get('student_id')
    attended = request.form.get('attended_check')
    oc_date = request.form.get('oc_date', '')

    student = next((s for s in students_db if s['id'] == student_id), None)
    if student:
        student['oc_status'] = (
            '参加済み / Attended' if attended else '未参加 / Not Attended'
        )
        student['oc_date'] = oc_date

    return redirect(url_for('open_campus'))


# BỔ SUNG: XUẤT CSV DANH SÁCH OPEN CAMPUS
@app.route('/export-oc-csv')
@login_required
@roles_required('admin', 'manager', 'teacher')
def export_oc_csv():
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Student ID', 'Name', 'OC Status', 'OC Date'])
    for s in students_db:
        writer.writerow(
            [s['id'], s['name'], s.get('oc_status', ''), s.get('oc_date', '')]
        )

    return Response(
        output.getvalue().encode('utf-8-sig'),  # UTF-8 BOM để mở Excel không lỗi font tiếng Nhật/Việt
        mimetype='text/csv',
        headers={
            'Content-Disposition': 'attachment;filename=open_campus_list.csv'
        },
    )


# 3. QUẢN LÝ NHẬP HỌC & HỌC PHÍ
@app.route('/nyugaku', methods=['GET'])
@login_required
@roles_required('admin', 'manager', 'teacher')
def nyugaku():
    search_query = request.args.get('search', '').strip().lower()
    filtered_students = (
        [
            s
            for s in students_db
            if search_query in s['id'].lower()
            or search_query in s['name'].lower()
        ]
        if search_query
        else students_db
    )
    return render_template(
        'nyugaku.html',
        students=filtered_students,
        search_query=search_query,
        user_role=session.get('role'),
    )


# BỔ SUNG: CẬP NHẬT HỒ SƠ/ẢNH THÔNG TIN SINH VIÊN (TAB 1 NYUGAKU)
@app.route('/update-student-info', methods=['POST'])
@login_required
@roles_required('admin')
def update_student_info():
    student_id = request.form.get('student_id')
    nyugaku_status = request.form.get('nyugaku_status')
    info_file = request.files.get('student_info_img')

    student = next((s for s in students_db if s['id'] == student_id), None)
    if student:
        student['nyugaku_status'] = nyugaku_status
        if info_file and info_file.filename and allowed_file(info_file.filename):
            fname = secure_filename(f'info_{student_id}_{info_file.filename}')
            info_file.save(os.path.join(app.config['UPLOAD_FOLDER'], fname))
            student['student_info_img'] = fname

    return redirect(url_for('nyugaku'))


@app.route('/update-tuition-info', methods=['POST'])
@login_required
@roles_required('admin')
def update_tuition_info():
    student_id = request.form.get('student_id')
    tuition_status = request.form.get('tuition_status')
    tuition_amount = request.form.get('tuition_amount', '0').strip()
    tuition_file = request.files.get('tuition_img')

    student = next((s for s in students_db if s['id'] == student_id), None)
    if student:
        student['tuition_status'] = tuition_status
        student['tuition_amount'] = tuition_amount
        if (
            tuition_file
            and tuition_file.filename
            and allowed_file(tuition_file.filename)
        ):
            fname = secure_filename(f'tuition_{student_id}_{tuition_file.filename}')
            tuition_file.save(os.path.join(app.config['UPLOAD_FOLDER'], fname))
            student['tuition_img'] = fname

    return redirect(url_for('nyugaku'))


# IN ẤN GIẤY TỜ
@app.route('/print-tuition-certificate/<student_id>')
@login_required
def print_tuition_certificate(student_id):
    if (
        session.get('role') == 'student'
        and session.get('student_id') != student_id
    ):
        return 'Bạn không có quyền xem chứng nhận này!', 403

    student = next((s for s in students_db if s['id'] == student_id), None)
    if not student:
        return 'Student not found', 404
    return render_template('tuition_certificate.html', student=student)


# BỔ SUNG: IN GIẤY PHÉP NHẬP HỌC
@app.route('/print-admission-certificate/<student_id>')
@login_required
def print_admission_certificate(student_id):
    if (
        session.get('role') == 'student'
        and session.get('student_id') != student_id
    ):
        return 'Bạn không có quyền xem chứng nhận này!', 403

    student = next((s for s in students_db if s['id'] == student_id), None)
    if not student:
        return 'Student not found', 404
    return render_template('admission_certificate.html', student=student)


# BỔ SUNG: IN GIẤY THAM GIA OPEN CAMPUS
@app.route('/print-oc-certificate/<student_id>')
@login_required
def print_oc_certificate(student_id):
    if (
        session.get('role') == 'student'
        and session.get('student_id') != student_id
    ):
        return 'Bạn không có quyền xem chứng nhận này!', 403

    student = next((s for s in students_db if s['id'] == student_id), None)
    if not student:
        return 'Student not found', 404
    return render_template('oc_certificate.html', student=student)


# BỔ SUNG: KHỞI TẠO ẢNH QR CODE TRỰC TIẾP
@app.route('/generate-qr/<student_id>')
def generate_qr_route(student_id):
    qr_b64 = generate_qr_base64(student_id)
    qr_bytes = base64.b64decode(qr_b64)
    return Response(qr_bytes, mimetype='image/png')


if __name__ == '__main__':
    app.run(debug=True)