#!/bin/bash

# Update the package list
sudo apt-get update

# Install necessary packages
sudo apt-get install -y python3 python3-pip python3-venv

# Create a virtual environment for the backend
python3 -m venv venv

# Activate the virtual environment
source venv/bin/activate

# Install Python dependencies
pip install -r ../backend/requirements.txt

# Additional setup commands can be added here

echo "Setup completed successfully!"