from flask import Flask, render_template, redirect, url_for, request, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from models import db, User, Classroom, ClassroomMember, Document, Bookmark, ReadingHistory
import os
import uuid
import fitz  # PyMuPDF
import google.generativeai as genai
from dotenv import load_dotenv
from supabase import create_client, Client
from werkzeug.utils import secure_filename
from datetime import datetime

load_dotenv()

# Configure Gemini
genai.configure(api_key=os.getenv('GEMINI_API_KEY'))
gemini_model = genai.GenerativeModel('gemini-3.5-flash-lite')

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'mysecretkey')

# Fix postgres:// URL format for SQLAlchemy if needed
db_url = os.getenv('DATABASE_URL')
if db_url and db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql://", 1)

app.config['SQLALCHEMY_DATABASE_URI'] = db_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# Supabase client for Storage
supabase_url = os.getenv('SUPABASE_URL')
supabase_key = os.getenv('SUPABASE_SERVICE_KEY')
supabase: Client = create_client(supabase_url, supabase_key)

# File upload settings
ALLOWED_EXTENSIONS = {'pdf'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

with app.app_context():
    db.create_all()

#------------------- ROUTES -------------------

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name")
        email = request.form.get("email")
        password = request.form.get("password")
        role = request.form.get("role")

        # Validation
        if not name or not email or not password or not role:
            flash("All fields are required!", "error")
            return redirect(url_for("register"))

        if role not in ["student", "teacher"]:
            flash("Invalid role selected!", "error")
            return redirect(url_for("register"))

        #Check if email already exists
        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            flash("Email already registered. Please login.", "error")
            return redirect(url_for("login"))

        #Hash password and create user
        hashed_password =bcrypt.generate_password_hash(password).decode('utf-8')
        new_user = User(name=name, email=email, password=hashed_password,role=role)
        db.session.add(new_user)
        db.session.commit()

        flash("Registration successful! Please login.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")

        user = User.query.filter_by(email=email).first()

        if user and bcrypt.check_password_hash(user.password, password):
            login_user(user)
            flash(f"Welcome back, {user.name}!", "success")

            # Redirect based on role
            if user.role == "teacher":
                return redirect(url_for("teacher_dashboard"))
            else:
                return redirect(url_for("student_dashboard"))
        else:
            flash("Invalid email or password.", "error")
            return redirect(url_for("login"))

    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "success")
    return redirect(url_for("home"))

@app.route("/student/dashboard")
@login_required
def student_dashboard():
    if current_user.role != "student":
        flash("Access denied. Students only.", "error")
        return redirect(url_for("home"))

    memberships = ClassroomMember.query.filter_by(student_id=current_user.id).all()

    # Count total documents across all joined classrooms
    total_documents = 0
    for m in memberships:
        total_documents += Document.query.filter_by(classroom_id=m.classroom_id).count()

    return render_template("student_dashboard.html",
                          user=current_user,
                          memberships=memberships,
                          total_documents=total_documents)

def _get_teacher_classroom_stats(teacher_id):
    """Return classrooms, total enrolled students, and total uploaded documents for a teacher."""
    classrooms = Classroom.query.filter_by(teacher_id=teacher_id).all()
    total_students = 0
    total_documents = 0
    for c in classrooms:
        total_students += ClassroomMember.query.filter_by(classroom_id=c.id).count()
        total_documents += Document.query.filter_by(classroom_id=c.id).count()
    return classrooms, total_students, total_documents

@app.route("/teacher/dashboard")
@login_required
def teacher_dashboard():
    if current_user.role != "teacher":
        flash("Access denied. Teachers only.", "error")
        return redirect(url_for("home"))

    classrooms, total_students, total_documents = _get_teacher_classroom_stats(current_user.id)

    return render_template(
        "teacher_dashboard.html",
        user=current_user,
        classrooms=classrooms,
        total_students=total_students,
        total_documents=total_documents,
    )

@app.route("/teacher/classroom/create", methods=["GET", "POST"])
@login_required
def create_classroom():
    if current_user.role != "teacher":
        flash("Access denied.", "error")
        return redirect(url_for("home"))

    if request.method == "POST":
        name = request.form.get("name")
        subject = request.form.get("subject")
        description = request.form.get("description")

        if not name or not subject:
            flash("Classroom name and subject are required!", "error")
            return redirect(url_for("create_classroom"))

        # Generate unique classroom code
        code = str(uuid.uuid4())[:8].upper()

        classroom = Classroom(
            name=name,
            code=code,
            subject=subject,
            description=description,
            teacher_id=current_user.id)
        db.session.add(classroom)
        db.session.commit()

        flash(f"Classroom created! Your classroom code: {code}","success")
        return redirect(url_for("teacher_classrooms"))

    return render_template("create_classroom.html")

@app.route("/teacher/classrooms")
@login_required
def teacher_classrooms():
    if current_user.role != "teacher":
        flash("Access denied.", "error")
        return redirect(url_for("home"))

    classrooms, total_students, total_documents = _get_teacher_classroom_stats(current_user.id)

    return render_template("teacher_classrooms.html",
                          classrooms=classrooms,
                          total_students=total_students,
                          total_documents=total_documents)

@app.route("/teacher/classroom/<int:classroom_id>")
@login_required
def teacher_classroom_detail(classroom_id):
    if current_user.role != "teacher":
        flash("Access denied.", "error")
        return redirect(url_for("home"))

    classroom = Classroom.query.filter_by(id=classroom_id,teacher_id=current_user.id).first_or_404()
    members =ClassroomMember.query.filter_by(classroom_id=classroom_id).all()
    documents = Document.query.filter_by(classroom_id=classroom_id).all()

    return render_template("teacher_classroom_detail.html",classroom=classroom, members=members,documents=documents)

@app.route("/student/classroom/join", methods=["GET", "POST"])
@login_required
def join_classroom():
    if current_user.role != "student":
        flash("Access denied.", "error")
        return redirect(url_for("home"))

    if request.method == "POST":
        code = request.form.get("code", "").strip().upper()

        if not code:
            flash("Please enter a classroom code!", "error")
            return redirect(url_for("join_classroom"))

        classroom = Classroom.query.filter_by(code=code).first()

        if not classroom:
            flash("Invalid classroom code!", "error")
            return redirect(url_for("join_classroom"))

        # Check if already a member
        existing = ClassroomMember.query.filter_by(classroom_id=classroom.id, student_id=current_user.id).first()

        if existing:
            flash("You're already a member of this classroom!", "success")
            return redirect(url_for("student_classrooms"))

        # Add student to classroom
        member = ClassroomMember(classroom_id=classroom.id,student_id=current_user.id)
        db.session.add(member)
        db.session.commit()

        flash(f"Joined '{classroom.name}' successfully!", "success")
        return redirect(url_for("student_classrooms"))

    return render_template("join_classroom.html")

@app.route("/student/classrooms")
@login_required
def student_classrooms():
    if current_user.role != "student":
        flash("Access denied.", "error")
        return redirect(url_for("home"))

    memberships =ClassroomMember.query.filter_by(student_id=current_user.id).all()
    return render_template("student_classrooms.html",memberships=memberships)


# ------------------- DOCUMENT ROUTES -------------------

@app.route("/teacher/classroom/<int:classroom_id>/upload", methods=["GET", "POST"])
@login_required
def upload_document(classroom_id):
    if current_user.role != "teacher":
        flash("Access denied.", "error")
        return redirect(url_for("home"))

    classroom = Classroom.query.filter_by(id=classroom_id, teacher_id=current_user.id).first_or_404()

    if request.method == "POST":
        title = request.form.get("title")
        description = request.form.get("description")
        file = request.files.get("file")

        if not title or not file or file.filename == '':
            flash("Title and PDF file are required!", "error")
            return redirect(url_for("upload_document", classroom_id=classroom_id))

        if not allowed_file(file.filename):
            flash("Only PDF files are allowed!", "error")
            return redirect(url_for("upload_document", classroom_id=classroom_id))

        # Generate unique filename
        original_filename = secure_filename(file.filename)
        unique_filename = f"{uuid.uuid4().hex}_{original_filename}"

        # Upload to Supabase Storage
        try:
            file_bytes = file.read()
            supabase.storage.from_('documents').upload(
                path=unique_filename,
                file=file_bytes,
                file_options={"content-type": "application/pdf"}
            )

            # Get public URL
            file_url = supabase.storage.from_('documents').get_public_url(unique_filename)

            # Save to database
            document = Document(
                title=title,
                description=description,
                filename=unique_filename,
                file_url=file_url,
                classroom_id=classroom_id,
                teacher_id=current_user.id
            )
            db.session.add(document)
            db.session.commit()

            flash("Document uploaded successfully!", "success")
            return redirect(url_for("teacher_classroom_detail", classroom_id=classroom_id))

        except Exception as e:
            flash(f"Upload failed: {str(e)}", "error")
            return redirect(url_for("upload_document", classroom_id=classroom_id))

    return render_template("upload_document.html", classroom=classroom)

@app.route("/student/classroom/<int:classroom_id>")
@login_required
def student_classroom_detail(classroom_id):
    if current_user.role != "student":
        flash("Access denied.", "error")
        return redirect(url_for("home"))

    # Check if student is member
    membership = ClassroomMember.query.filter_by(
        classroom_id=classroom_id, student_id=current_user.id
    ).first_or_404()

    classroom = membership.classroom
    documents = Document.query.filter_by(classroom_id=classroom_id).all()

    return render_template("student_classroom_detail.html", classroom=classroom, documents=documents)

@app.route("/document/<int:document_id>")
@login_required
def view_document(document_id):
    document = Document.query.get_or_404(document_id)

    # Check access: teacher who uploaded, or student in classroom
    has_access = False
    if current_user.role == "teacher" and document.teacher_id == current_user.id:
        has_access = True
    elif current_user.role == "student":
        membership = ClassroomMember.query.filter_by(
            classroom_id=document.classroom_id, student_id=current_user.id
        ).first()
        if membership:
            has_access = True

    if not has_access:
        flash("Access denied.", "error")
        return redirect(url_for("home"))

    return render_template("view_document.html", document=document)

@app.route("/document/<int:document_id>/delete", methods=["POST"])
@login_required
def delete_document(document_id):
    if current_user.role != "teacher":
        flash("Access denied.", "error")
        return redirect(url_for("home"))

    document = Document.query.filter_by(id=document_id, teacher_id=current_user.id).first_or_404()
    classroom_id = document.classroom_id

    # Delete from Supabase Storage
    try:
        supabase.storage.from_('documents').remove([document.filename])
    except:
        pass  # Continue even if storage delete fails

    # Delete from database
    db.session.delete(document)
    db.session.commit()

    flash("Document deleted!", "success")
    return redirect(url_for("teacher_classroom_detail", classroom_id=classroom_id))


# ------------------- BOOKMARK & READING HISTORY ROUTES -------------------

@app.route("/document/<int:document_id>/bookmark", methods=["POST"])
@login_required
def add_bookmark(document_id):
    if current_user.role != "student":
        return jsonify({"error": "Access denied"}), 403

    document = Document.query.get_or_404(document_id)

    # Check access
    membership = ClassroomMember.query.filter_by(
        classroom_id=document.classroom_id, student_id=current_user.id
    ).first()
    if not membership:
        return jsonify({"error": "Access denied"}), 403

    data = request.get_json()
    page_number = data.get("page_number")
    note = data.get("note", "")

    if not page_number:
        return jsonify({"error": "Page number required"}), 400

    # Check if bookmark already exists
    existing = Bookmark.query.filter_by(
        student_id=current_user.id,
        document_id=document_id,
        page_number=page_number
    ).first()

    if existing:
        existing.note = note
        db.session.commit()
        return jsonify({"message": "Bookmark updated", "bookmark_id": existing.id})

    bookmark = Bookmark(
        student_id=current_user.id,
        document_id=document_id,
        page_number=page_number,
        note=note
    )
    db.session.add(bookmark)
    db.session.commit()

    return jsonify({"message": "Bookmark added", "bookmark_id": bookmark.id})

@app.route("/document/<int:document_id>/bookmarks")
@login_required
def get_bookmarks(document_id):
    if current_user.role != "student":
        return jsonify({"error": "Access denied"}), 403

    document = Document.query.get_or_404(document_id)

    # Check access
    membership = ClassroomMember.query.filter_by(
        classroom_id=document.classroom_id, student_id=current_user.id
    ).first()
    if not membership:
        return jsonify({"error": "Access denied"}), 403

    bookmarks = Bookmark.query.filter_by(
        student_id=current_user.id,
        document_id=document_id
    ).order_by(Bookmark.page_number).all()

    return jsonify({
        "bookmarks": [
            {
                "id": b.id,
                "page_number": b.page_number,
                "note": b.note,
                "created_at": b.created_at.strftime('%d %b %Y %I:%M %p')
            }
            for b in bookmarks
        ]
    })

@app.route("/document/<int:document_id>/reading-progress", methods=["POST"])
@login_required
def update_reading_progress(document_id):
    if current_user.role != "student":
        return jsonify({"error": "Access denied"}), 403

    document = Document.query.get_or_404(document_id)

    # Check access
    membership = ClassroomMember.query.filter_by(
        classroom_id=document.classroom_id, student_id=current_user.id
    ).first()
    if not membership:
        return jsonify({"error": "Access denied"}), 403

    data = request.get_json()
    last_page = data.get("last_page", 1)

    history = ReadingHistory.query.filter_by(
        student_id=current_user.id,
        document_id=document_id
    ).first()

    if history:
        history.last_page = last_page
        history.updated_at = datetime.utcnow()
    else:
        history = ReadingHistory(
            student_id=current_user.id,
            document_id=document_id,
            last_page=last_page
        )
        db.session.add(history)

    db.session.commit()
    return jsonify({"message": "Progress saved", "last_page": last_page})

@app.route("/document/<int:document_id>/reading-progress")
@login_required
def get_reading_progress(document_id):
    if current_user.role != "student":
        return jsonify({"error": "Access denied"}), 403

    document = Document.query.get_or_404(document_id)

    # Check access
    membership = ClassroomMember.query.filter_by(
        classroom_id=document.classroom_id, student_id=current_user.id
    ).first()
    if not membership:
        return jsonify({"error": "Access denied"}), 403

    history = ReadingHistory.query.filter_by(
        student_id=current_user.id,
        document_id=document_id
    ).first()

    return jsonify({
        "last_page": history.last_page if history else 1
    })

@app.route("/student/bookmarks")
@login_required
def student_bookmarks():
    if current_user.role != "student":
        flash("Access denied.", "error")
        return redirect(url_for("home"))

    bookmarks = Bookmark.query.filter_by(student_id=current_user.id).order_by(Bookmark.created_at.desc()).all()
    return render_template("student_bookmarks.html", bookmarks=bookmarks)


# ------------------- AI ROUTES -------------------

def extract_text_from_pdf(pdf_url):
    """Download PDF from Supabase and extract text using PyMuPDF"""
    import requests
    try:
        response = requests.get(pdf_url)
        if response.status_code != 200:
            return None

        pdf_data = response.content
        doc = fitz.open(stream=pdf_data, filetype="pdf")
        text = ""
        for page in doc:
            text += page.get_text()
        doc.close()
        return text
    except Exception as e:
        print(f"PDF extraction error: {e}")
        return None

@app.route("/document/<int:document_id>/summarize")
@login_required
def summarize_document(document_id):
    document = Document.query.get_or_404(document_id)

    # Check access
    has_access = False
    if current_user.role == "teacher" and document.teacher_id == current_user.id:
        has_access = True
    elif current_user.role == "student":
        membership = ClassroomMember.query.filter_by(
            classroom_id=document.classroom_id, student_id=current_user.id
        ).first()
        if membership:
            has_access = True

    if not has_access:
        return jsonify({"error": "Access denied"}), 403

    # Extract text from PDF
    text = extract_text_from_pdf(document.file_url)
    if not text:
        return jsonify({"error": "Could not extract text from PDF"}), 500

    # Truncate if too long (Gemini has token limits)
    if len(text) > 30000:
        text = text[:30000]

    try:
        prompt = f"""
        Summarize the following document for a student. Provide:
        1. A brief overview (2-3 sentences)
        2. Key topics covered (bullet points)
        3. Important concepts/definitions

        Document title: {document.title}
        Document content:
        {text}
        """

        response = gemini_model.generate_content(prompt)
        return jsonify({"summary": response.text})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/document/<int:document_id>/ask", methods=["POST"])
@login_required
def ask_document(document_id):
    document = Document.query.get_or_404(document_id)

    # Check access
    has_access = False
    if current_user.role == "teacher" and document.teacher_id == current_user.id:
        has_access = True
    elif current_user.role == "student":
        membership = ClassroomMember.query.filter_by(
            classroom_id=document.classroom_id, student_id=current_user.id
        ).first()
        if membership:
            has_access = True

    if not has_access:
        return jsonify({"error": "Access denied"}), 403

    data = request.get_json()
    question = data.get("question", "").strip()

    if not question:
        return jsonify({"error": "Question is required"}), 400

    # Extract text from PDF
    text = extract_text_from_pdf(document.file_url)
    if not text:
        return jsonify({"error": "Could not extract text from PDF"}), 500

    # Truncate if too long
    if len(text) > 30000:
        text = text[:30000]

    try:
        prompt = f"""
        You are an AI study assistant. Answer the student's question based ONLY on the document content provided.
        If the answer is not in the document, say "I couldn't find information about this in the document."

        Document title: {document.title}
        Document content:
        {text}

        Student's question: {question}
        """

        response = gemini_model.generate_content(prompt)
        return jsonify({"answer": response.text})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/document/<int:document_id>/generate-test")
@login_required
def generate_test(document_id):
    document = Document.query.get_or_404(document_id)

    # Check access
    has_access = False
    if current_user.role == "teacher" and document.teacher_id == current_user.id:
        has_access = True
    elif current_user.role == "student":
        membership = ClassroomMember.query.filter_by(
            classroom_id=document.classroom_id, student_id=current_user.id
        ).first()
        if membership:
            has_access = True

    if not has_access:
        return jsonify({"error": "Access denied"}), 403

    # Extract text from PDF
    text = extract_text_from_pdf(document.file_url)
    if not text:
        return jsonify({"error": "Could not extract text from PDF"}), 500

    # Truncate if too long
    if len(text) > 30000:
        text = text[:30000]

    try:
        prompt = f"""
        Generate a practice test from the following document content.
        Create 5 multiple choice questions with 4 options each (A, B, C, D).
        For each question, provide the correct answer and a brief explanation.

        Return the response in this JSON format:
        {{
            "questions": [
                {{
                    "question": "Question text?",
                    "options": {{"A": "Option A", "B": "Option B", "C": "Option C", "D": "Option D"}},
                    "correct_answer": "A",
                    "explanation": "Explanation of why this is correct"
                }}
            ]
        }}

        Document title: {document.title}
        Document content:
        {text}
        """

        response = gemini_model.generate_content(prompt)

        # Try to parse JSON from response
        import json
        try:
            # Extract JSON from response (in case there's extra text)
            response_text = response.text
            if "```json" in response_text:
                response_text = response_text.split("```json")[1].split("```")[0]
            elif "```" in response_text:
                response_text = response_text.split("```")[1]

            test_data = json.loads(response_text.strip())
            return jsonify(test_data)
        except json.JSONDecodeError:
            return jsonify({"error": "Failed to parse test generation", "raw": response.text}), 500

    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(debug=True)
