import requests
import sqlite3
import os

BASE_URL = "http://127.0.0.1:5000"
DB_PATH = "/home/ubuntu/sick-leave-v1-stable/instance/app.sqlite3"

def test_routes():
    print("--- Testing Routes ---")
    routes = ["/login", "/", "/form"]
    for route in routes:
        try:
            response = requests.get(f"{BASE_URL}{route}", timeout=5)
            print(f"Route {route}: {response.status_code}")
        except Exception as e:
            print(f"Error testing {route}: {e}")

def test_database_structure():
    print("\n--- Testing Database Structure ---")
    if not os.path.exists(DB_PATH):
        print(f"Database not found at {DB_PATH}")
        return
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Check if sick_leaves table exists
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='sick_leaves'")
    if cursor.fetchone():
        print("✓ Table 'sick_leaves' exists.")
    else:
        print("✗ Table 'sick_leaves' does NOT exist.")
    
    # Check columns in sick_leaves
    cursor.execute("PRAGMA table_info(sick_leaves)")
    columns = [col[1] for col in cursor.fetchall()]
    expected_columns = ['id', 'user_id', 'random_code', 'patient_name', 'hospital_name']
    for col in expected_columns:
        if col in columns:
            print(f"✓ Column '{col}' exists.")
        else:
            print(f"✗ Column '{col}' is missing.")
    
    conn.close()

def test_translation_logic():
    print("\n--- Testing Translation Logic (API) ---")
    # We need to simulate a login session for this, but we can check the glossary directly
    import sys
    sys.path.append("/home/ubuntu/sick-leave-v1-stable")
    from app import GLOSSARY, fallback_translate
    
    test_terms = ["طبيب أسنان", "جراح", "أخصائي قلب", "تاريخ الدخول"]
    for term in test_terms:
        translation = fallback_translate(term)
        print(f"Arabic: {term} -> English: {translation}")
        if translation != term:
            print(f"✓ Translation found.")
        else:
            print(f"✗ No translation found.")

if __name__ == "__main__":
    # Wait for app to be ready
    import time
    time.sleep(2)
    test_routes()
    test_database_structure()
    test_translation_logic()
