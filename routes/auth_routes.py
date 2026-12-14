import os
import random
import smtplib
import uuid
from datetime import datetime, timedelta
from email.message import EmailMessage
from flask import Blueprint, current_app, render_template, request, jsonify, session, redirect, url_for
from werkzeug.utils import secure_filename
from database.models import db, User
from utils.validators import validate_email, validate_phone, validate_password

auth_bp = Blueprint('auth', __name__)

PROFILE_UPLOAD_FOLDER = os.path.join('static', 'uploads', 'profile_photos')
ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp', 'gif'}
FORGOT_PASSWORD_OTP_TTL_MINUTES = 10


def normalize_optional(value):
    if value is None:
        return None

    normalized = str(value).strip()
    return normalized or None


def build_location(data):
    return (
        normalize_optional(data.get('district'))
        or normalize_optional(data.get('village'))
        or normalize_optional(data.get('state'))
        or normalize_optional(data.get('location'))
        or ''
    )


def save_profile_photo(file_storage):
    if not file_storage or not file_storage.filename:
        return None, None

    extension = file_storage.filename.rsplit('.', 1)
    if len(extension) != 2 or extension[1].lower() not in ALLOWED_IMAGE_EXTENSIONS:
        return None, 'Please upload a valid image file (PNG, JPG, JPEG, WEBP, or GIF).'

    upload_dir = os.path.join(current_app.root_path, PROFILE_UPLOAD_FOLDER)
    os.makedirs(upload_dir, exist_ok=True)

    safe_name = secure_filename(file_storage.filename)
    unique_name = f"{uuid.uuid4().hex}_{safe_name}"
    file_path = os.path.join(upload_dir, unique_name)
    file_storage.save(file_path)

    return f"uploads/profile_photos/{unique_name}", None


def create_user_session(user):
    session['user_id'] = user.id
    session['user_name'] = user.name
    session['user_role'] = user.role
    session['user_location'] = user.location
    session.permanent = True


def send_otp_email(email, otp):
    subject = 'Your password reset OTP'
    body = (
        f'Your OTP for The Great Crop Escape password recovery is {otp}.\n\n'
        f'This OTP is valid for {FORGOT_PASSWORD_OTP_TTL_MINUTES} minutes. '
        'If you did not request this, you can ignore this email.'
    )

    sender = current_app.config.get('MAIL_DEFAULT_SENDER')
    username = current_app.config.get('MAIL_USERNAME')
    password = current_app.config.get('MAIL_PASSWORD')

    if not sender or not username or not password:
        current_app.logger.warning('Forgot password OTP for %s: %s', email, otp)
        return False

    message = EmailMessage()
    message['Subject'] = subject
    message['From'] = sender
    message['To'] = email
    message.set_content(body)

    with smtplib.SMTP(current_app.config.get('MAIL_SERVER'), current_app.config.get('MAIL_PORT'), timeout=15) as smtp:
        if current_app.config.get('MAIL_USE_TLS'):
            smtp.starttls()
        smtp.login(username, password)
        smtp.send_message(message)

    return True


def clear_forgot_password_session():
    for key in ['forgot_password_user_id', 'forgot_password_email', 'forgot_password_otp', 'forgot_password_otp_expires_at']:
        session.pop(key, None)


def clear_profile_password_reset_session():
    for key in ['profile_password_reset_otp', 'profile_password_reset_otp_expires_at', 'profile_password_reset_verified']:
        session.pop(key, None)


# ============================================
# REGISTRATION ROUTE
# ============================================

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    """Handle user registration"""
    
    if request.method == 'POST':
        try:
            data = request.get_json()
            
            # Validate required fields
            if not all(key in data for key in ['name', 'email', 'password', 'phone', 'role', 'location']):
                return jsonify({'error': 'Missing required fields'}), 400
            
            # Validate email
            if not validate_email(data['email']):
                return jsonify({'error': 'Invalid email format'}), 400
            
            # Check if email already exists
            if User.query.filter_by(email=data['email']).first():
                return jsonify({'error': 'Email already registered'}), 400
            
            # Validate phone
            if not validate_phone(data['phone']):
                return jsonify({'error': 'Invalid phone number (must be 10 digits)'}), 400
            
            # Validate password
            if not validate_password(data['password']):
                return jsonify({'error': 'Password must be at least 8 characters with uppercase, lowercase, and numbers'}), 400
            
            # Create new user
            user = User(
                name=data['name'],
                email=data['email'],
                phone=data['phone'],
                role=data.get('role', 'farmer'),
                location=data['location'],
                state=normalize_optional(data.get('state')),
                district=normalize_optional(data.get('district')),
                village=normalize_optional(data.get('village')),
                pincode=normalize_optional(data.get('pincode')),
                gps_location=normalize_optional(data.get('gps_location')),
                farm_size=float(data['farm_size']) if data.get('farm_size') else None,
                farm_size_unit=normalize_optional(data.get('farm_size_unit')) or 'acres',
                soil_type=normalize_optional(data.get('soil_type')),
                water_source=normalize_optional(data.get('water_source')),
                irrigation_method=normalize_optional(data.get('irrigation_method')),
                preferred_crops=normalize_optional(data.get('preferred_crops')),
                season=normalize_optional(data.get('season')),
                organization=data.get('organization'),
                profession=data.get('profession'),
                job_title=data.get('job_title'),
                gov_id=data.get('gov_id')
            )
            
            # Set password
            user.set_password(data['password'])
            
            # Save to database
            db.session.add(user)
            db.session.commit()
            
            return jsonify({'message': 'Account created successfully'}), 201
        
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': str(e)}), 500
    
    return render_template('register.html')

# ============================================
# LOGIN ROUTE
# ============================================

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Handle user login"""
    
    if request.method == 'POST':
        try:
            data = request.get_json()
            
            # Validate input
            if not data.get('email') or not data.get('password'):
                return jsonify({'error': 'Email and password required'}), 400
            
            # Find user
            user = User.query.filter_by(email=data['email']).first()
            
            if not user or not user.check_password(data['password']):
                return jsonify({'error': 'Invalid email or password'}), 401
            
            create_user_session(user)
            
            return jsonify({
                'message': 'Login successful',
                'user': user.to_dict()
            }), 200
        
        except Exception as e:
            return jsonify({'error': str(e)}), 500
    
    return render_template('login.html')


@auth_bp.route('/api/forgot-password/send-otp', methods=['POST'])
def send_forgot_password_otp():
    """Send password recovery OTP to a registered email."""

    try:
        data = request.get_json() or {}
        email = normalize_optional(data.get('email'))

        if not email or not validate_email(email):
            return jsonify({'error': 'Please enter a valid registered email address.'}), 400

        user = User.query.filter_by(email=email).first()
        if not user:
            return jsonify({'error': 'No account found with this email address.'}), 404

        otp = f'{random.randint(100000, 999999)}'
        session['forgot_password_user_id'] = user.id
        session['forgot_password_email'] = user.email
        session['forgot_password_otp'] = otp
        session['forgot_password_otp_expires_at'] = (
            datetime.utcnow() + timedelta(minutes=FORGOT_PASSWORD_OTP_TTL_MINUTES)
        ).isoformat()
        session.permanent = True

        try:
            sent_by_email = send_otp_email(user.email, otp)
        except (smtplib.SMTPException, OSError) as mail_error:
            current_app.logger.error('Unable to send forgot password OTP email: %s', mail_error)
            return jsonify({
                'error': 'Unable to send OTP email. Please check the configured email address and app password.'
            }), 502

        message = 'OTP sent to your registered email address.'
        if not sent_by_email and current_app.debug:
            message = 'OTP generated. Check the Flask terminal log for local testing.'

        return jsonify({'message': message}), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@auth_bp.route('/api/forgot-password/verify-otp', methods=['POST'])
def verify_forgot_password_otp():
    """Verify OTP and sign in the user so they can change password in profile."""

    try:
        data = request.get_json() or {}
        otp = normalize_optional(data.get('otp'))
        expected_otp = session.get('forgot_password_otp')
        expires_at = session.get('forgot_password_otp_expires_at')
        user_id = session.get('forgot_password_user_id')

        if not otp or not expected_otp or not expires_at or not user_id:
            return jsonify({'error': 'Invalid OTP. Please try again later.'}), 400

        try:
            expiry_time = datetime.fromisoformat(expires_at)
        except ValueError:
            clear_forgot_password_session()
            return jsonify({'error': 'Invalid OTP. Please try again later.'}), 400

        if datetime.utcnow() > expiry_time or otp != expected_otp:
            clear_forgot_password_session()
            return jsonify({'error': 'Invalid OTP. Please try again later.'}), 400

        user = User.query.get(user_id)
        if not user:
            clear_forgot_password_session()
            return jsonify({'error': 'Invalid OTP. Please try again later.'}), 400

        clear_forgot_password_session()
        create_user_session(user)
        session['password_recovery_mode'] = True

        return jsonify({
            'message': 'OTP verified successfully.',
            'redirect': url_for('personal_details')
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ============================================
# LOGOUT ROUTE
# ============================================

@auth_bp.route('/logout')
def logout():
    """Handle user logout"""
    
    session.clear()
    return redirect(url_for('index'))

# ============================================
# GET CURRENT USER ROUTE
# ============================================

@auth_bp.route('/api/current-user', methods=['GET'])
def get_current_user():
    """Get current logged-in user info"""
    
    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    
    user = User.query.get(session['user_id'])
    if not user:
        session.clear()
        return jsonify({'error': 'User not found'}), 404
    
    return jsonify(user.to_dict()), 200

# ============================================
# UPDATE PROFILE ROUTE
# ============================================

@auth_bp.route('/api/update-profile', methods=['POST'])
def update_profile():
    """Update user profile"""
    
    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    
    try:
        is_json_request = request.is_json
        data = request.get_json() if is_json_request else request.form
        user = User.query.get(session['user_id'])
        
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        new_email = normalize_optional(data.get('email'))
        if new_email:
            if not validate_email(new_email):
                return jsonify({'error': 'Invalid email format'}), 400

            existing_user = User.query.filter_by(email=new_email).first()
            if existing_user and existing_user.id != user.id:
                return jsonify({'error': 'Email already registered'}), 400
            user.email = new_email

        new_name = normalize_optional(data.get('name'))
        if new_name:
            user.name = new_name

        phone = normalize_optional(data.get('phone'))
        if phone:
            if not validate_phone(phone):
                return jsonify({'error': 'Invalid phone number'}), 400
            user.phone = phone

        uploaded_photo = request.files.get('profile_photo') if not is_json_request else None
        if uploaded_photo and uploaded_photo.filename:
            photo_path, photo_error = save_profile_photo(uploaded_photo)
            if photo_error:
                return jsonify({'error': photo_error}), 400
            user.profile_photo = photo_path

        user.role = normalize_optional(data.get('role')) or user.role
        user.state = normalize_optional(data.get('state'))
        user.district = normalize_optional(data.get('district'))
        user.village = normalize_optional(data.get('village'))
        user.pincode = normalize_optional(data.get('pincode'))
        user.gps_location = normalize_optional(data.get('gps_location'))
        user.soil_type = normalize_optional(data.get('soil_type'))
        user.water_source = normalize_optional(data.get('water_source'))
        user.irrigation_method = normalize_optional(data.get('irrigation_method'))
        user.preferred_crops = normalize_optional(data.get('preferred_crops'))
        user.season = normalize_optional(data.get('season'))
        user.organization = normalize_optional(data.get('organization'))
        user.profession = normalize_optional(data.get('profession'))
        user.job_title = normalize_optional(data.get('job_title'))
        user.gov_id = normalize_optional(data.get('gov_id'))

        farm_size = normalize_optional(data.get('farm_size'))
        user.farm_size = float(farm_size) if farm_size else None
        user.farm_size_unit = normalize_optional(data.get('farm_size_unit')) or 'acres'

        user.location = build_location(data)
        
        db.session.commit()
        
        # Update session
        session['user_name'] = user.name
        session['user_location'] = user.location
        session['user_role'] = user.role
        
        return jsonify({
            'message': 'Profile updated successfully',
            'user': user.to_dict()
        }), 200
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

# ============================================
# CHANGE PASSWORD ROUTE
# ============================================

@auth_bp.route('/api/change-password', methods=['POST'])
def change_password():
    """Change user password"""
    
    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    
    try:
        data = request.get_json()
        user = User.query.get(session['user_id'])
        
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Verify old password
        if not user.check_password(data.get('old_password')):
            return jsonify({'error': 'Incorrect old password'}), 401
        
        # Validate new password
        if not validate_password(data.get('new_password')):
            return jsonify({'error': 'Password must be at least 8 characters with uppercase, lowercase, and numbers'}), 400
        
        # Check passwords match
        if data.get('new_password') != data.get('confirm_password'):
            return jsonify({'error': 'New passwords do not match'}), 400
        
        # Update password
        user.set_password(data['new_password'])
        db.session.commit()
        
        return jsonify({'message': 'Password changed successfully'}), 200
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@auth_bp.route('/api/password-recovery/status', methods=['GET'])
def password_recovery_status():
    """Tell Profile Details whether the current session came through forgot password."""

    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401

    return jsonify({
        'recovery_mode': bool(session.get('password_recovery_mode')),
        'otp_verified': bool(session.get('profile_password_reset_verified')),
    }), 200


@auth_bp.route('/api/password-recovery/send-otp', methods=['POST'])
def send_profile_password_reset_otp():
    """Send a second OTP before allowing password reset from Profile Details."""

    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401

    if not session.get('password_recovery_mode'):
        return jsonify({'error': 'Password recovery session is not active.'}), 403

    try:
        user = User.query.get(session['user_id'])
        if not user:
            session.clear()
            return jsonify({'error': 'User not found'}), 404

        otp = f'{random.randint(100000, 999999)}'
        session['profile_password_reset_otp'] = otp
        session['profile_password_reset_otp_expires_at'] = (
            datetime.utcnow() + timedelta(minutes=FORGOT_PASSWORD_OTP_TTL_MINUTES)
        ).isoformat()
        session['profile_password_reset_verified'] = False

        try:
            sent_by_email = send_otp_email(user.email, otp)
        except (smtplib.SMTPException, OSError) as mail_error:
            current_app.logger.error('Unable to send profile password reset OTP email: %s', mail_error)
            return jsonify({
                'error': 'Unable to send OTP email. Please check the configured email address and app password.'
            }), 502

        message = 'OTP sent to your registered email address.'
        if not sent_by_email and current_app.debug:
            message = 'OTP generated. Check the Flask terminal log for local testing.'

        return jsonify({'message': message}), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@auth_bp.route('/api/password-recovery/verify-otp', methods=['POST'])
def verify_profile_password_reset_otp():
    """Verify Profile Details OTP before showing new password fields."""

    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401

    if not session.get('password_recovery_mode'):
        return jsonify({'error': 'Password recovery session is not active.'}), 403

    data = request.get_json() or {}
    otp = normalize_optional(data.get('otp'))
    expected_otp = session.get('profile_password_reset_otp')
    expires_at = session.get('profile_password_reset_otp_expires_at')

    if not otp or not expected_otp or not expires_at:
        return jsonify({'error': 'Invalid OTP. Please try again later.'}), 400

    try:
        expiry_time = datetime.fromisoformat(expires_at)
    except ValueError:
        clear_profile_password_reset_session()
        return jsonify({'error': 'Invalid OTP. Please try again later.'}), 400

    if datetime.utcnow() > expiry_time or otp != expected_otp:
        clear_profile_password_reset_session()
        return jsonify({'error': 'Invalid OTP. Please try again later.'}), 400

    session['profile_password_reset_verified'] = True
    return jsonify({'message': 'OTP verified successfully. Create your new password.'}), 200


@auth_bp.route('/api/password-recovery/update-password', methods=['POST'])
def update_recovered_password():
    """Update password after Profile Details OTP verification."""

    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401

    if not session.get('password_recovery_mode') or not session.get('profile_password_reset_verified'):
        return jsonify({'error': 'Invalid OTP. Please try again later.'}), 400

    try:
        data = request.get_json() or {}
        user = User.query.get(session['user_id'])

        if not user:
            session.clear()
            return jsonify({'error': 'User not found'}), 404

        if not validate_password(data.get('new_password')):
            return jsonify({'error': 'Password must be at least 8 characters with uppercase, lowercase, and numbers'}), 400

        if data.get('new_password') != data.get('confirm_password'):
            return jsonify({'error': 'New passwords do not match'}), 400

        user.set_password(data['new_password'])
        db.session.commit()
        clear_profile_password_reset_session()
        session.pop('password_recovery_mode', None)

        return jsonify({'message': 'Password updated successfully'}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@auth_bp.route('/api/delete-account', methods=['DELETE'])
def delete_account():
    """Delete the current user account."""

    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401

    try:
        user = User.query.get(session['user_id'])

        if not user:
            session.clear()
            return jsonify({'error': 'User not found'}), 404

        db.session.delete(user)
        db.session.commit()
        session.clear()

        return jsonify({'message': 'Account deleted successfully'}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
