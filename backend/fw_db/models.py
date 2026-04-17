from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class Vehicle(db.Model):
    __tablename__ = 'vehicles'
    id = db.Column(db.Integer, primary_key=True)
    callsign = db.Column(db.String(20), nullable=False, unique=True)
    name = db.Column(db.String(100), nullable=False)

    compartments = db.relationship('Compartment', backref='vehicle', lazy=True, cascade="all, delete-orphan")

class Compartment(db.Model):
    __tablename__ = 'compartments'
    id = db.Column(db.Integer, primary_key=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey('vehicles.id'), nullable=False)
    designation = db.Column(db.String(10), nullable=False)

    boxes = db.relationship('Box', backref='compartment', lazy=True, cascade="all, delete-orphan")
    items = db.relationship('Item', backref='compartment', lazy=True, cascade="all, delete-orphan")

class Box(db.Model):
    __tablename__ = 'boxes'
    id = db.Column(db.Integer, primary_key=True)
    compartment_id = db.Column(db.Integer, db.ForeignKey('compartments.id'), nullable=False)
    designation = db.Column(db.String(50), nullable=False)

    items = db.relationship('Item', backref='box', lazy=True)

class Item(db.Model):
    __tablename__ = 'items'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    
    compartment_id = db.Column(db.Integer, db.ForeignKey('compartments.id'), nullable=False)
    box_id = db.Column(db.Integer, db.ForeignKey('boxes.id'), nullable=True) 

    def serialize(self):
        return {
            "id": self.id,
            "name": self.name,
            "quantity": self.quantity,
            "vehicle": self.compartment.vehicle.callsign,
            "vehicle_id": self.compartment.vehicle.id,
            "compartment": self.compartment.designation,
            "box": self.box.designation if self.box else None
        }