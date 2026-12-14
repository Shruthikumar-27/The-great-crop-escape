from datetime import datetime, timedelta
from sqlalchemy import text


def ensure_user_profile_columns(db):
    """Add newly introduced user-profile columns for existing SQLite databases."""

    required_columns = {
        'profile_photo': 'TEXT',
        'state': 'VARCHAR(100)',
        'district': 'VARCHAR(100)',
        'village': 'VARCHAR(100)',
        'pincode': 'VARCHAR(10)',
        'gps_location': 'VARCHAR(120)',
        'farm_size': 'FLOAT',
        'farm_size_unit': "VARCHAR(20) DEFAULT 'acres'",
        'soil_type': 'VARCHAR(50)',
        'water_source': 'VARCHAR(50)',
        'irrigation_method': 'VARCHAR(50)',
        'preferred_crops': 'TEXT',
        'season': 'VARCHAR(20)'
    }

    with db.engine.begin() as connection:
        existing_columns = {
            row[1]
            for row in connection.execute(text("PRAGMA table_info(users)"))
        }

        for column_name, column_type in required_columns.items():
            if column_name not in existing_columns:
                connection.execute(
                    text(f"ALTER TABLE users ADD COLUMN {column_name} {column_type}")
                )

def init_database(app, db):
    """Initialize database with sample data"""
    
    with app.app_context():
        # Import models
        from database.models import User, Crop, WeeklyUpdate, Post, IntercropDiscussionPost, IntercropDiscussionReply, CropDatabase, MarketPrice
        
        # Create all tables
        db.create_all()
        ensure_user_profile_columns(db)
        print("Database tables created")
        
        # Add crop database if empty
        if CropDatabase.query.count() == 0:
            add_crop_data(db)
        
        # Add market prices if empty
        if MarketPrice.query.count() == 0:
            add_market_prices(db)
        
        print("Database initialization complete")

def add_crop_data(db):
    """Add crop information to database"""
    from database.models import CropDatabase
    
    crops = [
        # Paddy
        CropDatabase(
            crop_name='Paddy',
            variety='IR-64',
            soil_type='Clay',
            season='Kharif',
            duration_days=120,
            water_requirement='1200mm',
            fertilizer='NPK 120-60-60',
            pesticide='Neem Oil',
            avg_yield='4 ton/ha',
            temperature_range='25-30 C',
            humidity_range='70-80%'
        ),
        CropDatabase(
            crop_name='Paddy',
            variety='ADT-43',
            soil_type='Clay',
            season='Kharif',
            duration_days=120,
            water_requirement='1200mm',
            fertilizer='NPK 120-60-60',
            pesticide='Carbaryl',
            avg_yield='4.5 ton/ha',
            temperature_range='25-30 C',
            humidity_range='70-80%'
        ),
        
        # Maize
        CropDatabase(
            crop_name='Maize',
            variety='Hybrid',
            soil_type='Loamy',
            season='Kharif',
            duration_days=90,
            water_requirement='500-600mm',
            fertilizer='NPK 120-60-40',
            pesticide='Cypermethrin',
            avg_yield='3.5 ton/ha',
            temperature_range='20-25 C',
            humidity_range='60-70%'
        ),
        
        CropDatabase(
            crop_name='Maize',
            variety='Local',
            soil_type='Loamy',
            season='Summer',
            duration_days=85,
            water_requirement='450-550mm',
            fertilizer='Compost + NPK 80-40-40',
            pesticide='Endosulfan',
            avg_yield='2.5 ton/ha',
            temperature_range='22-28 C',
            humidity_range='55-65%'
        ),
        
        # Groundnut
        CropDatabase(
            crop_name='Groundnut',
            variety='TMV-2',
            soil_type='Sandy',
            season='Summer',
            duration_days=120,
            water_requirement='300-400mm',
            fertilizer='DAP 40kg/ha',
            pesticide='Endosulfan',
            avg_yield='2 ton/ha',
            temperature_range='25-30 C',
            humidity_range='50-60%'
        ),
        
        CropDatabase(
            crop_name='Groundnut',
            variety='Co-2',
            soil_type='Red Soil',
            season='Rabi',
            duration_days=140,
            water_requirement='350-450mm',
            fertilizer='Gypsum 500kg/ha',
            pesticide='Monocrotophos',
            avg_yield='2.2 ton/ha',
            temperature_range='20-28 C',
            humidity_range='45-55%'
        ),
        
        # Sugarcane
        CropDatabase(
            crop_name='Sugarcane',
            variety='Co-86032',
            soil_type='Black Soil',
            season='Winter',
            duration_days=365,
            water_requirement='1500mm',
            fertilizer='NPK 100-80-80',
            pesticide='Monocrotophos',
            avg_yield='50 ton/ha',
            temperature_range='20-28 C',
            humidity_range='60-75%'
        ),
        
        # Cotton
        CropDatabase(
            crop_name='Cotton',
            variety='Hybrid',
            soil_type='Black Soil',
            season='Kharif',
            duration_days=210,
            water_requirement='600-700mm',
            fertilizer='NPK 80-40-40',
            pesticide='Profenophos',
            avg_yield='15 bales/ha',
            temperature_range='20-35 C',
            humidity_range='50-70%'
        ),
        
        # Tomato
        CropDatabase(
            crop_name='Tomato',
            variety='Hybrid',
            soil_type='Loamy',
            season='Winter',
            duration_days=90,
            water_requirement='400-500mm',
            fertilizer='NPK 60-60-60',
            pesticide='Thiamethoxam',
            avg_yield='20 ton/ha',
            temperature_range='20-25 C',
            humidity_range='60-70%'
        ),
        
        # Coconut
        CropDatabase(
            crop_name='Coconut',
            variety='Local',
            soil_type='Sandy',
            season='All Year',
            duration_days=730,
            water_requirement='1500-2250mm',
            fertilizer='Organic compost',
            pesticide='Neem Oil',
            avg_yield='50 nuts/tree/year',
            temperature_range='22-32 C',
            humidity_range='60-80%'
        ),
    ]
    
    db.session.add_all(crops)
    db.session.commit()
    print(f"Added {len(crops)} crops to database")

def add_market_prices(db):
    """Add market price data"""
    from database.models import MarketPrice
    
    prices = [
        # Paddy
        MarketPrice(crop_name='Paddy', location='Chennai', price_per_kg=50),
        MarketPrice(crop_name='Paddy', location='Coimbatore', price_per_kg=52),
        MarketPrice(crop_name='Paddy', location='Madurai', price_per_kg=51),
        MarketPrice(crop_name='Paddy', location='Salem', price_per_kg=49),
        
        # Maize
        MarketPrice(crop_name='Maize', location='Chennai', price_per_kg=30),
        MarketPrice(crop_name='Maize', location='Coimbatore', price_per_kg=32),
        MarketPrice(crop_name='Maize', location='Salem', price_per_kg=31),
        
        # Groundnut
        MarketPrice(crop_name='Groundnut', location='Chennai', price_per_kg=80),
        MarketPrice(crop_name='Groundnut', location='Coimbatore', price_per_kg=85),
        MarketPrice(crop_name='Groundnut', location='Madurai', price_per_kg=82),
        
        # Sugarcane
        MarketPrice(crop_name='Sugarcane', location='Coimbatore', price_per_kg=45),
        MarketPrice(crop_name='Sugarcane', location='Salem', price_per_kg=44),
        
        # Cotton
        MarketPrice(crop_name='Cotton', location='Chennai', price_per_kg=120),
        MarketPrice(crop_name='Cotton', location='Coimbatore', price_per_kg=125),
        
        # Tomato
        MarketPrice(crop_name='Tomato', location='Chennai', price_per_kg=20),
        MarketPrice(crop_name='Tomato', location='Coimbatore', price_per_kg=22),
        MarketPrice(crop_name='Tomato', location='Madurai', price_per_kg=18),
        
        # Coconut
        MarketPrice(crop_name='Coconut', location='Chennai', price_per_kg=15),
        MarketPrice(crop_name='Coconut', location='Coimbatore', price_per_kg=16),
    ]
    
    db.session.add_all(prices)
    db.session.commit()
    print(f"Added {len(prices)} market prices to database")
