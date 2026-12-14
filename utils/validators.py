import re

def validate_email(email):
    """Validate email format"""
    pattern = r'^[^\s@]+@[^\s@]+\.[^\s@]+$'
    return bool(re.match(pattern, email))

def validate_phone(phone):
    """Validate phone number (10 digits)"""
    pattern = r'^[0-9]{10}$'
    return bool(re.match(pattern, phone))

def validate_password(password):
    """Validate password strength"""
    if len(password) < 8:
        return False
    if not re.search(r'[A-Z]', password):  # Has uppercase
        return False
    if not re.search(r'[a-z]', password):  # Has lowercase
        return False
    if not re.search(r'[0-9]', password):  # Has digit
        return False
    return True

def validate_date(date_string):
    """Validate date format (YYYY-MM-DD)"""
    pattern = r'^\d{4}-\d{2}-\d{2}$'
    return bool(re.match(pattern, date_string))

def validate_number(value):
    """Validate if value is a number"""
    try:
        float(value)
        return True
    except (ValueError, TypeError):
        return False

def sanitize_input(text):
    """Sanitize user input to prevent XSS"""
    if not isinstance(text, str):
        return text
    
    dangerous_chars = {
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#x27;',
        '&': '&amp;'
    }
    
    for char, escape in dangerous_chars.items():
        text = text.replace(char, escape)
    
    return text