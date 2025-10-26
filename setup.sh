#!/bin/bash

# BabaZoogaldev - Local Network Search Engine Setup Script
# This script sets up the complete search engine for your local network

echo "=================================="
echo "BabaZoogaldev Setup"
echo "Local Network Search Engine"
echo "=================================="
echo ""

# Check Python version
echo "Checking Python version..."
python3 --version

if [ $? -ne 0 ]; then
    echo "Error: Python 3 is not installed!"
    exit 1
fi

# Create virtual environment if it doesn't exist
if [ ! -d ".venv" ]; then
    echo ""
    echo "Creating virtual environment..."
    python3 -m venv .venv
fi

# Activate virtual environment
echo ""
echo "Activating virtual environment..."
source .venv/bin/activate

# Upgrade pip
echo ""
echo "Upgrading pip..."
pip install --upgrade pip

# Install requirements
echo ""
echo "Installing dependencies..."
pip install -r requirements.txt

# Download NLTK data
echo ""
echo "Downloading NLTK data..."
python3 << END
import nltk
import ssl

# Bypass SSL verification for NLTK downloads
try:
    _create_unverified_https_context = ssl._create_unverified_context
except AttributeError:
    pass
else:
    ssl._create_default_https_context = _create_unverified_https_context

# Download required NLTK data
nltk.download('punkt')
nltk.download('stopwords')
print("NLTK data downloaded successfully!")
END

# Create database
echo ""
echo "Creating database..."
python manage.py makemigrations
python manage.py migrate

# Create superuser
echo ""
echo "Creating admin superuser..."
echo "Please enter admin credentials:"
python manage.py createsuperuser

# Collect static files
echo ""
echo "Collecting static files..."
python manage.py collectstatic --noinput

# Display success message
echo ""
echo "=================================="
echo "Setup Complete!"
echo "=================================="
echo ""
echo "To start the search engine:"
echo "  1. Activate venv: source .venv/bin/activate"
echo "  2. Run server: python manage.py runserver 0.0.0.0:8000"
echo ""
echo "Access the search engine at:"
echo "  - Main search: http://localhost:8000/"
echo "  - Admin panel: http://localhost:8000/search-admin/"
echo "  - Django admin: http://localhost:8000/admin/"
echo ""
echo "Network access (replace YOUR_IP):"
echo "  - http://YOUR_IP:8000/"
echo ""
echo "Next steps:"
echo "  1. Start the server"
echo "  2. Go to Admin Dashboard"
echo "  3. Add websites or scan your network"
echo "  4. Start crawling"
echo "  5. Search your local network!"
echo ""
echo "Happy searching!"
echo "=================================="
