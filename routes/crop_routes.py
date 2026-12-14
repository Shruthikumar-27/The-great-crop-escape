from flask import Blueprint, request, jsonify, session
from database.models import db, Crop, WeeklyUpdate
from utils.decorators import login_required
from datetime import datetime

crop_bp = Blueprint('crops', __name__)


# ============================================
# ADD CROP ROUTE
# ============================================

@crop_bp.route('/api/add-crop', methods=['POST'])
@login_required
def add_crop():
    """Add a new crop"""
    
    try:
        data = request.get_json()
        
        # Validate required fields
        required_fields = ['crop_variety', 'soil_type', 'duration', 'seeding_date', 'land_area', 'water_facility', 'expected_yield']
        if not all(field in data for field in required_fields):
            return jsonify({'error': 'Missing required fields'}), 400
        
        # Create crop
        crop = Crop(
            user_id=session['user_id'],
            crop_variety=data['crop_variety'],
            soil_type=data['soil_type'],
            duration=int(data['duration']),
            seeding_date=datetime.strptime(data['seeding_date'], '%Y-%m-%d').date(),
            land_area=float(data['land_area']),
            water_facility=data['water_facility'],
            expected_yield=data['expected_yield']
        )
        
        db.session.add(crop)
        db.session.commit()
        
        return jsonify({
            'message': 'Crop added successfully',
            'crop': crop.to_dict()
        }), 201
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

# ============================================
# GET CROPS ROUTE
# ============================================

@crop_bp.route('/api/crops', methods=['GET'])
@login_required
def get_crops():
    """Get all crops for current user"""
    
    try:
        crops = Crop.query.filter_by(user_id=session['user_id']).all()
        
        return jsonify({
            'crops': [crop.to_dict() for crop in crops]
        }), 200
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ============================================
# GET SINGLE CROP ROUTE
# ============================================

@crop_bp.route('/api/crop/<int:crop_id>', methods=['GET'])
@login_required
def get_crop(crop_id):
    """Get single crop with all updates"""
    
    try:
        crop = Crop.query.get(crop_id)
        
        if not crop:
            return jsonify({'error': 'Crop not found'}), 404
        
        if crop.user_id != session['user_id']:
            return jsonify({'error': 'Unauthorized'}), 403
        
        crop_data = crop.to_dict()
        crop_data['weekly_updates'] = [update.to_dict() for update in crop.weekly_updates]
        
        return jsonify(crop_data), 200
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ============================================
# UPDATE CROP ROUTE
# ============================================

@crop_bp.route('/api/crop/<int:crop_id>', methods=['PUT'])
@login_required
def update_crop(crop_id):
    """Update crop details"""
    
    try:
        crop = Crop.query.get(crop_id)
        
        if not crop:
            return jsonify({'error': 'Crop not found'}), 404
        
        if crop.user_id != session['user_id']:
            return jsonify({'error': 'Unauthorized'}), 403
        
        data = request.get_json()
        
        # Update fields
        if 'crop_variety' in data:
            crop.crop_variety = data['crop_variety']
        if 'soil_type' in data:
            crop.soil_type = data['soil_type']
        if 'land_area' in data:
            crop.land_area = float(data['land_area'])
        if 'water_facility' in data:
            crop.water_facility = data['water_facility']
        if 'expected_yield' in data:
            crop.expected_yield = data['expected_yield']
        
        db.session.commit()
        
        return jsonify({
            'message': 'Crop updated successfully',
            'crop': crop.to_dict()
        }), 200
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

# ============================================
# DELETE CROP ROUTE
# ============================================

@crop_bp.route('/api/crop/<int:crop_id>', methods=['DELETE'])
@login_required
def delete_crop(crop_id):
    """Delete a crop"""
    
    try:
        crop = Crop.query.get(crop_id)
        
        if not crop:
            return jsonify({'error': 'Crop not found'}), 404
        
        if crop.user_id != session['user_id']:
            return jsonify({'error': 'Unauthorized'}), 403
        
        db.session.delete(crop)
        db.session.commit()
        
        return jsonify({'message': 'Crop deleted successfully'}), 200
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

# ============================================
# ADD WEEKLY UPDATE ROUTE
# ============================================

@crop_bp.route('/api/crop/<int:crop_id>/weekly-update', methods=['POST'])
@login_required
def add_weekly_update(crop_id):
    """Add weekly update to crop"""
    
    try:
        crop = Crop.query.get(crop_id)
        
        if not crop:
            return jsonify({'error': 'Crop not found'}), 404
        
        if crop.user_id != session['user_id']:
            return jsonify({'error': 'Unauthorized'}), 403
        
        data = request.get_json()
        
        # Calculate week number
        week_number = len(crop.weekly_updates) + 1
        
        # Get costs
        fertilizer_cost = float(data.get('fertilizer_cost', 0))
        labor_cost = float(data.get('labor_cost', 0))
        pest_cost = float(data.get('pest_cost', 0))
        seed_cost = float(data.get('seed_cost', 0)) if week_number == 1 else 0
        
        total_week_cost = fertilizer_cost + labor_cost + pest_cost + seed_cost
        
        # Create update
        update = WeeklyUpdate(
            crop_id=crop_id,
            week_number=week_number,
            plant_height=data.get('plant_height'),
            leaf_color=data.get('leaf_color'),
            fertilizer_cost=fertilizer_cost,
            labor_cost=labor_cost,
            pest_cost=pest_cost,
            seed_cost=seed_cost,
            total_week_cost=total_week_cost,
            notes=data.get('notes')
        )
        
        # Update crop total cost
        crop.total_cost += total_week_cost
        
        db.session.add(update)
        db.session.commit()
        
        return jsonify({
            'message': 'Weekly update added successfully',
            'update': update.to_dict(),
            'crop_total_cost': crop.total_cost
        }), 201
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

# ============================================
# GET WEEKLY UPDATES ROUTE
# ============================================

@crop_bp.route('/api/crop/<int:crop_id>/weekly-updates', methods=['GET'])
@login_required
def get_weekly_updates(crop_id):
    """Get all weekly updates for a crop"""
    
    try:
        crop = Crop.query.get(crop_id)
        
        if not crop:
            return jsonify({'error': 'Crop not found'}), 404
        
        if crop.user_id != session['user_id']:
            return jsonify({'error': 'Unauthorized'}), 403
        
        updates = WeeklyUpdate.query.filter_by(crop_id=crop_id).order_by(WeeklyUpdate.week_number).all()
        
        return jsonify({
            'updates': [update.to_dict() for update in updates]
        }), 200
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ============================================
# DELETE WEEKLY UPDATE ROUTE
# ============================================

@crop_bp.route('/api/weekly-update/<int:update_id>', methods=['DELETE'])
@login_required
def delete_weekly_update(update_id):
    """Delete a weekly update"""
    
    try:
        update = WeeklyUpdate.query.get(update_id)
        
        if not update:
            return jsonify({'error': 'Update not found'}), 404
        
        # Check authorization
        if update.crop.user_id != session['user_id']:
            return jsonify({'error': 'Unauthorized'}), 403
        
        # Update crop total cost
        update.crop.total_cost -= update.total_week_cost
        
        db.session.delete(update)
        db.session.commit()
        
        return jsonify({'message': 'Update deleted successfully'}), 200
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
