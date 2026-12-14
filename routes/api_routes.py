from flask import Blueprint, request, jsonify, session, current_app
from database.models import db, CropDatabase, MarketPrice, Crop, User
from utils.decorators import login_required
from pathlib import Path
from difflib import get_close_matches
import json
import re
import requests
from statistics import mean
from datetime import datetime
from data.tn_soil_information import TN_SOIL_INFORMATION

api_bp = Blueprint('api', __name__)


def load_dataset_json(filename):
    data_path = Path(current_app.root_path) / 'static' / 'data' / filename
    with open(data_path, encoding='utf-8-sig') as file:
        return json.load(file)


def normalize_text(value):
    return re.sub(r'[^a-z0-9]+', ' ', str(value or '').lower()).strip()


def apply_query_typos(message):
    """Fix common farmer typos before crop/location detection."""
    text = normalize_text(message)
    typo_map = {
        'potator': 'potato',
        'tamato': 'tomato',
        'onoin': 'onion',
        'uear': 'year',
        'salen': 'salem',
        'chenai': 'chennai',
        'madurai': 'madurai',
    }
    for wrong, right in typo_map.items():
        text = text.replace(wrong, right)
    return text


def clean_crop_name(value):
    text = str(value or '').strip()
    if '(' in text:
        text = text.split('(', 1)[0].strip()
    return text


def unique_list(values):
    seen = set()
    items = []
    for value in values:
        text = str(value or '').strip()
        key = normalize_text(text)
        if text and key not in seen:
            seen.add(key)
            items.append(text)
    return items


def get_crop_candidate_names(saved_crops, variety_rows, protection_rows, market_rows):
    candidates = []

    for crop in saved_crops:
        candidates.append(clean_crop_name(crop.crop_variety))
    for row in variety_rows:
        candidates.extend([
            clean_crop_name(row.get('crop_name')),
            clean_crop_name(row.get('variety')),
            clean_crop_name(row.get('market_crop_name')),
        ])
    for row in protection_rows:
        candidates.append(clean_crop_name(row.get('Crop')))
    for row in market_rows:
        candidates.append(clean_crop_name(row.get('crop_name')))

    return unique_list(candidates)


def get_user_context():
    user = User.query.get(session['user_id'])
    crops = Crop.query.filter_by(user_id=session['user_id']).all()
    return user, crops


def get_dataset_context():
    return (
        load_dataset_json('crop_variety_data.json'),
        load_dataset_json('crop_protection_data.json'),
        load_dataset_json('market_price_data.json')
    )


def get_known_districts():
    return [entry.get('district') for entry in TN_SOIL_INFORMATION if entry.get('district')]


def extract_location_from_message(message, user=None):
    normalized = normalize_text(message)

    # 1) Prefer an explicit district in the message (Information Hub districts).
    for district in sorted(get_known_districts(), key=len, reverse=True):
        if normalize_text(district) in normalized:
            return district

    # 2) Then prefer a known MarketPrice location in the message.
    try:
        locations = [row[0] for row in db.session.query(MarketPrice.location).distinct().all() if row and row[0]]
    except Exception:
        locations = []

    for location in sorted(locations, key=len, reverse=True):
        if normalize_text(location) in normalized:
            return location

    # 3) Fallback to user profile.
    if user:
        return user.district or user.location or None
    return None


def get_year_filter_from_message(message):
    normalized = apply_query_typos(message)
    if any(phrase in normalized for phrase in ['last year', 'previous year', 'past year']):
        return str(datetime.utcnow().year - 1)

    for year in ('2024', '2025', '2026'):
        if year in normalized:
            return year
    return None


def wants_live_market_insight(normalized_message):
    return any(keyword in normalized_message for keyword in ['live', 'forecast', 'trend', 'predict', 'future', 'outlook'])


def get_market_matches_for_query(crop_name, location, market_rows):
    """Match crop + optional location from market_price_data.json rows."""
    if not crop_name:
        return []

    crop_key = normalize_text(crop_name)
    matches = []
    for row in market_rows:
        row_key = normalize_text(clean_crop_name(row.get('crop_name')))
        if row_key == crop_key or crop_key in row_key or row_key in crop_key:
            matches.append(row)

    if not location:
        return matches

    loc_key = normalize_text(location)
    loc_matches = [
        row for row in matches
        if loc_key in normalize_text(row.get('district')) or loc_key in normalize_text(row.get('location'))
    ]
    return loc_matches if loc_matches else matches


def build_market_dataset_reply(crop_name, location, matches, message):
    if not matches:
        return None

    normalized = apply_query_typos(message)
    year_filter = get_year_filter_from_message(message)
    loc_name = location or matches[0].get('district') or matches[0].get('location') or 'your area'

    scoped = matches
    if year_filter:
        year_matches = [row for row in matches if year_filter in str(row.get('period', ''))]
        if year_matches:
            scoped = year_matches

    prices = [float(row.get('price_per_kg', 0) or 0) for row in scoped if row.get('price_per_kg') is not None]
    if not prices:
        return None

    latest_row = sorted(scoped, key=lambda row: str(row.get('period', '')))[-1]
    latest_price = float(latest_row.get('price_per_kg', 0) or 0)
    avg_price = mean(prices)

    lines = [f"Market dataset — {crop_name} in {loc_name}:"]

    if year_filter:
        lines.append(
            f"Average price in {year_filter}: Rs {avg_price:.2f}/kg "
            f"({len(scoped)} periods, low Rs {min(prices):.2f}, high Rs {max(prices):.2f})."
        )
    elif any(keyword in normalized for keyword in ['average', 'avg', 'mean']):
        lines.append(
            f"Average across available records: Rs {avg_price:.2f}/kg "
            f"({len(scoped)} periods, low Rs {min(prices):.2f}, high Rs {max(prices):.2f})."
        )
    else:
        lines.append(
            f"Latest period ({format_period_label(latest_row.get('period'))}): Rs {latest_price:.2f}/kg."
        )
        lines.append(
            f"Dataset average: Rs {avg_price:.2f}/kg (low Rs {min(prices):.2f}, high Rs {max(prices):.2f})."
        )

    lines.append("Open Market Price from the sidebar for charts and filters.")
    return '\n'.join(lines)


def build_market_not_found_reply(crop_name, location, market_rows):
    loc_key = normalize_text(location) if location else ''
    crop_key = normalize_text(crop_name) if crop_name else ''

    nearby_crops = sorted({
        clean_crop_name(row.get('crop_name'))
        for row in market_rows
        if loc_key and loc_key in normalize_text(row.get('district', '') + ' ' + row.get('location', ''))
    })
    nearby_crops = [name for name in nearby_crops if name][:8]

    if nearby_crops:
        crop_list = ', '.join(nearby_crops)
        return (
            f"I do not have {crop_name} price records for {location or 'that location'} in the project dataset. "
            f"Available crops there include: {crop_list}. "
            "Try one of those, or open Market Price from the sidebar."
        )

    return (
        f"I could not find market records for {crop_name or 'that crop'} in {location or 'that location'}. "
        "Check spelling (example: potato, Salem) or open Market Price from the sidebar."
    )


def get_market_price_db(crop_name, location=None):
    if not crop_name:
        return []

    query = MarketPrice.query.filter(MarketPrice.crop_name.ilike(f'%{crop_name}%'))
    if location:
        query = query.filter(MarketPrice.location.ilike(f'%{location}%'))
    return query.all()


def build_market_reply_db(crop_name, location, rows):
    if not rows:
        loc = location or 'your location'
        return f"I could not find market price data for {crop_name} in {loc}."

    prices = [float(row.price_per_kg or 0) for row in rows if row.price_per_kg is not None]
    latest = max(rows, key=lambda row: row.date_updated or row.id)
    loc = latest.location or (location or 'your location')
    latest_price = float(latest.price_per_kg or 0)
    return (
        f"For {crop_name} in {loc}, the latest stored price is Rs {latest_price:.2f} per kg. "
        f"Across the stored records, the average is Rs {mean(prices):.2f} per kg, "
        f"with a low of Rs {min(prices):.2f} and a high of Rs {max(prices):.2f}."
    )


def find_soil_info_by_district(district):
    district_key = normalize_text(district)
    for entry in TN_SOIL_INFORMATION:
        if normalize_text(entry.get('district')) == district_key:
            return entry
    return None


def is_market_intent(normalized_message):
    return any(keyword in normalized_message for keyword in ['market', 'price', 'rate', 'sell', 'rs', 'rupee', 'cost'])


def is_information_hub_intent(normalized_message):
    return any(keyword in normalized_message for keyword in ['information hub', 'district', 'soil', 'region', 'tamil nadu'])


def is_weather_intent(normalized_message):
    return any(keyword in normalized_message for keyword in ['weather', 'rain', 'temperature', 'forecast', 'climate'])


WEATHER_CITY_ALIASES = {
    'chenai': 'Chennai',
    'chennai': 'Chennai',
    'madras': 'Chennai',
    'madurai': 'Madurai',
    'coimbatore': 'Coimbatore',
    'kovai': 'Coimbatore',
    'salem': 'Salem',
    'salen': 'Salem',
    'trichy': 'Tiruchirappalli',
    'tiruchirappalli': 'Tiruchirappalli',
    'tiruchy': 'Tiruchirappalli',
    'erode': 'Erode',
    'thanjavur': 'Thanjavur',
    'tirunelveli': 'Tirunelveli',
    'vellore': 'Vellore',
    'kanyakumari': 'Kanyakumari',
}


def extract_weather_city_from_message(message, user=None):
    normalized = normalize_text(message)

    for alias, city in sorted(WEATHER_CITY_ALIASES.items(), key=lambda item: len(item[0]), reverse=True):
        if alias in normalized:
            return city

    district = extract_location_from_message(message, user)
    if district:
        return district

    if user:
        return user.district or user.location or 'Chennai'
    return 'Chennai'


def fetch_weather_for_chat(city):
    """Fetch current weather + short forecast for chat replies."""
    api_key = current_app.config.get('WEATHER_API_KEY')
    if not api_key:
        return None, 'Weather API key is not configured.'

    try:
        current_response = requests.get(
            'https://api.openweathermap.org/data/2.5/weather',
            params={'q': f'{city},IN', 'appid': api_key, 'units': 'metric'},
            timeout=10,
        )
        current_data = current_response.json()
        if current_response.status_code != 200:
            return None, current_data.get('message', 'Unable to fetch weather data.')

        lat = current_data.get('coord', {}).get('lat')
        lon = current_data.get('coord', {}).get('lon')
        forecast_response = requests.get(
            'https://api.openweathermap.org/data/2.5/forecast',
            params={'lat': lat, 'lon': lon, 'appid': api_key, 'units': 'metric'},
            timeout=10,
        )
        forecast_data = forecast_response.json()
        if forecast_response.status_code != 200:
            return None, forecast_data.get('message', 'Unable to fetch forecast data.')

        weather = current_data.get('weather') or [{}]
        current = {
            'city': current_data.get('name', city),
            'country': current_data.get('sys', {}).get('country', 'IN'),
            'temperature': round(float(current_data.get('main', {}).get('temp', 0) or 0), 1),
            'humidity': int(current_data.get('main', {}).get('humidity', 0) or 0),
            'wind_speed': round(float(current_data.get('wind', {}).get('speed', 0) or 0), 1),
            'description': (weather[0].get('description') or '-').title(),
            'icon': weather[0].get('icon', ''),
        }
        forecast_days = summarize_forecast_days(forecast_data.get('list', []))
        return {
            'current': current,
            'forecast_days': forecast_days,
            'advice': build_weather_advice(current, forecast_days),
        }, None

    except requests.RequestException:
        return None, 'Weather service is currently unreachable.'


def build_weather_chat_reply(weather_data):
    current = weather_data['current']
    forecast_days = weather_data.get('forecast_days') or []
    advice = weather_data.get('advice') or {}

    lines = [
        f"Weather in {current.get('city', 'your area')}: {current.get('description', '-')}.",
        (
            f"Now: {current.get('temperature', '-')}°C, humidity {current.get('humidity', '-')}%, "
            f"wind {current.get('wind_speed', '-')} m/s."
        ),
    ]

    for day in forecast_days[:3]:
        lines.append(
            f"{day.get('label', day.get('date', 'Day'))}: "
            f"{day.get('min_temp', '-')}–{day.get('max_temp', '-')}°C, "
            f"rain chance {day.get('rain_probability', '-')}%, {day.get('description', '-')}"
        )

    if advice:
        lines.append(
            f"Farming tip: {advice.get('sowing_status', '-')} — {advice.get('sowing_reason', '')}"
        )
        if advice.get('irrigation_advice'):
            lines.append(f"Irrigation: {advice.get('irrigation_advice')}")
        risk_notes = advice.get('risk_notes') or []
        if risk_notes:
            lines.append('Watch out: ' + ' '.join(risk_notes))

    lines.append('For the full 5-day chart, open Weather from the sidebar.')
    return '\n'.join(line for line in lines if line)


def get_protection_value(row, field_name):
    target_key = normalize_text(field_name)
    for key, value in (row or {}).items():
        if target_key in normalize_text(key):
            return value
    return '-'


def detect_crop_name(message, saved_crops, variety_rows, protection_rows, market_rows):
    normalized_message = apply_query_typos(message)
    alias_message = normalized_message.replace('gard', 'gourd').replace('paddy', 'rice')
    ranked = sorted(get_crop_candidate_names(saved_crops, variety_rows, protection_rows, market_rows), key=len, reverse=True)

    for crop_name in ranked:
        crop_key = normalize_text(crop_name)
        if crop_key and (crop_key in normalized_message or crop_key in alias_message):
            return crop_name

    crop_key_map = {normalize_text(name): name for name in ranked if name}
    close_matches = get_close_matches(alias_message, crop_key_map.keys(), n=1, cutoff=0.72)
    if close_matches:
        return crop_key_map[close_matches[0]]

    return None


def get_variety_matches(crop_name, variety_rows, user=None):
    if not crop_name:
        return []

    crop_key = normalize_text(crop_name)
    district_key = normalize_text(user.district if user else '')
    soil_key = normalize_text(user.soil_type if user else '')

    matches = []
    for row in variety_rows:
        names = (
            clean_crop_name(row.get('crop_name')),
            clean_crop_name(row.get('variety')),
            clean_crop_name(row.get('market_crop_name'))
        )
        if any(normalize_text(name) == crop_key for name in names if name):
            matches.append(row)

    if district_key:
        district_matches = [row for row in matches if normalize_text(row.get('district_name')) == district_key]
        if district_matches:
            matches = district_matches

    if soil_key:
        soil_matches = [row for row in matches if soil_key in normalize_text(row.get('soil_type'))]
        if soil_matches:
            matches = soil_matches

    return matches


def get_protection_match(crop_name, protection_rows):
    crop_key = normalize_text(crop_name)
    for row in protection_rows:
        if normalize_text(clean_crop_name(row.get('Crop'))) == crop_key:
            return row
    return None


def get_market_matches(crop_name, market_rows, user=None):
    if not crop_name:
        return []

    crop_key = normalize_text(crop_name)
    district_key = normalize_text(user.district if user else '')
    matches = []
    for row in market_rows:
        row_key = normalize_text(clean_crop_name(row.get('crop_name')))
        if row_key == crop_key or crop_key in row_key or row_key in crop_key:
            matches.append(row)

    if district_key:
        district_matches = [
            row for row in matches
            if district_key in normalize_text(row.get('district')) or district_key in normalize_text(row.get('location'))
        ]
        if district_matches:
            matches = district_matches

    return matches


def format_period_label(period):
    return str(period or '').replace('_', ' ').title()


def build_market_reply(crop_name, market_matches, user):
    if not market_matches:
        district_text = user.district if user and user.district else 'your district'
        return f"I could not find market price data for {crop_name} in {district_text}."

    latest_row = sorted(market_matches, key=lambda row: str(row.get('period', '')))[-1]
    prices = [float(row.get('price_per_kg', 0) or 0) for row in market_matches if row.get('price_per_kg') is not None]
    district_name = latest_row.get('district') or latest_row.get('location') or (user.district if user else 'your district')
    latest_price = float(latest_row.get('price_per_kg', 0) or 0)

    return (
        f"For {crop_name} in {district_name}, the latest dataset price is Rs {latest_price:.2f} per kg "
        f"for {format_period_label(latest_row.get('period'))}. Across the available records, the average is "
        f"Rs {mean(prices):.2f} per kg, with a low of Rs {min(prices):.2f} and a high of Rs {max(prices):.2f}."
    )


def build_crop_reply(crop_name, variety_matches, protection_match, market_matches, user):
    if not variety_matches and not protection_match and not market_matches:
        return (
            f"I could not find a strong dataset match for {crop_name}. "
            "Try asking with a crop name such as Tomato, Onion, Paddy, Groundnut, or the exact crop saved in your dashboard."
        )

    parts = [f"Here is a dataset-based summary for {crop_name}."]

    if variety_matches:
        row = variety_matches[0]
        durations = [int(item.get('duration_days', 0) or 0) for item in variety_matches if item.get('duration_days')]
        avg_duration = round(mean(durations)) if durations else row.get('duration_days', '-')
        avg_yields = [
            float(item.get('avg_yield', 0) or 0)
            for item in variety_matches
            if item.get('avg_yield') not in (None, '')
        ]
        yield_text = f"{mean(avg_yields):.1f}" if avg_yields else row.get('avg_yield', '-')
        parts.append(
            f"Soil: {row.get('soil_type', '-')}. Season: {row.get('season', '-')}. "
            f"Approximate duration: {avg_duration} days. Water need: {row.get('water_requirement', '-')}. "
            f"Suggested fertilizer: {row.get('fertilizer', '-')}. Irrigation: {row.get('irrigation_type', '-')}. "
            f"Average yield: {yield_text}."
        )

    if protection_match:
        parts.append(
            f"Pests: {get_protection_value(protection_match, 'Pests')}. "
            f"Diseases: {get_protection_value(protection_match, 'Diseases')}. "
            f"Pesticides: {get_protection_value(protection_match, 'Pesticides')}. "
            f"Control measures: {get_protection_value(protection_match, 'Control Measures')}. "
            f"Cost of cultivation: {get_protection_value(protection_match, 'Cost of Cultivation')} per acre."
        )

    # Prefer DB market prices (MarketPrice) instead of JSON market dataset.
    location = extract_location_from_message(f"{crop_name} {(user.district if user else '')}", user)
    db_prices = get_market_price_db(crop_name, location=location)
    if db_prices:
        latest = max(db_prices, key=lambda row: row.date_updated or row.id)
        parts.append(
            f"Latest market price for your area is Rs {float(latest.price_per_kg or 0):.2f} per kg "
            f"in {latest.location or (location or 'your location')}."
        )

    return ' '.join(parts)


def build_dashboard_reply(user, saved_crops):
    if not user:
        return "I could not load your profile right now."

    if not saved_crops:
        return (
            f"Your profile shows district: {user.district or user.location or '-'}, soil type: {user.soil_type or '-'}, "
            f"season: {user.season or '-'}, and preferred crops: {user.preferred_crops or '-'}. "
            "You do not have saved crops in the dashboard yet."
        )

    crop_names = ', '.join(clean_crop_name(crop.crop_variety) for crop in saved_crops[:5])
    total_area = sum(float(crop.land_area or 0) for crop in saved_crops)
    total_cost = sum(float(crop.total_cost or 0) for crop in saved_crops)
    return (
        f"You currently have {len(saved_crops)} saved crop record(s): {crop_names}. "
        f"Total land area is {total_area:.2f} hectares and tracked total cost is Rs {total_cost:.2f}. "
        f"Your profile district is {user.district or user.location or '-'} and soil type is {user.soil_type or '-'}."
    )


def build_recommendation_reply(user, saved_crops, variety_rows, market_rows):
    district_key = normalize_text(user.district if user else '')
    soil_key = normalize_text(user.soil_type if user else '')
    season_key = normalize_text(user.season if user else '')

    filtered = []
    for row in variety_rows:
        if soil_key and soil_key not in normalize_text(row.get('soil_type')):
            continue
        if season_key and season_key not in normalize_text(row.get('season')):
            continue
        filtered.append(row)

    crop_scores = {}
    for row in filtered:
        crop_name = clean_crop_name(row.get('market_crop_name') or row.get('variety') or row.get('crop_name'))
        if not crop_name:
            continue
        crop_scores.setdefault(crop_name, {'rows': [], 'prices': []})
        crop_scores[crop_name]['rows'].append(row)

    for row in market_rows:
        crop_name = clean_crop_name(row.get('crop_name'))
        if crop_name not in crop_scores:
            continue
        if district_key and district_key not in normalize_text(row.get('district')) and district_key not in normalize_text(row.get('location')):
            continue
        crop_scores[crop_name]['prices'].append(float(row.get('price_per_kg', 0) or 0))

    ranked = sorted(
        crop_scores.items(),
        key=lambda item: mean(item[1]['prices']) if item[1]['prices'] else 0,
        reverse=True
    )

    if not ranked:
        return "I could not build a strong recommendation from your saved profile yet. Add district, soil type, or season details to get better suggestions."

    lines = []
    for crop_name, info in ranked[:3]:
        row = info['rows'][0]
        line = (
            f"{crop_name}: soil {row.get('soil_type', '-')}, season {row.get('season', '-')}, "
            f"duration {row.get('duration_days', '-')} days, irrigation {row.get('irrigation_type', '-')}"
        )
        if info['prices']:
            line += f", average district price Rs {mean(info['prices']):.2f}/kg"
        lines.append(line)

    return "Based on your project data, these look like useful crop options: " + ' | '.join(lines)


def build_soil_reply(message, variety_rows, user=None):
    normalized_message = normalize_text(message)
    soil_names = unique_list(row.get('soil_type') for row in variety_rows)
    matched_soil = None

    for soil_name in sorted(soil_names, key=len, reverse=True):
        soil_key = normalize_text(soil_name)
        if soil_key and soil_key in normalized_message:
            matched_soil = soil_name
            break

    if not matched_soil and user and user.soil_type:
        matched_soil = user.soil_type

    if not matched_soil:
        return None

    soil_key = normalize_text(matched_soil)
    matches = [
        row for row in variety_rows
        if soil_key in normalize_text(row.get('soil_type'))
    ]

    if not matches:
        return f"I do not have crop records for {matched_soil} in the local dataset yet."

    crop_names = unique_list(
        clean_crop_name(row.get('market_crop_name') or row.get('variety') or row.get('crop_name'))
        for row in matches
    )
    sample_rows = matches[:3]
    examples = []
    for row in sample_rows:
        crop_name = clean_crop_name(row.get('market_crop_name') or row.get('variety') or row.get('crop_name'))
        examples.append(
            f"{crop_name}: season {row.get('season', '-')}, water {row.get('water_requirement', '-')}, "
            f"irrigation {row.get('irrigation_type', '-')}"
        )

    return (
        f"{matched_soil} is suitable for crops such as {', '.join(crop_names[:8])}. "
        f"From the project dataset: {' | '.join(examples)}. "
        "For better results, confirm drainage and organic matter before choosing the final crop."
    )


def build_general_pest_reply(crop_name, protection_rows):
    if crop_name:
        protection_match = get_protection_match(crop_name, protection_rows)
        if protection_match:
            return (
                f"For {crop_name}, common pests are {get_protection_value(protection_match, 'Pests')}. "
                f"Common diseases are {get_protection_value(protection_match, 'Diseases')}. "
                f"Suggested control measures: {get_protection_value(protection_match, 'Control Measures')}. "
                f"Pesticide options in the dataset: {get_protection_value(protection_match, 'Pesticides')}. "
                "Use pesticides only at the recommended dose and check with a local agriculture officer if infestation is severe."
            )

    sample_crops = unique_list(row.get('Crop') for row in protection_rows[:8])
    return (
        "To control crop pests, first identify the crop and pest, remove infected plant parts, keep field sanitation, "
        "use neem oil or pheromone/sticky traps where suitable, rotate crops, and spray only when pest levels cross the safe threshold. "
        f"I have specific pest data for crops like {', '.join(sample_crops)}. Try asking: 'tomato pest control' or 'brinjal pests'."
    )


def is_advisory_question(normalized_message):
    advisory_keywords = [
        'yellow', 'leaf', 'leaves', 'spot', 'spots', 'wilting', 'wilt', 'dry', 'curl', 'rot',
        'why', 'how', 'what', 'when', 'problem', 'issue', 'damage', 'deficiency', 'fertilizer',
        'irrigation', 'drip', 'spray', 'medicine', 'treatment', 'cultivation', 'grow', 'growing'
    ]
    return any(keyword in normalized_message for keyword in advisory_keywords)


def is_plain_crop_lookup(normalized_message, crop_name):
    if not crop_name:
        return False

    crop_key = normalize_text(crop_name)
    simple_phrases = {
        crop_key,
        f'{crop_key} details',
        f'{crop_key} information',
        f'tell me about {crop_key}',
        f'about {crop_key}',
    }
    return normalized_message in simple_phrases


def build_symptom_fallback_reply(message, crop_name):
    crop_text = crop_name or 'the crop'
    return (
        f"For {crop_text}, yellowing or weak leaves can come from nitrogen deficiency, waterlogging, poor drainage, "
        "root damage, pest attack, or disease. First check whether yellowing starts from older leaves or young leaves, "
        "inspect the underside of leaves for insects, and check if the soil is too wet. Apply balanced fertilizer only "
        "after checking the field condition, improve drainage if water is standing, and contact a local agriculture officer "
        "if yellowing spreads quickly or leaf spots are present."
    )


def build_ai_system_prompt(user, saved_crops):
    crop_names = ', '.join(clean_crop_name(crop.crop_variety) for crop in saved_crops[:5]) or 'none saved'
    district = (user.district or user.location) if user else '-'
    soil_type = user.soil_type if user else '-'
    season = user.season if user else '-'
    preferred_crops = user.preferred_crops if user else '-'
    return (
        "You are an agricultural assistant for The Great Crop Escape, a Tamil Nadu farmer support app. "
        "Give practical, concise farming guidance in clear language. Prefer India/Tamil Nadu context when useful. "
        "Do not invent live weather, live market prices, government rules, or user dashboard data. "
        "For pesticide, disease, health, finance, or legal matters, give cautious general guidance and suggest checking "
        "with a local agriculture officer or qualified expert before acting. "
        f"User profile context: district={district or '-'}, soil={soil_type or '-'}, "
        f"season={season or '-'}, preferred crops={preferred_crops or '-'}, saved crops={crop_names}."
    )


def extract_gemini_text(response_data):
    candidates = response_data.get('candidates') or []
    if not candidates:
        return ''

    parts = candidates[0].get('content', {}).get('parts') or []
    return ' '.join(part.get('text', '') for part in parts if part.get('text')).strip()


def ask_gemini(message, user, saved_crops):
    api_key = current_app.config.get('GEMINI_API_KEY')
    if not api_key:
        return None

    model = current_app.config.get('GEMINI_MODEL') or 'gemini-2.5-flash'
    response = requests.post(
        f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
        params={'key': api_key},
        json={
            'systemInstruction': {
                'parts': [{'text': build_ai_system_prompt(user, saved_crops)}]
            },
            'contents': [
                {
                    'role': 'user',
                    'parts': [{'text': message}]
                }
            ],
            'generationConfig': {
                'temperature': 0.35,
                'maxOutputTokens': 500
            }
        },
        timeout=20,
    )
    response.raise_for_status()
    return extract_gemini_text(response.json()) or None


def extract_openrouter_text(response_data):
    choices = response_data.get('choices') or []
    if not choices:
        return ''

    content = choices[0].get('message', {}).get('content', '')
    if isinstance(content, list):
        return ' '.join(item.get('text', '') for item in content if isinstance(item, dict)).strip()
    return str(content or '').strip()


def ask_openrouter(message, user, saved_crops):
    api_key = current_app.config.get('OPENROUTER_API_KEY')
    if not api_key:
        return None

    model = current_app.config.get('OPENROUTER_MODEL') or 'openrouter/free'
    response = requests.post(
        'https://openrouter.ai/api/v1/chat/completions',
        headers={
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json',
            'HTTP-Referer': request.host_url.rstrip('/'),
            'X-Title': 'The Great Crop Escape'
        },
        json={
            'model': model,
            'messages': [
                {'role': 'system', 'content': build_ai_system_prompt(user, saved_crops)},
                {'role': 'user', 'content': message}
            ],
            'temperature': 0.35,
            'max_tokens': 500
        },
        timeout=25,
    )
    response.raise_for_status()
    return extract_openrouter_text(response.json()) or None


def ask_ai_provider(provider, message, user, saved_crops):
    if provider == 'gemini':
        return ask_gemini(message, user, saved_crops)
    if provider == 'openrouter':
        return ask_openrouter(message, user, saved_crops)
    return None


def build_ai_reply(message, user, saved_crops):
    provider_order = [
        provider.strip().lower()
        for provider in str(current_app.config.get('AI_PROVIDER_ORDER') or 'gemini,openrouter').split(',')
        if provider.strip()
    ]

    for provider in provider_order:
        try:
            reply = ask_ai_provider(provider, message, user, saved_crops)
            if reply:
                return reply, provider
        except requests.RequestException as error:
            current_app.logger.warning('AI provider %s failed: %s', provider, error)

    return None, None


def build_dataset_chat_reply(message, user, saved_crops, variety_rows, protection_rows, market_rows):
    normalized_message = normalize_text(message)
    crop_name = detect_crop_name(message, saved_crops, variety_rows, protection_rows, market_rows)

    if any(keyword in normalized_message for keyword in ['my profile', 'my crop', 'dashboard', 'saved crop', 'my farm', 'my details']):
        return build_dashboard_reply(user, saved_crops), True
    if any(keyword in normalized_message for keyword in ['recommend', 'suggest', 'best crop', 'which crop', 'suitable crop']):
        return build_recommendation_reply(user, saved_crops, variety_rows, market_rows), True
    if any(keyword in normalized_message for keyword in ['market', 'price', 'rate', 'sell']):
        if not crop_name:
            return "Tell me the crop name for the market check, for example: tomato price, onion market rate, or paddy price in my district.", True
        return build_market_reply(crop_name, get_market_matches(crop_name, market_rows, user), user), True
    if is_advisory_question(normalized_message):
        if any(keyword in normalized_message for keyword in ['pest', 'pests', 'disease', 'diseases', 'control']):
            return build_general_pest_reply(crop_name, protection_rows), False
        if any(keyword in normalized_message for keyword in ['yellow', 'leaf', 'leaves', 'spot', 'spots', 'wilting', 'wilt', 'dry', 'curl', 'rot']):
            return build_symptom_fallback_reply(message, crop_name), False
        return (
            "I can help with this farming question, but I need the AI service for a more natural advisory answer. "
            "If the AI service is unavailable, try asking a specific dataset query such as 'onion rate' or 'tomato pest control'."
        ), False
    if 'soil' in normalized_message:
        soil_reply = build_soil_reply(message, variety_rows, user)
        if soil_reply:
            return soil_reply, True
    if is_plain_crop_lookup(normalized_message, crop_name):
        return build_crop_reply(
            crop_name,
            get_variety_matches(crop_name, variety_rows, user),
            get_protection_match(crop_name, protection_rows),
            get_market_matches(crop_name, market_rows, user),
            user
        ), True

    return (
        "I can answer from this project's data about crop details, fertilizer, irrigation, pests, diseases, "
        "cost of cultivation, market price by district, and your saved dashboard crops. Try asking something like "
        "'tomato price in my district', 'recommend a crop for my soil', or 'show my saved crop summary'."
    ), False


def build_weather_advice(current, forecast_days):
    total_rain = sum(day.get('rain_mm', 0) for day in forecast_days)
    avg_rain_probability = mean([day.get('rain_probability', 0) for day in forecast_days]) if forecast_days else 0
    max_daily_rain = max([day.get('rain_mm', 0) for day in forecast_days], default=0)
    windy = current.get('wind_speed', 0) >= 10

    if max_daily_rain >= 50:
        sowing_status = 'Delay seeding'
        sowing_reason = 'Heavy rain is likely. Wait until the field drains to avoid seed washout and fungal issues.'
    elif total_rain >= 20 and avg_rain_probability >= 45:
        sowing_status = 'Good seeding window'
        sowing_reason = 'Useful rainfall is expected this week, so rainfed sowing can be planned if the field is ready.'
    elif total_rain >= 8:
        sowing_status = 'Seed with caution'
        sowing_reason = 'Some rain is expected, but moisture may be uneven. Keep irrigation backup ready.'
    else:
        sowing_status = 'Wait or irrigate'
        sowing_reason = 'Rainfall looks low for germination. Delay seeding or irrigate before sowing.'

    irrigation_advice = (
        'Skip irrigation before rainy days and drain low-lying plots.'
        if total_rain >= 20
        else 'Plan light irrigation for nursery beds and newly sown fields.'
    )

    spray_advice = (
        'Avoid pesticide or fertilizer spray during high rain probability days.'
        if avg_rain_probability >= 50
        else 'Spray windows look better, but avoid windy afternoons.'
    )

    risk_notes = []
    if windy:
        risk_notes.append('Wind is high; avoid spraying and support young plants.')
    if current.get('humidity', 0) >= 75 and avg_rain_probability >= 45:
        risk_notes.append('High humidity with rain can increase fungal disease risk.')
    if current.get('temperature', 0) >= 35:
        risk_notes.append('High temperature can stress seedlings; prefer evening irrigation.')

    return {
        'sowing_status': sowing_status,
        'sowing_reason': sowing_reason,
        'irrigation_advice': irrigation_advice,
        'spray_advice': spray_advice,
        'risk_notes': risk_notes,
        'total_expected_rain_mm': round(total_rain, 1),
        'average_rain_probability': round(avg_rain_probability),
    }


def summarize_forecast_days(forecast_items):
    grouped = {}
    for item in forecast_items:
        day_key = item.get('dt_txt', '').split(' ')[0]
        if not day_key:
            continue

        grouped.setdefault(day_key, {
            'temps': [],
            'humidity': [],
            'rain_probability': [],
            'rain_mm': 0,
            'descriptions': [],
        })
        bucket = grouped[day_key]
        bucket['temps'].append(float(item.get('main', {}).get('temp', 0) or 0))
        bucket['humidity'].append(float(item.get('main', {}).get('humidity', 0) or 0))
        bucket['rain_probability'].append(float(item.get('pop', 0) or 0) * 100)
        bucket['rain_mm'] += float(item.get('rain', {}).get('3h', 0) or 0)
        weather = item.get('weather') or []
        if weather:
            bucket['descriptions'].append(weather[0].get('description', ''))

    forecast_days = []
    for day_key, bucket in sorted(grouped.items())[:5]:
        temps = bucket['temps']
        probabilities = bucket['rain_probability']
        descriptions = [description for description in bucket['descriptions'] if description]
        forecast_days.append({
            'date': day_key,
            'label': day_key,
            'min_temp': round(min(temps), 1) if temps else 0,
            'max_temp': round(max(temps), 1) if temps else 0,
            'humidity': round(mean(bucket['humidity'])) if bucket['humidity'] else 0,
            'rain_probability': round(max(probabilities)) if probabilities else 0,
            'rain_mm': round(bucket['rain_mm'], 1),
            'description': descriptions[0].title() if descriptions else '-',
        })

    return forecast_days


@api_bp.route('/api/weather-forecast', methods=['GET'])
@login_required
def get_weather_forecast():
    """Fetch current weather and forecast through the server using the configured API key."""

    city = request.args.get('city', '').strip() or 'Chennai'
    weather_data, error = fetch_weather_for_chat(city)

    if weather_data:
        return jsonify(weather_data), 200

    status_code = 500 if 'not configured' in (error or '').lower() else 502
    return jsonify({'error': error or 'Unable to fetch weather data.'}), status_code


# ============================================
# CROP DATA ROUTE
# ============================================

@api_bp.route('/api/crop-data', methods=['GET'])
@login_required
def get_crop_data():
    """Get crop variety data filtered from CropDatabase (DB)"""

    try:
        soil_type = request.args.get('soil_type', '').strip()
        season = request.args.get('season', '').strip()
        crop_name = request.args.get('crop_name', '').strip()

        query = CropDatabase.query

        if soil_type and soil_type != 'All':
            query = query.filter(CropDatabase.soil_type.ilike(f'%{soil_type}%'))

        if season:
            query = query.filter(CropDatabase.season.ilike(f'%{season}%'))

        if crop_name:
            query = query.filter(
                (CropDatabase.crop_name.ilike(f'%{crop_name}%')) |
                (CropDatabase.variety.ilike(f'%{crop_name}%'))
            )

        crops = [crop.to_dict() for crop in query.limit(200).all()]
        return jsonify({'crops': crops}), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ============================================
# MARKET PRICES ROUTE
# ============================================

@api_bp.route('/api/market-prices', methods=['GET'])
@login_required
def get_market_prices():
    """Get market prices filtered from MarketPrice (DB)"""

    try:
        location = request.args.get('location', '').strip()
        crop_name = request.args.get('crop_name', '').strip()

        query = MarketPrice.query

        if location:
            query = query.filter(MarketPrice.location.ilike(f'%{location}%'))

        if crop_name:
            query = query.filter(MarketPrice.crop_name.ilike(f'%{crop_name}%'))

        prices = [price.to_dict() for price in query.limit(200).all()]
        return jsonify({'prices': prices, 'message': 'No prices found for the given filters' if not prices else ''}), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ============================================
# CHAT RESPONSE BUILDERS
# ============================================

def chat_card(card_type, title, body, badge=None, link=None, link_label=None):
    card = {
        'type': card_type,
        'title': title,
        'body': body,
        'badge': badge or 'Assistant',
    }
    if link:
        card['link'] = link
        card['link_label'] = link_label or 'Open page'
    return card


def make_chat_payload(intent, confidence, source, cards, response=None):
    cards = cards or []
    plain = response or '\n\n'.join(card.get('body', '') for card in cards if card.get('body'))
    return {
        'response': plain,
        'intent': intent,
        'confidence': confidence,
        'source': source,
        'cards': cards,
    }


def build_weather_cards(weather_data):
    current = weather_data['current']
    forecast_days = weather_data.get('forecast_days') or []
    advice = weather_data.get('advice') or {}

    cards = [
        chat_card(
            'dataset',
            f"Current weather — {current.get('city', 'Area')}",
            (
                f"{current.get('description', '-')}\n"
                f"Temperature: {current.get('temperature', '-')}°C\n"
                f"Humidity: {current.get('humidity', '-')}%\n"
                f"Wind: {current.get('wind_speed', '-')} m/s"
            ),
            badge='Live weather API',
            link='/weather',
            link_label='Full weather dashboard',
        )
    ]

    if forecast_days:
        forecast_lines = [
            f"{day.get('label', day.get('date', 'Day'))}: "
            f"{day.get('min_temp', '-')}-{day.get('max_temp', '-')}°C, "
            f"rain chance {day.get('rain_probability', '-')}%, {day.get('description', '-')}"
            for day in forecast_days[:3]
        ]
        cards.append(chat_card('dataset', '3-day forecast', '\n'.join(forecast_lines), badge='Forecast'))

    if advice:
        risk_notes = advice.get('risk_notes') or []
        advice_body = (
            f"{advice.get('sowing_status', '-')}: {advice.get('sowing_reason', '')}\n"
            f"Irrigation: {advice.get('irrigation_advice', '-')}\n"
            f"Spray: {advice.get('spray_advice', '-')}"
        )
        if risk_notes:
            advice_body += '\nWatch out: ' + ' '.join(risk_notes)
        cards.append(chat_card('dataset', 'Farming advice', advice_body.strip(), badge='Field guidance'))

    return cards


def detect_chat_intent(normalized_message):
    if is_weather_intent(normalized_message):
        return 'weather'
    if is_market_intent(normalized_message):
        return 'market'
    if is_information_hub_intent(normalized_message):
        return 'information'
    if any(keyword in normalized_message for keyword in ['recommend', 'suggest', 'best crop', 'variety', 'crop']):
        return 'crop'
    if is_advisory_question(normalized_message):
        return 'advisory'
    return 'general'


# ============================================
# CHAT ROUTE
# ============================================

@api_bp.route('/api/chat', methods=['POST'])
@login_required
def chat():
    """Structured dataset-first chat endpoint with optional AI outlook."""

    try:
        data = request.get_json() or {}
        message = (data.get('message') or '').strip()

        if not message:
            return jsonify({'error': 'Message is required'}), 400

        user, saved_crops = get_user_context()
        normalized_message = normalize_text(message)
        intent = detect_chat_intent(normalized_message)

        if is_weather_intent(normalized_message):
            city = extract_weather_city_from_message(message, user)
            weather_data, error = fetch_weather_for_chat(city)
            if weather_data:
                cards = build_weather_cards(weather_data)
                payload = make_chat_payload('weather', 'high', 'weather-api', cards)
                return jsonify(payload), 200

            body = (
                f"I could not fetch live weather for {city} right now"
                f"{f' ({error})' if error else ''}."
            )
            cards = [
                chat_card('info', 'Weather unavailable', body, badge='Try again'),
                chat_card('info', 'Weather page', 'Open the Weather page for charts and forecasts.', badge='Navigation', link='/weather', link_label='Open Weather'),
            ]
            return jsonify(make_chat_payload('weather', 'low', 'weather-fallback', cards)), 200

        if is_market_intent(normalized_message):
            variety_rows, protection_rows, market_rows = get_dataset_context()
            crop_name = detect_crop_name(message, saved_crops, variety_rows, protection_rows, market_rows)
            if not crop_name:
                cards = [chat_card(
                    'info',
                    'Need more details',
                    "Tell me crop and location, for example: 'potato price in Salem' or 'tomato average last year in Madurai'.",
                    badge='Hint',
                )]
                return jsonify(make_chat_payload('market', 'low', 'market-hint', cards)), 200

            location = extract_location_from_message(message, user)
            matches = get_market_matches_for_query(crop_name, location, market_rows)
            dataset_reply = build_market_dataset_reply(crop_name, location, matches, message)

            if not dataset_reply:
                body = build_market_not_found_reply(crop_name, location, market_rows)
                cards = [
                    chat_card('info', 'No matching records', body, badge='Dataset miss', link='/market-price', link_label='Open Market Price'),
                ]
                return jsonify(make_chat_payload('market', 'low', 'market-dataset-miss', cards)), 200

            cards = [
                chat_card(
                    'dataset',
                    f'Market prices — {crop_name}',
                    dataset_reply.replace('Open Market Price from the sidebar for charts and filters.', '').strip(),
                    badge='Verified dataset',
                    link='/market-price',
                    link_label='Open Market Price',
                )
            ]

            if wants_live_market_insight(apply_query_typos(message)):
                ai_prompt = (
                    f"User question: {message}\n"
                    f"Verified dataset answer:\n{dataset_reply}\n"
                    "Give a 2-line practical selling outlook based only on these numbers. "
                    "Do not say data is missing."
                )
                ai_reply, provider = build_ai_reply(ai_prompt, user, saved_crops)
                if ai_reply:
                    cards.append(chat_card('ai', 'Selling outlook', ai_reply, badge=f'{provider.title()} insight'))
                    payload = make_chat_payload('market', 'high', f'market-dataset+{provider}', cards)
                    return jsonify(payload), 200

            return jsonify(make_chat_payload('market', 'high', 'market-dataset', cards)), 200

        if is_information_hub_intent(normalized_message) and any(k in normalized_message for k in ['soil', 'district', 'region']):
            district = extract_location_from_message(message, user)
            if district:
                soil_info = find_soil_info_by_district(district)
                if soil_info:
                    soils = ', '.join(soil_info.get('soils') or [])
                    body = (
                        f"District: {soil_info.get('district')}\n"
                        f"Region: {soil_info.get('region')}\n"
                        f"Soil types: {soil_info.get('soil_type')}\n"
                        f"Common soils: {soils}"
                    )
                    cards = [chat_card(
                        'dataset',
                        'Information Hub — Tamil Nadu soils',
                        body,
                        badge='Information Hub',
                        link='/information-hub',
                        link_label='Open Information Hub',
                    )]
                    return jsonify(make_chat_payload('information', 'high', 'information-hub', cards)), 200

        variety_rows, protection_rows, market_rows = get_dataset_context()
        dataset_reply, handled_by_dataset = build_dataset_chat_reply(
            message,
            user,
            saved_crops,
            variety_rows,
            protection_rows,
            market_rows
        )

        if handled_by_dataset:
            link = '/crop-variety'
            link_label = 'Open Crop Variety'
            if intent == 'market':
                link, link_label = '/market-price', 'Open Market Price'
            cards = [chat_card('dataset', 'Project dataset answer', dataset_reply, badge='Verified dataset', link=link, link_label=link_label)]
            return jsonify(make_chat_payload(intent, 'high', 'dataset', cards)), 200

        ai_reply, provider = build_ai_reply(message, user, saved_crops)
        if ai_reply:
            cards = [chat_card('ai', 'AI advisory', ai_reply, badge=f'{provider.title()} answer')]
            return jsonify(make_chat_payload(intent, 'medium', provider, cards)), 200

        cards = [chat_card(
            'info',
            'Try a specific question',
            dataset_reply,
            badge='Guidance',
            link='/chat-bot',
            link_label='Example questions',
        )]
        return jsonify(make_chat_payload(intent, 'low', 'dataset-fallback', cards)), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ============================================
# STATISTICS ROUTE
# ============================================

@api_bp.route('/api/statistics', methods=['GET'])
@login_required
def get_statistics():
    """Get user statistics"""

    try:
        user_id = session['user_id']
        user = User.query.get(user_id)

        total_crops = Crop.query.filter_by(user_id=user_id).count()
        total_cost = sum(crop.total_cost for crop in Crop.query.filter_by(user_id=user_id).all())
        total_land_area = sum(crop.land_area for crop in Crop.query.filter_by(user_id=user_id).all())

        return jsonify({
            'user': user.to_dict(),
            'statistics': {
                'total_crops': total_crops,
                'total_cost': total_cost,
                'total_land_area': total_land_area,
                'avg_cost_per_hectare': total_cost / total_land_area if total_land_area > 0 else 0
            }
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ============================================
# SEARCH CROPS ROUTE
# ============================================

@api_bp.route('/api/search-crops', methods=['GET'])
@login_required
def search_crops():
    """Search crops in database"""

    try:
        query_text = request.args.get('q', '').strip()

        if not query_text:
            return jsonify({'crops': []}), 200

        crops = CropDatabase.query.filter(
            (CropDatabase.crop_name.ilike(f'%{query_text}%')) |
            (CropDatabase.variety.ilike(f'%{query_text}%'))
        ).limit(10).all()

        return jsonify({
            'crops': [crop.to_dict() for crop in crops]
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 500
