from datetime import datetime, timedelta

def calculate_age(birth_date):
    """Calculate age from birth date"""
    today = datetime.now().date()
    age = today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))
    return age

def format_date(date_obj, format='%d-%m-%Y'):
    """Format date object"""
    if isinstance(date_obj, str):
        return date_obj
    return date_obj.strftime(format)

def format_currency(amount):
    """Format amount as currency"""
    return f"₹{amount:,.2f}"

def calculate_days_since(date_obj):
    """Calculate days since a date"""
    if isinstance(date_obj, str):
        date_obj = datetime.strptime(date_obj, '%Y-%m-%d').date()
    
    today = datetime.now().date()
    return (today - date_obj).days

def get_season(month):
    """Get season based on month"""
    if month in [6, 7, 8, 9]:
        return 'Monsoon/Kharif'
    elif month in [10, 11, 12]:
        return 'Rabi'
    elif month in [1, 2]:
        return 'Rabi'
    else:
        return 'Summer'

def truncate_text(text, length=50):
    """Truncate text to specified length"""
    if len(text) > length:
        return text[:length] + '...'
    return text

def get_weather_emoji(description):
    """Get emoji based on weather description"""
    description = description.lower()
    
    emoji_map = {
        'clear': '☀️',
        'sunny': '☀️',
        'cloud': '☁️',
        'cloudy': '☁️',
        'rain': '🌧️',
        'rainy': '🌧️',
        'storm': '⛈️',
        'thunder': '⛈️',
        'snow': '❄️',
        'wind': '💨',
        'fog': '🌫️',
        'mist': '🌫️'
    }
    
    for key, emoji in emoji_map.items():
        if key in description:
            return emoji
    
    return '🌤️'

def get_crop_recommendation(temp, humidity, rainfall):
    """Get crop recommendation based on weather"""
    if rainfall > 60 and humidity > 70:
        return '🌾 Paddy (Rice)'
    elif rainfall > 40 and temp < 30:
        return '🌽 Maize'
    elif temp > 25 and rainfall < 50:
        return '🥜 Groundnut'
    elif temp > 30:
        return '🍅 Tomato'
    else:
        return '🌱 Millets'