# Setup Script for JanSeva AI
# Run this script to set up the entire project

import os
import sys
import subprocess
from pathlib import Path

def print_header(text):
    """Print a formatted header"""
    print("\n" + "=" * 60)
    print(f"  {text}")
    print("=" * 60 + "\n")

def run_command(command, description):
    """Run a command and handle errors"""
    print(f"→ {description}...")
    try:
        result = subprocess.run(command, shell=True, check=True, capture_output=True, text=True)
        print(f"  ✓ Success")
        return True
    except subprocess.CalledProcessError as e:
        print(f"  ✗ Failed: {e}")
        print(f"  Error output: {e.stderr}")
        return False

def create_directories():
    """Create necessary directories"""
    dirs = [
        "data/db",
        "data/pathway_storage",
        "logs"
    ]
    
    for dir_path in dirs:
        os.makedirs(dir_path, exist_ok=True)
        print(f"  ✓ Created: {dir_path}")

def main():
    """Main setup function"""
    print_header("JanSeva AI - Setup Script")
    print("This script will set up your environment for the project.\n")
    
    # Check Python version
    print_header("1. Checking Python Version")
    version = sys.version_info
    print(f"  Python version: {version.major}.{version.minor}.{version.micro}")
    
    if version.major < 3 or (version.major == 3 and version.minor < 10):
        print("  ✗ Python 3.10+ is required")
        sys.exit(1)
    print("  ✓ Python version OK")
    
    # Create directories
    print_header("2. Creating Directories")
    create_directories()
    
    # Create virtual environment
    print_header("3. Creating Virtual Environment")
    if not os.path.exists("venv"):
        run_command("python -m venv venv", "Creating venv")
    else:
        print("  → Virtual environment already exists")
    
    # Activate venv and install dependencies
    print_header("4. Installing Dependencies")
    
    if sys.platform == "win32":
        pip_path = "venv\\Scripts\\pip.exe"
        python_path = "venv\\Scripts\\python.exe"
    else:
        pip_path = "venv/bin/pip"
        python_path = "venv/bin/python"
    
    if os.path.exists(pip_path):
        run_command(f"{pip_path} install --upgrade pip", "Upgrading pip")
        run_command(f"{pip_path} install -r requirements.txt", "Installing packages")
    else:
        print("  ✗ Could not find pip in virtual environment")
    
    # Download spaCy model
    print_header("5. Downloading spaCy Model")
    run_command(f"{python_path} -m spacy download en_core_web_sm", "Downloading en_core_web_sm")
    
    # Create .env file if it doesn't exist
    print_header("6. Setting up Environment File")
    if not os.path.exists(".env"):
        if os.path.exists(".env.example"):
            import shutil
            shutil.copy(".env.example", ".env")
            print("  ✓ Created .env from template")
            print("  ⚠  Please edit .env and add your API keys!")
        else:
            print("  ✗ .env.example not found")
    else:
        print("  → .env already exists")
    
    # Final instructions
    print_header("Setup Complete!")
    print("Next steps:")
    print("\n1. Edit .env file and add your credentials:")
    print("   - OPENAI_API_KEY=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")
    print("   - MONGODB_URI=mongodb+srv://rahulua2503cdh466_db_user:zMvNsZrQwx68lNhH@cluster0.c1wtnyk.mongodb.net/janseva_ai?retryWrites=true&w=majority")
    print("\n2. Start MongoDB:")
    print("   mongod --dbpath=./data/db")
    print("\n3. Activate virtual environment:")
    if sys.platform == "win32":
        print("   .\\venv\\Scripts\\activate")
    else:
        print("   source venv/bin/activate")
    print("\n4. Run system check:")
    print("   python run.py check")
    print("\n5. Start the API server:")
    print("   python run.py api")
    print("\n6. Visit API docs:")
    print("   http://localhost:8000/docs")
    print("\n" + "=" * 60 + "\n")

if __name__ == "__main__":
    main()
