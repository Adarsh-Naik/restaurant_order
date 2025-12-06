### Restaurant Order API

## Prerequisites
    Python 3.7+
    pip (Python package manager)
    PostgreSQL (or compatible database)
    Postman (for API testing)

Setup Instructions
    
1. Create Virtual Environment
    
        python3 -m venv .venv

2. Activate Virtual Environment

        source .venv/bin/activate

3. Install Dependencies

        pip install -r requirements.txt

4. Setup Database

        python3 db_setup_script.py

5. Start the API Server

        uvicorn restaurant_order_api:app --reload

The server will start at http://localhost:8000

API Authentication
All protected endpoints require an authentication token in the header:
- Authorization: Bearer demo-token-12345
- Testing the API

Health Check

    curl -X GET "http://localhost:8000/health"

Get All Orders

    curl -X GET "http://localhost:8000/api/rders"  -H "Authorization: Bearer demo-token-12345"

Get Orders with Filters

    curl --location 'http://localhost:8000/api/orders?limit=5&order_status=Completed' --header 'Authorization: Bearer demo-token-12345'

Get Specific Order
    
    curl -X GET "http://localhost:8000/api/orders/10" -H "Authorization: Bearer demo-token-12345"
