"""
Restaurant Orders API with PostgreSQL
"""

from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
import psycopg2
from psycopg2.extras import RealDictCursor
from contextlib import contextmanager
import logging
import os

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Security
security = HTTPBearer()
VALID_TOKENS = {"demo-token-12345"}

def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    if credentials.credentials not in VALID_TOKENS:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token"
        )
    return credentials.credentials

# PostgreSQL Database configuration
DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': os.getenv('DB_PORT', '5432'),
    'database': os.getenv('DB_NAME', 'restaurant_db'),
    'user': os.getenv('DB_USER', 'postgres'),
    'password': os.getenv('DB_PASSWORD', 'postgres')
}

@contextmanager
def get_db_connection():
    """Context manager for database connections"""
    conn = psycopg2.connect(**DB_CONFIG)
    try:
        yield conn
    finally:
        conn.close()

# Pydantic Models
class OrderItem(BaseModel):
    id: int
    item_id: int
    item_name: str
    category_name: str
    size: Optional[str] = None
    price: float
    quantity: int
    total: float

class Payment(BaseModel):
    payment_id: int
    payment_date: str
    amount_due: float
    tips: float
    discount: float
    total_paid: float
    payment_type: str
    payment_status: str

class OrderDetail(BaseModel):
    order_id: int
    order_date: str
    order_status: str
    items: List[OrderItem]
    order_total: float
    payments: List[Payment]
    total_amount_due: float
    total_paid: float
    balance: float

class OrderSummary(BaseModel):
    order_id: int
    order_date: str
    order_status: str
    total_items: int
    order_total: float
    total_paid: float
    balance: float

# Initialize FastAPI app
app = FastAPI(
    title="Restaurant Orders API",
    description="API for managing restaurant orders with payment details - PostgreSQL",
    version="1.0.0"
)

@app.get("/")
def root():
    return {
        "message": "Restaurant Orders API - PostgreSQL",
        "version": "1.0.0",
        "database": "PostgreSQL"
    }

@app.get("/health")
def health_check():
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return {
            "status": "healthy",
            "database": "connected",
            "db_type": "PostgreSQL",
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        logger.error(f"Health check failed: {str(e)}")
        return {
            "status": "unhealthy",
            "database": "disconnected",
            "error": str(e)
        }

@app.get("/api/orders", response_model=List[OrderSummary], dependencies=[Depends(verify_token)])
def list_orders(limit: int = 100, offset: int = 0, order_status: Optional[str] = None):
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor(cursor_factory=RealDictCursor)
            
            query = """
                SELECT 
                    oh.order_id,
                    oh.order_date,
                    oh.order_status,
                    COUNT(DISTINCT oh.id) as total_items,
                    SUM(oh.total) as order_total,
                    COALESCE(SUM(p.total_paid), 0) as total_paid
                FROM order_history oh
                LEFT JOIN payments p ON oh.order_id = p.order_id
                WHERE 1=1
            """
            params = []
            
            if order_status:
                query += " AND oh.order_status = %s"
                params.append(order_status)
            
            query += """
                GROUP BY oh.order_id, oh.order_date, oh.order_status
                ORDER BY oh.order_date DESC, oh.order_id DESC
                LIMIT %s OFFSET %s
            """
            params.extend([limit, offset])
            
            cursor.execute(query, params)
            rows = cursor.fetchall()
            
            orders = []
            for row in rows:
                orders.append(OrderSummary(
                    order_id=row['order_id'],
                    order_date=row['order_date'],
                    order_status=row['order_status'],
                    total_items=row['total_items'],
                    order_total=round(float(row['order_total']), 2),
                    total_paid=round(float(row['total_paid']), 2),
                    balance=round(float(row['order_total']) - float(row['total_paid']), 2)
                ))
            
            logger.info(f"Retrieved {len(orders)} orders")
            return orders
            
    except Exception as e:
        logger.error(f"Error retrieving orders: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/orders/{order_id}", response_model=OrderDetail, dependencies=[Depends(verify_token)])
def get_order_detail(order_id: int):
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor(cursor_factory=RealDictCursor)
            
            cursor.execute("""
                SELECT 
                    oh.id, oh.order_date, oh.order_status, oh.item_id,
                    m.item_name, c.category_name, oh.size, oh.price, oh.qty, oh.total
                FROM order_history oh
                LEFT JOIN menu m ON oh.item_id = m.item_id
                LEFT JOIN categories c ON m.cat_id = c.cat_id
                WHERE oh.order_id = %s
                ORDER BY oh.id
            """, (order_id,))
            
            items_rows = cursor.fetchall()
            
            if not items_rows:
                raise HTTPException(status_code=404, detail=f"Order {order_id} not found")
            
            cursor.execute("""
                SELECT payment_id, payment_date, amount_due, tips, discount,
                       total_paid, payment_type, payment_status
                FROM payments
                WHERE order_id = %s
                ORDER BY payment_id
            """, (order_id,))
            
            payment_rows = cursor.fetchall()
            
            items = []
            order_total = 0
            for row in items_rows:
                items.append(OrderItem(
                    id=row['id'],
                    item_id=row['item_id'],
                    item_name=row['item_name'] or f"Item {row['item_id']}",
                    category_name=row['category_name'] or "Unknown",
                    size=row['size'],
                    price=round(float(row['price']), 2),
                    quantity=row['qty'],
                    total=round(float(row['total']), 2)
                ))
                order_total += float(row['total'])
            
            payments = []
            total_paid = 0
            amount_due = 0
            for row in payment_rows:
                payments.append(Payment(
                    payment_id=row['payment_id'],
                    payment_date=row['payment_date'],
                    amount_due=round(float(row['amount_due']), 2),
                    tips=round(float(row['tips']), 2),
                    discount=round(float(row['discount']), 2),
                    total_paid=round(float(row['total_paid']), 2),
                    payment_type=row['payment_type'],
                    payment_status=row['payment_status']
                ))
                total_paid += float(row['total_paid'])
                amount_due = float(row['amount_due'])
            
            return OrderDetail(
                order_id=order_id,
                order_date=items_rows[0]['order_date'],
                order_status=items_rows[0]['order_status'],
                items=items,
                order_total=round(order_total, 2),
                payments=payments,
                total_amount_due=round(amount_due, 2),
                total_paid=round(total_paid, 2),
                balance=round(amount_due - total_paid, 2)
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving order {order_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)