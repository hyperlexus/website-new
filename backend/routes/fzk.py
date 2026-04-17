from flask import Blueprint, request, jsonify
from fw_db.models import db, Item, Vehicle, Compartment, Box
import os
from functools import wraps

fzk_bp = Blueprint('fzk', __name__, url_prefix='/api/fzk')

@fzk_bp.route('/vehicles', methods=['GET'])
def get_vehicles():
    vehicles = Vehicle.query.all()
    return jsonify([{"id": v.id, "callsign": v.callsign, "name": v.name} for v in vehicles])

@fzk_bp.route('/vehicles/<int:vehicle_id>/compartments', methods=['GET'])
def get_compartments(vehicle_id):
    compartments = Compartment.query.filter_by(vehicle_id=vehicle_id).all()
    return jsonify([{"id": c.id, "designation": c.designation} for c in compartments])

@fzk_bp.route('/compartments/<int:compartment_id>/items', methods=['GET'])
def get_items_by_compartment(compartment_id):
    items = Item.query.filter_by(compartment_id=compartment_id).all()
    return jsonify([item.serialize() for item in items])

@fzk_bp.route('/search', methods=['GET'])
def search_items():
    query = request.args.get('q', '').lower()
    vehicle_ids_str = request.args.get('vehicle_ids')
    compartment_ids_str = request.args.get('compartment_ids') # NEU

    db_query = Item.query

    if query:
        db_query = db_query.filter(Item.name.ilike(f"%{query}%"))

    if vehicle_ids_str:
        try:
            vid_list = [int(vid) for vid in vehicle_ids_str.split(',')]
            db_query = db_query.join(Compartment).filter(Compartment.vehicle_id.in_(vid_list))
        except ValueError:
            pass

    if compartment_ids_str:
        try:
            cid_list = [int(cid) for cid in compartment_ids_str.split(',')]
            db_query = db_query.filter(Item.compartment_id.in_(cid_list))
        except ValueError:
            pass

    results = db_query.all()
    return jsonify([item.serialize() for item in results])

def needs_admin(f):
    @wraps(f)
    def fn(*args, **kwargs):
        if request.method == 'OPTIONS':
            return jsonify({}), 200
            
        auth_header = request.headers.get('Authorization')
        admin_password = os.environ.get('FZK_ADMIN_PASSWORD')
        
        if not auth_header or auth_header != f"Bearer {admin_password}":
            return jsonify({"error": "Unauthorized"}), 403
            
        return f(*args, **kwargs)
    return fn

@fzk_bp.route('/items', methods=['POST', 'OPTIONS'])
@needs_admin
def add_item():
    data = request.get_json()
    name = data.get('name')
    quantity = data.get('quantity', 1)
    compartment_id = data.get('compartment_id')
    box_name = data.get('box_name')
    
    if not name or not compartment_id:
        return jsonify({"error": "Name und Raum fehlen"}), 400
        
    box_id = None
    if box_name:
        box = Box.query.filter_by(compartment_id=compartment_id, designation=box_name).first()
        if not box:
            box = Box(compartment_id=compartment_id, designation=box_name)
            db.session.add(box)
            db.session.commit()
        box_id = box.id
        
    new_item = Item(name=name, quantity=quantity, compartment_id=compartment_id, box_id=box_id)
    db.session.add(new_item)
    db.session.commit()
    return jsonify({"message": "OK", "item": new_item.serialize()}), 201

@fzk_bp.route('/items/<int:item_id>', methods=['DELETE', 'OPTIONS'])
@needs_admin
def delete_item(item_id):
    item = Item.query.get(item_id)
    if not item: return jsonify({"error": "Not found"}), 404
    db.session.delete(item)
    db.session.commit()
    return jsonify({"message": "Deleted"}), 200

@fzk_bp.route('/items/<int:item_id>', methods=['PUT', 'OPTIONS'])
@needs_admin
def update_item(item_id):
    item = Item.query.get(item_id)
    if not item: return jsonify({"error": "Not found"}), 404
    data = request.get_json()
    
    if 'name' in data: item.name = data['name']
    if 'quantity' in data: item.quantity = data['quantity']
    if 'compartment_id' in data and data['compartment_id']: 
        item.compartment_id = data['compartment_id']

    if 'box_name' in data:
        if not data['box_name']:
            item.box_id = None
        else:
            box = Box.query.filter_by(compartment_id=item.compartment_id, designation=data['box_name']).first()
            if not box:
                box = Box(compartment_id=item.compartment_id, designation=data['box_name'])
                db.session.add(box)
                db.session.commit()
            item.box_id = box.id
            
    db.session.commit()
    return jsonify({"message": "Updated"}), 200

@fzk_bp.route('/vehicles', methods=['POST', 'OPTIONS'])
@needs_admin
def add_vehicle():
    data = request.get_json()
    if not data.get('callsign') or not data.get('name'): return jsonify({"error": "Daten fehlen"}), 400
    new_v = Vehicle(callsign=data['callsign'], name=data['name'])
    db.session.add(new_v)
    db.session.commit()
    return jsonify({"message": "OK"}), 201

@fzk_bp.route('/vehicles/<int:vehicle_id>', methods=['DELETE', 'OPTIONS'])
@needs_admin
def delete_vehicle(vehicle_id):
    vehicle = Vehicle.query.get(vehicle_id)
    if not vehicle: return jsonify({"error": "Not found"}), 404
    db.session.delete(vehicle)
    db.session.commit() 
    return jsonify({"message": "Deleted"}), 200

# vehicle edit
@fzk_bp.route('/vehicles/<int:vehicle_id>', methods=['PUT', 'OPTIONS'])
@needs_admin
def update_vehicle(vehicle_id):
    vehicle = Vehicle.query.get(vehicle_id)
    if not vehicle: 
        return jsonify({"error": "Fahrzeug nicht gefunden"}), 404
        
    data = request.get_json()
    
    if 'callsign' in data: 
        vehicle.callsign = data['callsign']
    if 'name' in data: 
        vehicle.name = data['name']
        
    db.session.commit()
    return jsonify({"message": "Fahrzeug aktualisiert"}), 200

@fzk_bp.route('/compartments', methods=['POST', 'OPTIONS'])
@needs_admin
def add_compartment():
    data = request.get_json()
    if not data.get('vehicle_id') or not data.get('designation'): return jsonify({"error": "Daten fehlen"}), 400
    new_c = Compartment(vehicle_id=data['vehicle_id'], designation=data['designation'])
    db.session.add(new_c)
    db.session.commit()
    return jsonify({"message": "OK"}), 201

@fzk_bp.route('/compartments/<int:compartment_id>', methods=['DELETE', 'OPTIONS'])
@needs_admin
def delete_compartment(compartment_id):
    compartment = Compartment.query.get(compartment_id)
    if not compartment: return jsonify({"error": "Not found"}), 404
    db.session.delete(compartment)
    db.session.commit() 
    return jsonify({"message": "Deleted"}), 200