from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class Room(db.Model):
    __tablename__ = 'rooms'
    id = db.Column(db.Integer, primary_key=True)
    room_number = db.Column(db.String(10), unique=True, nullable=False)
    room_type = db.Column(db.String(20), nullable=False)  # single/double/triple
    floor = db.Column(db.Integer, nullable=False)
    block = db.Column(db.String(5), nullable=False)
    ac = db.Column(db.Boolean, default=False)
    capacity = db.Column(db.Integer, nullable=False)
    occupied = db.Column(db.Integer, default=0)
    allocations = db.relationship('Allocation', backref='room', lazy=True)

    def to_dict(self):
        return {
            'id': self.id,
            'room_number': self.room_number,
            'room_type': self.room_type,
            'floor': self.floor,
            'block': self.block,
            'ac': self.ac,
            'capacity': self.capacity,
            'occupied': self.occupied,
            'available_slots': self.capacity - self.occupied,
            'status': 'available' if self.occupied < self.capacity else 'full'
        }

class Student(db.Model):
    __tablename__ = 'students'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    student_id = db.Column(db.String(20), unique=True, nullable=False)
    gender = db.Column(db.String(10), nullable=False)
    course = db.Column(db.String(50), nullable=False)
    year = db.Column(db.Integer, nullable=False)
    preferences = db.Column(db.Text, default='')
    registered_at = db.Column(db.DateTime, default=datetime.utcnow)
    allocations = db.relationship('Allocation', backref='student', lazy=True)

    def to_dict(self):
        active_alloc = next((a for a in self.allocations if a.active), None)
        return {
            'id': self.id,
            'name': self.name,
            'student_id': self.student_id,
            'gender': self.gender,
            'course': self.course,
            'year': self.year,
            'preferences': self.preferences,
            'registered_at': self.registered_at.isoformat(),
            'allocated_room': active_alloc.room.room_number if active_alloc else None
        }

class Allocation(db.Model):
    __tablename__ = 'allocations'
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    room_id = db.Column(db.Integer, db.ForeignKey('rooms.id'), nullable=False)
    allocated_at = db.Column(db.DateTime, default=datetime.utcnow)
    active = db.Column(db.Boolean, default=True)

    def to_dict(self):
        return {
            'id': self.id,
            'student_id': self.student.student_id,
            'student_name': self.student.name,
            'room_number': self.room.room_number,
            'room_type': self.room.room_type,
            'block': self.room.block,
            'ac': self.room.ac,
            'allocated_at': self.allocated_at.isoformat(),
            'active': self.active
        }