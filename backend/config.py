"""
Configuration settings for Motion X - FastAPI Backend
"""
import os
from dotenv import load_dotenv

# Load environment variables from .env file if present
load_dotenv()

# API Provider Selection: "groq" or "gemini"
API_PROVIDER = "gemini"

# Groq API Configuration
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = "llama-3.2-11b-vision-preview"
GROQ_API_BASE = "https://api.groq.com/openai/v1"

# Gemini API Configuration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = "gemini-2.5-flash"

# Video Processing Settings
FRAME_SAMPLE_RATE = 1
MIN_MOTION_THRESHOLD = 0.02
SEGMENT_MIN_FRAMES = 3
SEGMENT_MAX_FRAMES = 90

# Analysis Settings (1.01 = no auto-accept, all reviewed by human)
CONFIDENCE_THRESHOLD = 1.01
TOP_SUGGESTIONS = 5

# Full-Video Analysis Chunking
VIDEO_CHUNK_DURATION = 60       # seconds per chunk
VIDEO_CHUNK_OVERLAP = 5         # overlap seconds between chunks
VIDEO_CHUNK_THRESHOLD = 120     # videos longer than this get chunked

# File Paths
GSD_DATABASE_PATH = os.path.join(os.path.dirname(__file__), "data", "gsd_database.json")
UPLOADS_FOLDER = os.path.join(os.path.dirname(__file__), "uploads")
OUTPUTS_FOLDER = os.path.join(os.path.dirname(__file__), "outputs")

# TMU to seconds conversion
TMU_TO_SECONDS = 0.036

# Backend Settings
BACKEND_HOST = "0.0.0.0"
BACKEND_PORT = 8000
CORS_ORIGINS = ["http://localhost:5173", "http://localhost:3000", "http://127.0.0.1:5173"]
MAX_UPLOAD_SIZE_MB = 500

# Database Configuration (MS SQL Server Express)
DB_SERVER = os.getenv("DB_SERVER", r"localhost\SQLEXPRESS")
DB_NAME = os.getenv("DB_NAME", "GSDAnalyzer")
DB_DRIVER = os.getenv("DB_DRIVER", "ODBC Driver 17 for SQL Server")
DATABASE_URL = (
    f"mssql+pyodbc://@{DB_SERVER}/{DB_NAME}"
    f"?driver={DB_DRIVER.replace(' ', '+')}"
    f"&Trusted_Connection=yes"
)

# JWT Authentication Configuration
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "change-this-to-a-random-secret-key-in-production")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))

# Redis (for session store and Celery broker)
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# Per-user daily AI API call quota (set to 0 to disable)
API_DAILY_QUOTA = int(os.getenv("API_DAILY_QUOTA", "100"))
