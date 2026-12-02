"""Run once after schema.sql. Creates the first administrator account."""
import os, getpass
import mysql.connector
from werkzeug.security import generate_password_hash
from dotenv import load_dotenv
load_dotenv()
conn = mysql.connector.connect(
    host=os.getenv("DB_HOST","localhost"), user=os.getenv("DB_USER","root"),
    password=os.getenv("DB_PASSWORD",""), database=os.getenv("DB_NAME","iti_attendance"))
username = input("Admin username: ").strip()
password = getpass.getpass("Admin password (minimum 8 characters): ")
if len(password) < 8:
    raise SystemExit("Password must be at least 8 characters.")
cur = conn.cursor()
cur.execute("INSERT INTO users(username,password_hash,role) VALUES(%s,%s,'admin')",
            (username, generate_password_hash(password)))
conn.commit()
cur.close(); conn.close()
print("Administrator created. Sign in at /login.")
