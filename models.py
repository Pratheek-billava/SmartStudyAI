from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()

class User(db.Model, UserMixin):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # 'student' or'teacher'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    owned_classrooms = db.relationship('Classroom', backref='teacher',lazy=True)
    classroom_memberships = db.relationship('ClassroomMember',backref='student', lazy=True)
    uploaded_documents = db.relationship('Document', backref='teacher',lazy=True)
    bookmarks = db.relationship('Bookmark', backref='student', lazy=True)
    reading_history = db.relationship('ReadingHistory', backref='student',lazy=True)

    def __repr__(self):
        return f"<User {self.email} ({self.role})>"


class Classroom(db.Model):
    __tablename__ = 'classrooms'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    code = db.Column(db.String(10), unique=True, nullable=False)  # e.g.,"ML2026"
    subject = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    teacher_id = db.Column(db.Integer, db.ForeignKey('users.id'),nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    members = db.relationship('ClassroomMember', backref='classroom',lazy=True, cascade='all, delete-orphan')
    documents = db.relationship('Document', backref='classroom',lazy=True, cascade='all, delete-orphan')


class ClassroomMember(db.Model):
    __tablename__ = 'classroom_members'

    id = db.Column(db.Integer, primary_key=True)
    classroom_id = db.Column(db.Integer, db.ForeignKey('classrooms.id'),nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'),nullable=False)
    joined_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Ensure a student can only join a classroom once
    __table_args__ = (db.UniqueConstraint('classroom_id', 'student_id',name='unique_classroom_student'),)


class Document(db.Model):
    __tablename__ = 'documents'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    filename = db.Column(db.String(300), nullable=False)  # stored filename in Supabase Storage
    file_url = db.Column(db.String(500), nullable=False)  # public URL from Supabase Storage
    classroom_id = db.Column(db.Integer, db.ForeignKey('classrooms.id'), nullable=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    bookmarks = db.relationship('Bookmark', backref='document', lazy=True, cascade='all, delete-orphan')
    reading_history = db.relationship('ReadingHistory', backref='document', lazy=True, cascade='all, delete-orphan')


class Bookmark(db.Model):
    __tablename__ = 'bookmarks'
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'),nullable=False)
    document_id = db.Column(db.Integer, db.ForeignKey('documents.id'),nullable=False)
    page_number = db.Column(db.Integer, nullable=False)
    note = db.Column(db.Text)  # optional personal note
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (db.UniqueConstraint('student_id', 'document_id','page_number', name='unique_bookmark'),)


class ReadingHistory(db.Model):
    __tablename__ = 'reading_history'

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'),nullable=False)
    document_id = db.Column(db.Integer, db.ForeignKey('documents.id'),nullable=False)
    last_page = db.Column(db.Integer, default=1)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow,onupdate=datetime.utcnow)

    __table_args__ = (db.UniqueConstraint('student_id', 'document_id',name='unique_reading_history'),)
