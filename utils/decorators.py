from functools import wraps
from flask import session, jsonify, request

def login_required(f):
    """Decorator to check if user is logged in"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            wants_json = (
                request.headers.get('X-Requested-With') == 'XMLHttpRequest' or
                request.path.startswith('/api/') or
                request.is_json or
                'application/json' in request.headers.get('Accept', '')
            )

            if wants_json:
                return jsonify({'error': 'Not logged in'}), 401
            from flask import redirect, url_for
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

def adviser_required(f):
    """Decorator to check if user is an adviser"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Not logged in'}), 401
        
        if session.get('user_role') != 'adviser':
            return jsonify({'error': 'Only advisers can access this'}), 403
        
        return f(*args, **kwargs)
    return decorated_function

def farmer_required(f):
    """Decorator to check if user is a farmer"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Not logged in'}), 401
        
        if session.get('user_role') != 'farmer':
            return jsonify({'error': 'Only farmers can access this'}), 403
        
        return f(*args, **kwargs)
    return decorated_function
