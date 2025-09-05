#!/usr/bin/env python3
"""
Debug script to test database connection and model imports.
Run this before starting your Flask app to identify issues.
"""

import os
import sys


def test_imports():
    """Test if all required modules can be imported"""
    print("Testing imports...")
    try:
        from flask import Flask
        print("✓ Flask imported successfully")

        from flask_sqlalchemy import SQLAlchemy
        print("✓ Flask-SQLAlchemy imported successfully")

        from werkzeug.security import generate_password_hash, check_password_hash
        print("✓ Werkzeug security imported successfully")

        try:
            from models import create_models  # Optional: your models file
            print("✓ Models function imported successfully from models.py")
        except ImportError:
            print("⚠ models.py not found, skipping model import test")

        return True
    except ImportError as e:
        print(f"✗ Import error: {e}")
        return False
    except Exception as e:
        print(f"✗ Unexpected error: {e}")
        return False


def test_database_connection():
    """Test database connection"""
    print("\nTesting database connection...")
    try:
        from flask import Flask
        from flask_sqlalchemy import SQLAlchemy
        from sqlalchemy import text

        app = Flask(__name__)
        app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get(
            'DATABASE_URL',
            'postgresql://postgres:1234@localhost/postgres'
        )
        app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

        db = SQLAlchemy(app)

        class TestModel(db.Model):
            __tablename__ = 'test_connection'
            id = db.Column(db.Integer, primary_key=True)
            name = db.Column(db.String(50))

        with app.app_context():
            db.engine.connect()
            print("✓ Database connection successful")

            db.create_all()
            print("✓ Tables created/verified successfully")

            try:
                result = db.session.execute(text("SELECT 1"))
                print("✓ Database query test successful")
            except Exception as e:
                print(f"⚠ Query test failed: {e}")

        return True

    except Exception as e:
        print(f"✗ Database error: {e}")
        print("\nCommon solutions:")
        print("1. Make sure PostgreSQL is running")
        print("2. Check database credentials in connection string")
        print("3. Verify database exists: createdb postgres")
        print("4. Check if user has proper permissions")
        print("5. Try connecting manually: psql -U postgres -d postgres")
        return False


def test_password_hashing():
    """Test password hashing functionality"""
    print("\nTesting password hashing...")
    try:
        from werkzeug.security import generate_password_hash, check_password_hash

        test_password = "test123"
        hashed = generate_password_hash(test_password)
        print(f"✓ Password hashed: {hashed[:50]}...")

        if check_password_hash(hashed, test_password):
            print("✓ Password verification works")
            return True
        else:
            print("✗ Password verification failed")
            return False

    except Exception as e:
        print(f"✗ Password hashing error: {e}")
        return False


def main():
    """Run all tests"""
    print("=== Flask App Debug Script ===\n")

    tests_passed = 0
    total_tests = 3

    if test_imports():
        tests_passed += 1

    if test_database_connection():
        tests_passed += 1

    if test_password_hashing():
        tests_passed += 1

    print(f"\n=== Results: {tests_passed}/{total_tests} tests passed ===")
    if tests_passed == total_tests:
        print("✓ All tests passed! Your Flask app should work correctly.")
    else:
        print("✗ Some tests failed. Please fix the issues above before running your Flask app.")
        sys.exit(1)


if __name__ == "__main__":
    main()
