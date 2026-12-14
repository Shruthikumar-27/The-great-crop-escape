# Agri Insights

Agri Insights is a Flask web application for farmers and agricultural advisers. It combines crop planning, weekly crop-cost tracking, crop-variety guidance, market-price datasets, weather lookup, soil information, adviser posts, and a dataset-backed chat assistant.

## Features

- Farmer and adviser registration/login
- Farmer dashboard for saved crops and weekly cultivation updates
- Crop-variety and crop-protection lookup from local JSON datasets
- Recommended intercrop lookup from local intercrop data
- Tamil Nadu soil information hub with soil images
- Market-price dashboard from local dataset files
- Weather page using OpenWeatherMap, weekly rain forecast, and seeding advice
- Adviser post creation and farmer-facing updates
- Profile management with optional profile photo upload
- Dataset-backed chat assistant for crop, market, and dashboard questions

## Tech Stack

- Python 3.10+
- Flask
- Flask-SQLAlchemy
- SQLite
- HTML, CSS, and vanilla JavaScript

## Project Structure

```text
agri-insights/
  app.py                 # Flask app factory and page routes
  config.py              # Environment-based configuration
  run.py                 # Development server entry point
  run_init.py            # Optional database initialization command
  requirements.txt       # Python dependencies
  database/              # SQLAlchemy models and seed data
  routes/                # Auth, crop, post, and API blueprints
  static/                # CSS, images, datasets, and uploads
  templates/             # Flask/Jinja pages
  utils/                 # Validators and decorators
```

## Setup

1. Create and activate a virtual environment:

```bash
python -m venv venv
venv\Scripts\activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Create your local environment file:

```bash
copy .env.example .env
```

4. Edit `.env` and set at least:

```text
SECRET_KEY=your-secure-secret
WEATHER_API_KEY=your-openweathermap-api-key
```

5. Initialize the database:

```bash
python run_init.py
```

6. Start the app:

```bash
python run.py
```

Open `http://127.0.0.1:5000` in your browser.

## Main Routes

- `/` - Landing page
- `/register` - Create farmer or adviser account
- `/login` - Sign in
- `/home` - Main application home
- `/dashboard` - Farmer crop dashboard
- `/dashboard-insights` - Crop revenue/highlight view
- `/crop-variety` - Crop variety lookup
- `/inter-crops` - Intercropping information
- `/information-hub` - Tamil Nadu soil guide
- `/weather` - Weather lookup
- `/market-price` - Market-price dashboard
- `/chat-bot` - Dataset-backed assistant
- `/personal-details` - Profile and account settings

## API Highlights

- `GET /api/current-user`
- `POST /api/update-profile`
- `POST /api/change-password`
- `POST /api/add-crop`
- `GET /api/crops`
- `GET /api/crop/<crop_id>`
- `POST /api/crop/<crop_id>/weekly-update`
- `GET /api/crop-data`
- `GET /api/market-prices`
- `POST /api/chat`
- `POST /api/create-post`
- `GET /api/get-posts`

## Notes

- SQLite database files, virtual environments, caches, local uploads, `.env`, and temporary datasets are intentionally ignored by Git.
- The first app startup also ensures required database tables and starter records exist.
- Do not commit real API keys. Use `.env` for local secrets and deployment environment variables in production.
