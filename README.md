# Family Planner Raspberry Pi Project

## Overview
The Family Planner project is designed to help families manage their schedules and tasks using a Raspberry Pi. It features a web interface for easy access and interaction, a Python backend that communicates with Zigbee wireless buttons, and a Raspberry Pi AI camera for person detection.

## Features
- **Web Interface**: A user-friendly interface that allows family members to view and manage their schedules.
- **Zigbee Integration**: Wireless buttons that can be used to send messages to the backend for various actions.
- **AI Camera Detection**: A camera that detects family members and can trigger events based on their presence.

## Project Structure
```
family-planner-pi
├── backend
│   ├── app.py
│   ├── zigbee_handler.py
│   ├── camera_detection.py
│   └── requirements.txt
├── frontend
│   ├── index.html
│   ├── styles.css
│   └── script.js
├── scripts
│   └── setup.sh
├── config
│   └── settings.json
└── README.md
```

## Setup Instructions
1. **Clone the Repository**: 
   ```
   git clone <repository-url>
   cd family-planner-pi
   ```

2. **Install Dependencies**: 
   Navigate to the `backend` directory and install the required Python packages:
   ```
   pip install -r backend/requirements.txt
   ```

3. **Configure Settings**: 
   Edit the `config/settings.json` file to set up your Zigbee device IDs and camera parameters.

4. **Run the Backend**: 
   Start the backend server by running:
   ```
   python backend/app.py
   ```

5. **Access the Web Interface**: 
   Open a web browser and navigate to `http://<raspberry-pi-ip>:5000` to access the family planner interface.

## Usage
- Use the web interface to add, edit, and view family schedules.
- Press the Zigbee buttons to trigger actions or notifications.
- The AI camera will detect family members and can update the planner accordingly.

## Contributing
Contributions are welcome! Please submit a pull request or open an issue for any suggestions or improvements.

