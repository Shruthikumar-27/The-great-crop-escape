"""
Alternative way to run the application
"""

import os
from dotenv import load_dotenv

load_dotenv()

from app import app

if __name__ == '__main__':
    debug = os.environ.get("FLASK_DEBUG", "true").lower() == "true"

    app.run(
        host='0.0.0.0',
        port=5000,
        debug=debug
    )