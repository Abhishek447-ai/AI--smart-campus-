import os
from importlib import import_module
try:
    load_dotenv = import_module("dotenv").load_dotenv
except ImportError:
    def load_dotenv():
        pass

try:
    MongoClient = import_module("pymongo").MongoClient
except ImportError:
    MongoClient = None

load_dotenv()

# Default to local MongoDB if not specified in environment
MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017/smart_campus_full")

client = None
db = None

def get_db():
    global client, db
    if db is None:
        try:
            client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=3000)
            client.server_info()  # Trigger connection
            
            # Parse DB name from URI
            parts = MONGODB_URI.split("/")
            db_name = "smart_campus_full"
            if len(parts) > 3:
                db_name = parts[-1].split("?")[0]
            if not db_name:
                db_name = "smart_campus_full"
                
            db = client[db_name]
        except Exception as e:
            raise Exception("Unable to connect to MongoDB. Please check the MongoDB connection string in `backend/.env`.")
    return db
