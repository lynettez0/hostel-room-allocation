from flask import Flask, request, jsonify
from flask_cors import CORS
from models import db, Student, Room, Allocation
import os

app = Flask(__name__)
CORS(app)

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///hostel.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)

with app.app_context():
    db.create_all()
    # Seed rooms if empty
    if Room.query.count() == 0:
        sample_rooms = [
            Room(room_number="A101", room_type="single", floor=1, block="A", ac=True, capacity=1),
            Room(room_number="A102", room_type="single", floor=1, block="A", ac=False, capacity=1),
            Room(room_number="A201", room_type="double", floor=2, block="A", ac=True, capacity=2),
            Room(room_number="A202", room_type="double", floor=2, block="A", ac=False, capacity=2),
            Room(room_number="B101", room_type="single", floor=1, block="B", ac=True, capacity=1),
            Room(room_number="B102", room_type="double", floor=1, block="B", ac=False, capacity=2),
            Room(room_number="B201", room_type="triple", floor=2, block="B", ac=True, capacity=3),
            Room(room_number="B202", room_type="triple", floor=2, block="B", ac=False, capacity=3),
        ]
        db.session.add_all(sample_rooms)
        db.session.commit()

# ─── ROOMS ─────────────────────────────────────────────────────────────────────

@app.route('/api/rooms', methods=['GET'])
def get_rooms():
    rooms = Room.query.all()
    return jsonify([r.to_dict() for r in rooms])

@app.route('/api/rooms/available', methods=['GET'])
def get_available_rooms():
    room_type = request.args.get('type')
    ac = request.args.get('ac')
    block = request.args.get('block')

    query = Room.query.filter(Room.occupied < Room.capacity)
    if room_type:
        query = query.filter_by(room_type=room_type)
    if ac is not None:
        query = query.filter_by(ac=(ac.lower() == 'true'))
    if block:
        query = query.filter_by(block=block.upper())

    rooms = query.all()
    return jsonify([r.to_dict() for r in rooms])

# ─── STUDENTS ──────────────────────────────────────────────────────────────────

@app.route('/api/students', methods=['GET'])
def get_students():
    students = Student.query.all()
    return jsonify([s.to_dict() for s in students])

@app.route('/api/students', methods=['POST'])
def register_student():
    data = request.json
    required = ['name', 'student_id', 'gender', 'course', 'year']
    if not all(k in data for k in required):
        return jsonify({'error': 'Missing required fields'}), 400

    if Student.query.filter_by(student_id=data['student_id']).first():
        return jsonify({'error': 'Student ID already registered'}), 409

    student = Student(
        name=data['name'],
        student_id=data['student_id'],
        gender=data['gender'],
        course=data['course'],
        year=data['year'],
        preferences=data.get('preferences', '')
    )
    db.session.add(student)
    db.session.commit()
    return jsonify(student.to_dict()), 201

# ─── ALLOCATIONS ───────────────────────────────────────────────────────────────

@app.route('/api/allocate', methods=['POST'])
def allocate_room():
    data = request.json
    student_id = data.get('student_id')
    room_number = data.get('room_number')

    student = Student.query.filter_by(student_id=student_id).first()
    if not student:
        return jsonify({'error': 'Student not found'}), 404

    if Allocation.query.filter_by(student_id=student.id, active=True).first():
        return jsonify({'error': 'Student already has an active allocation'}), 409

    room = Room.query.filter_by(room_number=room_number).first()
    if not room:
        return jsonify({'error': 'Room not found'}), 404

    if room.occupied >= room.capacity:
        return jsonify({'error': 'Room is full'}), 409

    allocation = Allocation(student_id=student.id, room_id=room.id)
    room.occupied += 1
    db.session.add(allocation)
    db.session.commit()

    return jsonify({
        'message': 'Room allocated successfully',
        'allocation': allocation.to_dict(),
        'student': student.to_dict(),
        'room': room.to_dict()
    }), 201

@app.route('/api/allocate/auto', methods=['POST'])
def auto_allocate():
    """Auto-allocate based on student preferences."""
    data = request.json
    student_id = data.get('student_id')
    pref_type = data.get('room_type', 'single')
    pref_ac = data.get('ac', False)
    pref_block = data.get('block', None)

    student = Student.query.filter_by(student_id=student_id).first()
    if not student:
        return jsonify({'error': 'Student not found'}), 404

    if Allocation.query.filter_by(student_id=student.id, active=True).first():
        return jsonify({'error': 'Student already has an active allocation'}), 409

    # Match with preferences, fall back gracefully
    query = Room.query.filter(Room.occupied < Room.capacity, Room.room_type == pref_type)
    if pref_ac:
        query = query.filter_by(ac=True)
    if pref_block:
        query = query.filter_by(block=pref_block.upper())

    room = query.first()

    # Fallback: ignore AC and block preference
    if not room:
        room = Room.query.filter(Room.occupied < Room.capacity, Room.room_type == pref_type).first()

    # Fallback: any available room
    if not room:
        room = Room.query.filter(Room.occupied < Room.capacity).first()

    if not room:
        return jsonify({'error': 'No rooms available'}), 404

    allocation = Allocation(student_id=student.id, room_id=room.id)
    room.occupied += 1
    db.session.add(allocation)
    db.session.commit()

    return jsonify({
        'message': 'Room auto-allocated successfully',
        'allocation': allocation.to_dict(),
        'student': student.to_dict(),
        'room': room.to_dict()
    }), 201

@app.route('/api/deallocate', methods=['POST'])
def deallocate_room():
    data = request.json
    student_id = data.get('student_id')

    student = Student.query.filter_by(student_id=student_id).first()
    if not student:
        return jsonify({'error': 'Student not found'}), 404

    allocation = Allocation.query.filter_by(student_id=student.id, active=True).first()
    if not allocation:
        return jsonify({'error': 'No active allocation found'}), 404

    allocation.active = False
    allocation.room.occupied -= 1
    db.session.commit()

    return jsonify({'message': 'Room deallocated successfully'})

@app.route('/api/allocations', methods=['GET'])
def get_allocations():
    allocations = Allocation.query.filter_by(active=True).all()
    return jsonify([a.to_dict() for a in allocations])

@app.route('/api/dashboard', methods=['GET'])
def dashboard():
    total_rooms = Room.query.count()
    available_rooms = Room.query.filter(Room.occupied < Room.capacity).count()
    total_students = Student.query.count()
    allocated_students = Allocation.query.filter_by(active=True).count()

    return jsonify({
        'total_rooms': total_rooms,
        'available_rooms': available_rooms,
        'occupied_rooms': total_rooms - available_rooms,
        'total_students': total_students,
        'allocated_students': allocated_students,
        'unallocated_students': total_students - allocated_students
    })

if __name__ == '__main__':
    app.run(debug=True, port=5000)