import os

from dotenv import load_dotenv
from flask import Flask, render_template, session, redirect, url_for, jsonify

load_dotenv()

# Import config
from config import config
# Import database and models
from database.models import db, User
from database.init_db import init_database
from data.tn_soil_information import TN_SOIL_INFORMATION, SOIL_IMAGE_MAP

# TN_SOIL_INFORMATION and SOIL_IMAGE_MAP live in data.tn_soil_information

SOIL_CARDS = [
    {
        "title": "Alluvial Soil",
        "image": "soil_image/alluvial.jpg",
        "tag": "SOIL IMAGE / TEXTURE",
        "advantages": ["Very high fertility, rich in nutrients like potash and lime", "Excellent water retention for paddy cultivation", "Easy to till and manage"],
        "crops": "Paddy, Sugarcane, Banana",
        "water": "Moderate to high water requirement, ideal for irrigated agriculture and multiple cropping seasons",
        "found_in": ["Thanjavur (Cauvery Delta)", "Tiruvarur (Cauvery Delta)", "Nagapattinam (Cauvery Delta)"],
    },
    {
        "title": "Black Soil",
        "image": "soil_image/black_soil.webp",
        "tag": "SOIL IMAGE / TEXTURE",
        "advantages": ["High moisture retention and less frequent irrigation", "Rich in clay and nutrients", "Supports deep root growth"],
        "crops": "Cotton, Sugarcane, Sunflower",
        "water": "Moderate water requirement because the soil stores water well and suits long-duration crops",
        "found_in": ["Coimbatore (Western)", "Erode (Western)", "Tiruppur (Western)", "Madurai (Southern)"],
    },
    {
        "title": "Forest Soil",
        "image": "soil_image/forest_soil.jpg",
        "tag": "SOIL IMAGE / TEXTURE",
        "advantages": ["High organic matter and humus", "Good for plant growth and biodiversity", "Naturally supports nutrient cycling"],
        "crops": "Tea, Coffee, Spices",
        "water": "Moderate to high water requirement, suitable for plantation crops and moisture-rich hill conditions",
        "found_in": ["Nilgiris (Hilly)", "Hilly regions (Tamil Nadu uplands)"],
    },
    {
        "title": "Laterite Soil",
        "image": "soil_image/laterite-soil.jpg",
        "tag": "SOIL IMAGE / TEXTURE",
        "advantages": ["Good drainage system", "Suitable for plantation crops", "Rich in iron and aluminum"],
        "crops": "Coconut, Cashew, Rubber",
        "water": "Moderate water requirement, performs well in high rainfall areas but needs fertilizers for better yield",
        "found_in": ["Kanyakumari (Southern)", "Tenkasi (Southern)", "Dindigul (Southern)"],
    },
    {
        "title": "Limestone Soil",
        "image": "soil_image/limestone.jpg",
        "tag": "SOIL IMAGE / TEXTURE",
        "advantages": ["Rich in calcium content", "Improves soil structure and aeration", "Supports certain crop growth"],
        "crops": "Pulses, Maize, Oilseeds",
        "water": "Moderate water requirement and better productivity when supported with organic matter",
        "found_in": ["Ariyalur (Central)"],
    },
    {
        "title": "Red Soil",
        "image": "soil_image/red soil.jpg",
        "tag": "SOIL IMAGE / TEXTURE",
        "advantages": ["Good drainage with no waterlogging", "Suitable for dry farming", "Easy to cultivate"],
        "crops": "Millets, Groundnut, Pulses",
        "water": "Low water requirement and strong response to fertilizers",
        "found_in": ["Salem (Western)", "Dharmapuri (Western)", "Krishnagiri (Western)", "Sivagangai (Southern)"],
    },
    {
        "title": "Saline Soil",
        "image": "soil_image/saline-soil.webp",
        "tag": "SOIL IMAGE / TEXTURE",
        "advantages": ["Can be used for salt-tolerant crops", "Suitable for aquaculture such as fish and shrimp farming", "Supports coastal agriculture systems"],
        "crops": "Coconut, Barley, Cotton",
        "water": "Managed water requirement with soil treatment like leaching and gypsum for better farming use",
        "found_in": ["Ramanathapuram (Southern coastal area)", "Nagapattinam (Cauvery Delta coastal area)"],
    },
    {
        "title": "Sandy Soil",
        "image": "soil_image/sandy.jpg",
        "tag": "SOIL IMAGE / TEXTURE",
        "advantages": ["Excellent drainage", "Easy to work and cultivate", "Warms up quickly for faster germination"],
        "crops": "Groundnut, Watermelon, Vegetables",
        "water": "Frequent watering and fertilizer support are needed because the soil drains quickly",
        "found_in": ["Chennai (Northern)", "Coastal regions (Tamil Nadu coast)"],
    },
]

SEASON_CARDS = [
    {"title": "Kuruvai", "image": "images/season-placeholder.jpg", "period": "June to September", "crops": "Paddy, Maize, Cotton"},
    {"title": "Samba", "image": "images/season-placeholder.jpg", "period": "August to January", "crops": "Paddy, Sugarcane, Banana"},
    {"title": "Navarai", "image": "images/season-placeholder.jpg", "period": "December to March", "crops": "Paddy, Pulses, Groundnut"},
    {"title": "Kharif", "image": "images/season-placeholder.jpg", "period": "June to October", "crops": "Rice, Maize, Cotton, Millets"},
    {"title": "Rabi", "image": "images/season-placeholder.jpg", "period": "October to March", "crops": "Pulses, Groundnut, Wheat, Vegetables"},
    {"title": "Summer Season", "image": "images/season-placeholder.jpg", "period": "March to June", "crops": "Vegetables, Watermelon, Sunflower"},
    {"title": "Monsoon Season", "image": "images/season-placeholder.jpg", "period": "June to November", "crops": "Paddy, Sugarcane, Turmeric"},
    {"title": "Winter Season", "image": "images/season-placeholder.jpg", "period": "November to February", "crops": "Pulses, Oilseeds, Vegetables"},
    {"title": "Dry Season Farming", "image": "images/season-placeholder.jpg", "period": "Low Rainfall Periods", "crops": "Millets, Groundnut, Pulses"},
    {"title": "Plantation Season", "image": "images/season-placeholder.jpg", "period": "Throughout the Year", "crops": "Tea, Coffee, Coconut, Rubber"},
]

IRRIGATION_CARDS = [
    {"title": "Drip Irrigation", "image": "images/irrigation-placeholder.jpg", "advantages": "Saves water, reduces weed growth, improves yield", "crops": "Sugarcane, Banana, Grapes, Vegetables", "why": "Provides water directly to plant roots", "water_saving": "Very High", "soil": "Sandy, Loamy", "subsidy": "Yes", "maintenance": "Moderate"},
    {"title": "Sprinkler Irrigation", "image": "images/irrigation-placeholder.jpg", "advantages": "Uniform water distribution, suitable for uneven land", "crops": "Groundnut, Pulses, Vegetables", "why": "Sprays water like rainfall", "water_saving": "High", "soil": "Sandy, Red Soil", "subsidy": "Yes", "maintenance": "Moderate"},
    {"title": "Surface Irrigation", "image": "images/irrigation-placeholder.jpg", "advantages": "Simple and low-cost method", "crops": "Paddy, Wheat", "why": "Uses gravity flow across field surface", "water_saving": "Low", "soil": "Clay Soil", "subsidy": "Limited", "maintenance": "Low"},
    {"title": "Flood Irrigation", "image": "images/irrigation-placeholder.jpg", "advantages": "Easy to implement in large fields", "crops": "Paddy, Sugarcane", "why": "Entire field is flooded with water", "water_saving": "Low", "soil": "Clayey Soil", "subsidy": "No", "maintenance": "Low"},
    {"title": "Furrow Irrigation", "image": "images/irrigation-placeholder.jpg", "advantages": "Efficient row crop irrigation", "crops": "Cotton, Maize, Sugarcane", "why": "Water flows through furrows between crop rows", "water_saving": "Moderate", "soil": "Loamy Soil", "subsidy": "Yes", "maintenance": "Low"},
    {"title": "Rain Gun Irrigation", "image": "images/irrigation-placeholder.jpg", "advantages": "Covers large area quickly", "crops": "Groundnut, Maize, Fodder Crops", "why": "Uses high-pressure water spraying", "water_saving": "High", "soil": "Dry and Sandy Soil", "subsidy": "Yes", "maintenance": "High"},
    {"title": "Subsurface Irrigation", "image": "images/irrigation-placeholder.jpg", "advantages": "Minimizes evaporation loss", "crops": "Vegetables, Orchard Crops", "why": "Water supplied below soil surface", "water_saving": "Very High", "soil": "Sandy Loam", "subsidy": "Limited", "maintenance": "High"},
    {"title": "Center Pivot Irrigation", "image": "images/irrigation-placeholder.jpg", "advantages": "Automated irrigation for large farms", "crops": "Maize, Wheat, Fodder", "why": "Rotating sprinkler system waters crops evenly", "water_saving": "High", "soil": "Flat Land", "subsidy": "Limited", "maintenance": "High"},
    {"title": "Manual Irrigation", "image": "images/irrigation-placeholder.jpg", "advantages": "Very low setup cost", "crops": "Small vegetable gardens", "why": "Water applied manually using buckets or pipes", "water_saving": "Low", "soil": "All Soil Types", "subsidy": "No", "maintenance": "Low"},
    {"title": "Check Basin Irrigation", "image": "images/irrigation-placeholder.jpg", "advantages": "Good water control in level fields", "crops": "Paddy, Orchard Crops", "why": "Water held in small basins around crops", "water_saving": "Moderate", "soil": "Clay and Loamy Soil", "subsidy": "Limited", "maintenance": "Low"},
]

def create_app(config_name=None):
    if config_name is None:
       config_name = os.environ.get('APP_ENV', 'development')
    
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    
    # Initialize database
    db.init_app(app)
    
    # ============================================
    # REGISTER BLUEPRINTS
    # ============================================
    from routes.auth_routes import auth_bp
    from routes.crop_routes import crop_bp
    from routes.post_routes import post_bp
    from routes.api_routes import api_bp
    
    app.register_blueprint(auth_bp)
    app.register_blueprint(crop_bp)
    app.register_blueprint(post_bp)
    app.register_blueprint(api_bp)
    
    # ============================================
    # TEMPLATE ROUTES
    # ============================================
    
    @app.route('/')
    def index():
        return render_template('index.html')
    
    @app.route('/home')
    def home():
        if 'user_id' not in session:
            return redirect(url_for('auth.login'))
        return render_template('home.html')
    
    @app.route('/dashboard')
    def dashboard():
        if 'user_id' not in session:
            return redirect(url_for('auth.login'))

        return render_template('dashboard.html')

    @app.route('/dashboard-insights')
    def dashboard_insights():
        if 'user_id' not in session:
            return redirect(url_for('auth.login'))

        return render_template('dashboard_insights.html')
    
    @app.route('/crop-variety')
    def crop_variety():
        if 'user_id' not in session:
            return redirect(url_for('auth.login'))

        return render_template('crop_variety.html')

    @app.route('/inter-crops')
    def inter_crops():
        if 'user_id' not in session:
            return redirect(url_for('auth.login'))

        return render_template('inter_crops.html')

    @app.route('/information-hub')
    def information_hub():
        if 'user_id' not in session:
            return redirect(url_for('auth.login'))

        region_order = ["Northern", "Cauvery Delta", "Western", "Central", "Southern", "Hilly"]
        grouped_regions = []

        for region_name in region_order:
            districts = []
            for entry in TN_SOIL_INFORMATION:
                if entry["region"] != region_name:
                    continue

                soils = []
                for soil_name in entry["soils"]:
                    soils.append(
                        {
                            "name": soil_name,
                            "image": SOIL_IMAGE_MAP.get(soil_name, "soil_image/tamilnadu_soil.png"),
                        }
                    )

                districts.append(
                    {
                        "district": entry["district"],
                        "soil_type": entry["soil_type"],
                        "soils": soils,
                    }
                )

            grouped_regions.append(
                {
                    "name": region_name,
                    "districts": districts,
                    "count": len(districts),
                }
            )

        return render_template(
            'information_hub.html',
            grouped_regions=grouped_regions,
            district_count=len(TN_SOIL_INFORMATION),
            region_count=len(grouped_regions),
            soil_cards=SOIL_CARDS,
            season_cards=SEASON_CARDS,
            irrigation_cards=IRRIGATION_CARDS,
        )
    
    @app.route('/weather')
    def weather():
        if 'user_id' not in session:
            return redirect(url_for('auth.login'))
        return render_template('weather.html')
    
    @app.route('/market-price')
    def market_price():
        if 'user_id' not in session:
            return redirect(url_for('auth.login'))
        return render_template('market_price.html')
    
    @app.route('/chat-bot')
    def chat_bot():
        if 'user_id' not in session:
            return redirect(url_for('auth.login'))
        return render_template('chat_bot.html')

    @app.route('/api/password-security-popup', methods=['GET'])
    def password_security_popup():
        if 'user_id' not in session:
            return jsonify({'show': False}), 401

        show_popup = bool(session.pop('show_password_security_popup', False))
        return jsonify({
            'show': show_popup,
            'message': 'Please change your password in Profile Details for security purposes.'
        }), 200

    @app.route('/personal-details')
    def personal_details():
        if 'user_id' not in session:
            return redirect(url_for('auth.login'))
        return render_template('personal_details.html')
    
    @app.route('/logout')
    def logout():
        session.clear()
        return redirect(url_for('index'))
    
    # ============================================
    # CONTEXT PROCESSORS
    # ============================================
    
    @app.context_processor
    def inject_user():
        """Inject user into all templates"""
        user = None
        if 'user_id' in session:
            user = User.query.get(session['user_id'])
        return {'current_user': user}

    # Ensure tables and starter reference data exist on first run.
    with app.app_context():
        init_database(app, db)
    
    return app

# Create the application instance
app = create_app()

def init_db():
    """Fallback initialization for internal use"""
    with app.app_context():
        from database.init_db import init_database
        init_database(app, db)

if __name__ == '__main__':
    # For internal use/dev running
    app.run(debug=True, host='0.0.0.0', port=5000)
