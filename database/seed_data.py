from app import app, db
from database.models import User, Crop, WeeklyUpdate, Post, CropDatabase, MarketPrice
from datetime import datetime, timedelta

def seed_database():
    """Seed database with comprehensive sample data"""
    
    with app.app_context():
        # Clear existing data
        db.session.query(WeeklyUpdate).delete()
        db.session.query(Crop).delete()
        db.session.query(Post).delete()
        db.session.query(User).delete()
        db.session.commit()
        
        print("✅ Cleared existing data")
        
        # Create sample users
        create_sample_users()
        
        # Create sample crops
        create_sample_crops()
        
        # Create sample posts
        create_sample_posts()
        
        print("✅ Database seeding complete!")

def create_sample_users():
    """Create sample farmer and adviser users"""
    
    # Sample Farmer 1
    farmer1 = User(
        name='Ramesh Kumar',
        email='ramesh@example.com',
        phone='9876543210',
        role='farmer',
        location='Chennai'
    )
    farmer1.set_password('Farmer@123')
    db.session.add(farmer1)
    
    # Sample Farmer 2
    farmer2 = User(
        name='Priya Singh',
        email='priya@example.com',
        phone='9876543211',
        role='farmer',
        location='Coimbatore'
    )
    farmer2.set_password('Farmer@123')
    db.session.add(farmer2)
    
    # Sample Adviser
    adviser = User(
        name='Dr. Suresh Rao',
        email='adviser@example.com',
        phone='9876543212',
        role='adviser',
        location='Chennai',
        organization='Tamil Nadu Agricultural Department',
        profession='Agriculture Expert',
        job_title='Senior Advisor',
        gov_id='TN-AGR-001'
    )
    adviser.set_password('Adviser@123')
    db.session.add(adviser)
    
    db.session.commit()
    print("✅ Created sample users")

def create_sample_crops():
    """Create sample crops with weekly updates"""
    
    farmer = User.query.filter_by(email='ramesh@example.com').first()
    
    if not farmer:
        return
    
    # Sample Crop 1: Paddy
    crop1 = Crop(
        user_id=farmer.id,
        crop_variety='Paddy',
        soil_type='Clay',
        duration=120,
        seeding_date=datetime.now().date() - timedelta(days=30),
        land_area=2.5,
        water_facility='Well',
        expected_yield='4 ton/ha',
        total_cost=0
    )
    db.session.add(crop1)
    db.session.flush()
    
    # Add weekly updates for Paddy
    for week in range(1, 5):
        update = WeeklyUpdate(
            crop_id=crop1.id,
            week_number=week,
            plant_height=f'{10 + week * 5} cm',
            leaf_color='Green',
            fertilizer_cost=500,
            labor_cost=1000,
            pest_cost=100 if week > 2 else 0,
            seed_cost=2500 if week == 1 else 0,
            total_week_cost=500 + 1000 + (100 if week > 2 else 0) + (2500 if week == 1 else 0),
            notes=f'Week {week} update for paddy crop'
        )
        db.session.add(update)
    
    # Sample Crop 2: Maize
    crop2 = Crop(
        user_id=farmer.id,
        crop_variety='Maize',
        soil_type='Loamy',
        duration=90,
        seeding_date=datetime.now().date() - timedelta(days=20),
        land_area=3.0,
        water_facility='Drip',
        expected_yield='3.5 ton/ha',
        total_cost=0
    )
    db.session.add(crop2)
    db.session.flush()
    
    # Add weekly updates for Maize
    for week in range(1, 4):
        update = WeeklyUpdate(
            crop_id=crop2.id,
            week_number=week,
            plant_height=f'{8 + week * 8} cm',
            leaf_color='Dark Green',
            fertilizer_cost=600,
            labor_cost=800,
            pest_cost=50,
            seed_cost=1800 if week == 1 else 0,
            total_week_cost=600 + 800 + 50 + (1800 if week == 1 else 0),
            notes=f'Week {week} update for maize crop'
        )
        db.session.add(update)
    
    db.session.commit()
    print("✅ Created sample crops with weekly updates")

def create_sample_posts():
    """Create sample posts from adviser"""
    
    adviser = User.query.filter_by(email='adviser@example.com').first()
    
    if not adviser:
        return
    
    posts = [
        Post(
            user_id=adviser.id,
            title='Best Practices for Paddy Cultivation',
            content='Paddy requires proper water management and soil preparation. Ensure adequate irrigation during critical growth stages. Use certified seeds for better yields.',
            category='advice'
        ),
        Post(
            user_id=adviser.id,
            title='New Government Subsidy Scheme',
            content='The Tamil Nadu government has announced new subsidy schemes for agricultural inputs. Farmers can apply at your nearest agricultural office. Benefits include 50% subsidy on seeds and fertilizers.',
            category='news'
        ),
        Post(
            user_id=adviser.id,
            title='Weather Update - Rainy Season Expected',
            content='Meteorological department predicts heavy rainfall next month. Prepare your fields accordingly. Use proper drainage systems to prevent waterlogging.',
            category='update'
        ),
        Post(
            user_id=adviser.id,
            title='Pest Management in Maize',
            content='Common pests in maize include stem borers and fall armyworms. Use IPM techniques: intercropping, pheromone traps, and biopesticides. Apply pesticides only as last resort.',
            category='advice'
        ),
        Post(
            user_id=adviser.id,
            title='Market Price Alert',
            content='Paddy prices are expected to increase next month. Plan your harvest accordingly. Current market rate: ₹50-52 per kg in major markets.',
            category='news'
        )
    ]
    
    db.session.add_all(posts)
    db.session.commit()
    print("✅ Created sample posts")

if __name__ == '__main__':
    seed_database()