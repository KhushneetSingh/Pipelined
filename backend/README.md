# Backend

## Virtual Environment Setup

To create and activate the virtual environment, run the following commands:

**Mac/Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```

**Windows:**
```bash
python -m venv venv
venv\Scripts\activate
```

## Running the App

After activating the virtual environment and installing dependencies, you can start the server with:
```bash
uvicorn main:app --reload
```
