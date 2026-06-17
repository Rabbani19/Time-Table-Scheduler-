from flask import Flask, render_template, request, jsonify, session, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
import json
import random
from datetime import datetime, timedelta
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
from genetic_algorithm import GeneticAlgorithmTimetable
import os
import io

app = Flask(__name__)
app.secret_key = 'university-scheduler-secret-2024'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///university_scheduler.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=24)

db = SQLAlchemy(app)
bcrypt = Bcrypt(app)

SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
EMAIL_ADDRESS = "yasirrabbani1925@gmail.com"
EMAIL_PASSWORD = "nvbj lqis dhtb ltcz"

class UniversityConfig:
    def __init__(self):
        self.time_slots = [
            "8:30-9:25 AM",
            "9:25-10:20 AM",
            "10:20-10:40 AM",
            "10:40-11:35 AM",
            "11:35-12:30 PM",
            "12:30-1:10 PM",
            "1:10-2:05 PM",
            "2:05-3:00 PM",
            "3:00-4:05 PM"
        ]
        self.days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
        self.break_slots = {
            "tea_break": "10:20-10:40 AM",
            "lunch_break": "12:30-1:10 PM"
        }

config = UniversityConfig()

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(60), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    department = db.Column(db.String(100), nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime, nullable=True)

class Room(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    room_number = db.Column(db.String(50), unique=True, nullable=False)
    capacity = db.Column(db.Integer, nullable=False)
    room_type = db.Column(db.String(20), nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

class FacultyAvailability(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    faculty_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    day = db.Column(db.String(20), nullable=False)
    time_slot = db.Column(db.String(20), nullable=False)
    is_available = db.Column(db.Boolean, default=True)
    faculty = db.relationship('User', backref=db.backref('availabilities', lazy=True))

class Subject(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    type = db.Column(db.String(20), nullable=False)
    hours_per_week = db.Column(db.Integer, nullable=False)
    department = db.Column(db.String(100), nullable=False)
    faculty_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    priority = db.Column(db.Integer, default=1)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    faculty = db.relationship('User', foreign_keys=[faculty_id], backref=db.backref('subjects', lazy=True))

class FacultyTimetable(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    faculty_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    department = db.Column(db.String(100), nullable=False)
    subject_code = db.Column(db.String(20), nullable=False)
    subject_name = db.Column(db.String(100), nullable=False)
    room = db.Column(db.String(50), nullable=False)
    day = db.Column(db.String(20), nullable=False)
    time_slot = db.Column(db.String(20), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    faculty = db.relationship('User', backref=db.backref('faculty_timetables', lazy=True))

class ClassTimetable(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    department = db.Column(db.String(100), nullable=False)
    year = db.Column(db.String(20), nullable=False)
    subject_code = db.Column(db.String(20), nullable=False)
    subject_name = db.Column(db.String(100), nullable=False)
    faculty_name = db.Column(db.String(100), nullable=False)
    room = db.Column(db.String(50), nullable=False)
    day = db.Column(db.String(20), nullable=False)
    time_slot = db.Column(db.String(20), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

DEPARTMENTS = [
    "Computer Science",
    "Electrical Engineering",
    "Mechanical Engineering",
    "Civil Engineering"
]

def send_email_with_pdf(receiver_email, subject, body, pdf_data, filename):
    try:
        if EMAIL_ADDRESS == "your-email@gmail.com":
            print(f"Would send PDF to: {receiver_email}")
            print(f"PDF filename: {filename}")
            return True
        msg = MIMEMultipart()
        msg['From'] = EMAIL_ADDRESS
        msg['To'] = receiver_email
        msg['Subject'] = subject
        msg.attach(MIMEText(body, 'html'))
        pdf_attachment = MIMEApplication(pdf_data, _subtype='pdf')
        pdf_attachment.add_header('Content-Disposition', f'attachment; filename={filename}')
        msg.attach(pdf_attachment)
        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls()
        server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
        server.sendmail(EMAIL_ADDRESS, receiver_email, msg.as_string())
        server.quit()
        return True
    except Exception as e:
        print(f"Error sending email: {e}")
        return False

def generate_pdf(timetable_data, faculty_name):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    elements = []
    styles = getSampleStyleSheet()
    title_style = styles['Heading1']
    title = Paragraph(f"Timetable - {faculty_name}", title_style)
    elements.append(title)
    data = [['Day', 'Time', 'Subject', 'Room', 'Department']]
    for session in timetable_data.values():
        if session['lecturer'] == faculty_name:
            data.append([
                session['day'],
                session['time_slot'],
                f"{session['subject_code']} - {session['subject_name']}",
                session['room'],
                session['department']
            ])
    if len(data) > 1:
        table = Table(data)
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 12),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        elements.append(table)
    else:
        elements.append(Paragraph("No classes scheduled", styles['Normal']))
    doc.build(elements)
    pdf_data = buffer.getvalue()
    buffer.close()
    return pdf_data

def save_timetables_to_db(timetable_data, department):
    try:
        FacultyTimetable.query.filter_by(department=department).delete()
        ClassTimetable.query.filter_by(department=department).delete()
        for session in timetable_data.values():
            faculty = User.query.filter_by(name=session['lecturer']).first()
            if faculty:
                faculty_timetable = FacultyTimetable(
                    faculty_id=faculty.id,
                    department=session['department'],
                    subject_code=session['subject_code'],
                    subject_name=session['subject_name'],
                    room=session['room'],
                    day=session['day'],
                    time_slot=session['time_slot']
                )
                db.session.add(faculty_timetable)
        for session in timetable_data.values():
            class_timetable = ClassTimetable(
                department=session['department'],
                year="Final Year",
                subject_code=session['subject_code'],
                subject_name=session['subject_name'],
                faculty_name=session['lecturer'],
                room=session['room'],
                day=session['day'],
                time_slot=session['time_slot']
            )
            db.session.add(class_timetable)
        db.session.commit()
        return True
    except Exception as e:
        print(f"Error saving timetables to database: {e}")
        db.session.rollback()
        return False

def validate_timetable_data(department):
    errors = []
    rooms = Room.query.all()
    if not rooms:
        errors.append("No rooms available. Please add rooms first.")
    faculties = User.query.filter_by(role='faculty', department=department).all()
    if not faculties:
        errors.append("No faculty members in this department. Please add faculty first.")
    subjects = Subject.query.filter_by(department=department).all()
    if not subjects:
        errors.append("No subjects in this department. Please add subjects first.")
    for subject in subjects:
        if not subject.faculty:
            errors.append(f"Subject {subject.code} has no faculty assigned.")
    return errors

def init_db():
    try:
        db.drop_all()
        db.create_all()
        print("Database tables created successfully.")
        admin_password = bcrypt.generate_password_hash('admin123').decode('utf-8')
        admin = User(
            email='admin@university.edu',
            password=admin_password,
            name='Administrator',
            role='admin',
            department=None,
            is_active=True
        )
        db.session.add(admin)
        db.session.commit()
        print("Admin user created: admin@university.edu / admin123")
        print("All other data (HODs, Faculty, Rooms, Subjects) will be added manually through the web interface.")
    except Exception as e:
        print(f"Error initializing database: {e}")
        db.session.rollback()

@app.route('/')
def landing():
    return render_template('landing.html')

@app.route('/index')
def index():
    departments_data = {}
    lecturers = []
    hods = User.query.filter_by(role='hod').all()
    for hod in hods:
        if hod.department:
            departments_data[hod.department] = {
                "hod": hod.name,
                "subjects": [],
                "preferred_rooms": []
            }
    for dept_name in departments_data.keys():
        subjects = Subject.query.filter_by(department=dept_name).all()
        for subject in subjects:
            departments_data[dept_name]["subjects"].append({
                "code": subject.code,
                "name": subject.name,
                "type": subject.type,
                "hours": subject.hours_per_week
            })
    rooms = Room.query.all()
    for dept_name in departments_data.keys():
        lab_rooms = [room.room_number for room in rooms if room.room_type == 'Lab']
        theory_rooms = [room.room_number for room in rooms if room.room_type == 'Theory']
        departments_data[dept_name]["preferred_rooms"] = lab_rooms + theory_rooms
    faculties = User.query.filter_by(role='faculty').all()
    lecturers = [faculty.name for faculty in faculties]
    return render_template('index.html', departments=departments_data, lecturers=lecturers)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        role = request.form['role']
        user = User.query.filter_by(email=email, role=role, is_active=True).first()
        if user and bcrypt.check_password_hash(user.password, password):
            session['user_id'] = user.id
            session['email'] = user.email
            session['role'] = user.role
            session['name'] = user.name
            session['department'] = user.department
            session['login_time'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            session.permanent = True
            user.last_login = datetime.utcnow()
            db.session.commit()
            if user.role == 'admin':
                return redirect(url_for('admin_dashboard'))
            elif user.role == 'hod':
                return redirect(url_for('hod_dashboard'))
            else:
                return redirect(url_for('faculty_dashboard'))
        else:
            flash('Invalid credentials!', 'danger')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        name = request.form['name']
        role = request.form['role']
        department = request.form.get('department')
        if User.query.filter_by(email=email).first():
            flash('Email already registered!', 'danger')
            return redirect(url_for('register'))
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
        user = User(
            email=email,
            password=hashed_password,
            name=name,
            role=role,
            department=department
        )
        db.session.add(user)
        db.session.commit()
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html', departments=DEPARTMENTS)

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out!', 'info')
    return redirect(url_for('landing'))

@app.before_request
def check_session():
    public_routes = ['landing', 'login', 'register', 'static', 'index']
    if request.endpoint and request.endpoint not in public_routes:
        if 'user_id' not in session:
            return redirect(url_for('login'))

@app.route('/admin/dashboard')
def admin_dashboard():
    if 'user_id' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))
    hods = User.query.filter_by(role='hod').all()
    faculties = User.query.filter_by(role='faculty').all()
    rooms = Room.query.all()
    return render_template('admin_dashboard.html', 
                         hods=hods, 
                         faculties=faculties, 
                         rooms=rooms,
                         departments=DEPARTMENTS)

@app.route('/admin/add_room', methods=['POST'])
def admin_add_room():
    if 'user_id' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'error': 'Unauthorized'})
    room_number = request.form['room_number']
    capacity = request.form['capacity']
    room_type = request.form['room_type']
    if Room.query.filter_by(room_number=room_number).first():
        flash('Room already exists!', 'danger')
        return redirect(url_for('admin_dashboard'))
    room = Room(
        room_number=room_number, 
        capacity=capacity, 
        room_type=room_type, 
        created_by=session['user_id']
    )
    db.session.add(room)
    db.session.commit()
    flash('Room added successfully!', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/hod/dashboard')
def hod_dashboard():
    if 'user_id' not in session or session['role'] != 'hod':
        return redirect(url_for('login'))
    hod_department = session.get('department', 'Computer Science')
    faculties = User.query.filter_by(role='faculty', department=hod_department).all()
    rooms = Room.query.all()
    subjects = Subject.query.filter_by(department=hod_department).all()
    faculty_timetables = FacultyTimetable.query.filter_by(department=hod_department).all()
    class_timetables = ClassTimetable.query.filter_by(department=hod_department).all()
    return render_template('hod_dashboard.html',
                         faculties=faculties,
                         rooms=rooms,
                         subjects=subjects,
                         departments=DEPARTMENTS,
                         time_slots=config.time_slots,
                         days=config.days,
                         faculty_timetables=faculty_timetables,
                         class_timetables=class_timetables,
                         break_slots=config.break_slots)

@app.route('/hod/validate_data')
def hod_validate_data():
    if 'user_id' not in session or session['role'] != 'hod':
        return jsonify({'success': False, 'error': 'Unauthorized'})
    department = session.get('department', 'Computer Science')
    errors = validate_timetable_data(department)
    return jsonify({
        'success': len(errors) == 0,
        'errors': errors,
        'department': department
    })

@app.route('/hod/add_faculty', methods=['POST'])
def hod_add_faculty():
    if 'user_id' not in session or session['role'] != 'hod':
        return jsonify({'success': False, 'error': 'Unauthorized'})
    email = request.form['email']
    password = request.form['password']
    name = request.form['name']
    department = session.get('department', 'Computer Science')
    if User.query.filter_by(email=email).first():
        flash('Email already registered!', 'danger')
        return redirect(url_for('hod_dashboard'))
    hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
    faculty = User(
        email=email, 
        password=hashed_password, 
        name=name, 
        role='faculty', 
        department=department
    )
    db.session.add(faculty)
    db.session.commit()
    flash('Faculty added successfully!', 'success')
    return redirect(url_for('hod_dashboard'))

@app.route('/hod/add_subject', methods=['POST'])
def hod_add_subject():
    if 'user_id' not in session or session['role'] != 'hod':
        return jsonify({'success': False, 'error': 'Unauthorized'})
    code = request.form['code']
    name = request.form['name']
    subject_type = request.form['type']
    hours = request.form['hours']
    faculty_id = request.form['faculty_id']
    department = session.get('department', 'Computer Science')
    if Subject.query.filter_by(code=code).first():
        flash('Subject code already exists!', 'danger')
        return redirect(url_for('hod_dashboard'))
    subject = Subject(
        code=code, 
        name=name, 
        type=subject_type, 
        hours_per_week=hours, 
        department=department,
        faculty_id=faculty_id, 
        created_by=session['user_id']
    )
    db.session.add(subject)
    db.session.commit()
    flash('Subject added successfully!', 'success')
    return redirect(url_for('hod_dashboard'))

@app.route('/hod/add_room', methods=['POST'])
def hod_add_room():
    if 'user_id' not in session or session['role'] != 'hod':
        return jsonify({'success': False, 'error': 'Unauthorized'})
    room_number = request.form['room_number']
    capacity = request.form['capacity']
    room_type = request.form['room_type']
    if Room.query.filter_by(room_number=room_number).first():
        flash('Room already exists!', 'danger')
        return redirect(url_for('hod_dashboard'))
    room = Room(
        room_number=room_number, 
        capacity=capacity, 
        room_type=room_type, 
        created_by=session['user_id']
    )
    db.session.add(room)
    db.session.commit()
    flash('Room added successfully!', 'success')
    return redirect(url_for('hod_dashboard'))

@app.route('/hod/generate_timetable', methods=['POST'])
def hod_generate_timetable():
    try:
        if 'user_id' not in session or session['role'] != 'hod':
            return jsonify({'success': False, 'error': 'Unauthorized'})
        data = request.get_json()
        department = session.get('department', 'Computer Science')
        validation_errors = validate_timetable_data(department)
        if validation_errors:
            return jsonify({'success': False, 'error': 'Data validation failed: ' + '; '.join(validation_errors)})
        rooms = [{"number": room.room_number, "type": room.room_type} for room in Room.query.all()]
        if not rooms:
            return jsonify({'success': False, 'error': 'No rooms available. Please add rooms first.'})
        faculties = User.query.filter_by(role='faculty', department=department).all()
        faculty_names = [faculty.name for faculty in faculties]
        if not faculty_names:
            return jsonify({'success': False, 'error': 'No faculty members in this department. Please add faculty first.'})
        subjects_data = []
        for subject in Subject.query.filter_by(department=department).all():
            if subject.faculty:
                subjects_data.append({
                    'code': subject.code,
                    'name': subject.name,
                    'type': subject.type,
                    'hours': int(subject.hours_per_week),
                    'priority': int(subject.priority) if subject.priority else 1,
                    'faculty': subject.faculty.name
                })
        if not subjects_data:
            return jsonify({'success': False, 'error': 'No subjects in this department. Please add subjects first.'})
        departments_for_ga = [{
            'name': department,
            'subjects': subjects_data,
            'preferred_rooms': [room['number'] for room in rooms if room['type'].lower() == 'lab'] if any(room['type'].lower() == 'lab' for room in rooms) else [room['number'] for room in rooms],
            'hod': session['name']
        }]
        population_size = int(data.get('population_size', 100))
        generations = int(data.get('generations', 500))
        mutation_rate = float(data.get('mutation_rate', 0.1))
        ga_scheduler = GeneticAlgorithmTimetable(
            population_size=population_size,
            mutation_rate=mutation_rate,
            generations=generations,
            time_slots=config.time_slots,
            days=config.days,
            rooms=rooms,
            lecturers=faculty_names,
            break_slots=list(config.break_slots.values())
        )
        best_timetable, fitness, stats = ga_scheduler.evolve(departments_for_ga, {})
        if not best_timetable:
            return jsonify({'success': False, 'error': 'Failed to generate timetable. No valid solution found.'})
        serializable_timetable = serialize_timetable(best_timetable)
        session['timetable'] = serializable_timetable
        session['fitness'] = fitness
        if not save_timetables_to_db(serializable_timetable, department):
            return jsonify({'success': False, 'error': 'Failed to save timetable to database.'})
        email_sent_count = 0
        for faculty in faculties:
            faculty_timetable = {k: v for k, v in serializable_timetable.items() if v['lecturer'] == faculty.name}
            if faculty_timetable:
                pdf_data = generate_pdf(serializable_timetable, faculty.name)
                subject = f"Timetable - {department} Department"
                body = f"""
                <html>
                    <body>
                        <h2>University Timetable</h2>
                        <p>Dear {faculty.name},</p>
                        <p>Your timetable for {department} department has been generated.</p>
                        <p>Please find the attached PDF with your schedule.</p>
                        <br>
                        <p>Best regards,<br>{session['name']}<br>HOD - {department}</p>
                    </body>
                </html>
                """
                if send_email_with_pdf(faculty.email, subject, body, pdf_data, f"timetable_{faculty.name}.pdf"):
                    email_sent_count += 1
        return jsonify({
            'success': True,
            'fitness': fitness,
            'emails_sent': email_sent_count,
            'message': f'Timetable generated successfully with {fitness:.2f}% fitness score! Emails sent to {email_sent_count} faculty members.'
        })
    except Exception as e:
        print("❌ Error in timetable generation:", str(e))
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)})

@app.route('/faculty/dashboard')
def faculty_dashboard():
    if 'user_id' not in session or session['role'] != 'faculty':
        return redirect(url_for('login'))
    faculty_id = session['user_id']
    subjects = Subject.query.filter_by(faculty_id=faculty_id).all()
    availabilities = FacultyAvailability.query.filter_by(faculty_id=faculty_id).all()
    faculty_timetable = FacultyTimetable.query.filter_by(faculty_id=faculty_id).all()
    return render_template('faculty_dashboard.html',
                         subjects=subjects,
                         availabilities=availabilities,
                         days=config.days,
                         time_slots=config.time_slots,
                         faculty_timetable=faculty_timetable,
                         break_slots=config.break_slots)

@app.route('/faculty/update_availability', methods=['POST'])
def faculty_update_availability():
    if 'user_id' not in session or session['role'] != 'faculty':
        return jsonify({'success': False, 'error': 'Unauthorized'})
    faculty_id = session['user_id']
    day = request.form['day']
    time_slot = request.form['time_slot']
    is_available = request.form['is_available'] == 'true'
    availability = FacultyAvailability.query.filter_by(
        faculty_id=faculty_id, day=day, time_slot=time_slot
    ).first()
    if availability:
        availability.is_available = is_available
    else:
        availability = FacultyAvailability(
            faculty_id=faculty_id, day=day, time_slot=time_slot, is_available=is_available
        )
        db.session.add(availability)
    db.session.commit()
    return jsonify({'success': True})

@app.route('/hod/view_faculty_timetable')
def hod_view_faculty_timetable():
    if 'user_id' not in session or session['role'] != 'hod':
        return redirect(url_for('login'))
    department = session.get('department', 'Computer Science')
    faculty_timetables = FacultyTimetable.query.filter_by(department=department).all()
    faculty_stats = {}
    for timetable in faculty_timetables:
        faculty_name = timetable.faculty.name
        if faculty_name not in faculty_stats:
            faculty_stats[faculty_name] = {'total': 0, 'theory': 0, 'lab': 0, 'hours': 0}
        faculty_stats[faculty_name]['total'] += 1
        if 'Lab' in timetable.room:
            faculty_stats[faculty_name]['lab'] += 1
        else:
            faculty_stats[faculty_name]['theory'] += 1
        faculty_stats[faculty_name]['hours'] += 1
    unique_faculties = list(set([t.faculty.name for t in faculty_timetables]))
    return render_template('faculty_timetable_view.html',
                         faculty_timetables=faculty_timetables,
                         faculty_stats=faculty_stats,
                         unique_faculties=unique_faculties,
                         days=config.days,
                         time_slots=config.time_slots,
                         break_slots=config.break_slots)

@app.route('/hod/view_class_timetable')
def hod_view_class_timetable():
    if 'user_id' not in session or session['role'] != 'hod':
        return redirect(url_for('login'))
    department = session.get('department', 'Computer Science')
    class_timetables = ClassTimetable.query.filter_by(department=department).all()
    year_stats = {}
    faculty_set = set()
    room_set = set()
    for timetable in class_timetables:
        year = timetable.year
        if year not in year_stats:
            year_stats[year] = {'total': 0, 'theory': 0, 'lab': 0}
        year_stats[year]['total'] += 1
        if 'Lab' in timetable.room:
            year_stats[year]['lab'] += 1
        else:
            year_stats[year]['theory'] += 1
        faculty_set.add(timetable.faculty_name)
        room_set.add(timetable.room)
    unique_years = list(set([t.year for t in class_timetables]))
    rooms = Room.query.all()
    return render_template(
        'class_timetable_view.html',
        class_timetables=class_timetables,
        year_stats=year_stats,
        unique_years=unique_years,
        faculty_count=len(faculty_set),
        room_count=len(room_set),
        days=config.days,
        time_slots=config.time_slots,
        break_slots=config.break_slots,
        rooms=rooms
    )

@app.route('/results')
def results():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    timetable = session.get('timetable', {})
    fitness = session.get('fitness', 0)
    return render_template('results.html',
                         timetable=timetable,
                         fitness=fitness,
                         days=config.days,
                         time_slots=config.time_slots,
                         break_slots=config.break_slots)

def serialize_timetable(timetable):
    serialized = {}
    for key, session_data in timetable.items():
        serialized[str(key)] = {
            'id': session_data['id'],
            'department': session_data['department'],
            'subject_code': session_data['subject_code'],
            'subject_name': session_data['subject_name'],
            'type': session_data['type'],
            'lecturer': session_data['lecturer'],
            'room': session_data['room'],
            'day': session_data['day'],
            'time_slot': session_data['time_slot'],
            'priority': session_data['priority']
        }
    return serialized

with app.app_context():
    init_db()

if __name__ == '__main__':
    print("🚀 Starting University Timetable Scheduler...")
    print("📧 Email configured for: yasirrabbani1925@gmail.com")
    print("🔑 Default admin login: admin@university.edu / admin123")
    print("🌐 Server will be available at: http://127.0.0.1:5000")
    app.run(debug=True, host='0.0.0.0', port=5000)