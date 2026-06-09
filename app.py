from datetime import datetime
import os
import sqlite3
import tempfile
from pathlib import Path

from flask import Flask, jsonify, render_template, request


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(
    os.environ.get("SHOPPING_DB_PATH", Path(tempfile.gettempdir()) / "shopping_app.db")
)

app = Flask(__name__)


def get_db():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    with get_db() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                description TEXT NOT NULL,
                price REAL NOT NULL,
                stock INTEGER NOT NULL,
                image_url TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_name TEXT NOT NULL,
                email TEXT NOT NULL,
                address TEXT NOT NULL,
                total REAL NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL,
                price REAL NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders(id),
                FOREIGN KEY (product_id) REFERENCES products(id)
            );
            """
        )

        product_count = db.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        if product_count == 0:
            db.executemany(
                """
                INSERT INTO products
                    (name, category, description, price, stock, image_url)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        "Everyday Tote",
                        "Bags",
                        "A sturdy canvas tote for errands, books, and daily carry.",
                        799.0,
                        18,
                        "https://images.unsplash.com/photo-1594223274512-ad4803739b7c?auto=format&fit=crop&w=900&q=80",
                    ),
                    (
                        "Cotton Hoodie",
                        "Clothing",
                        "Soft mid-weight hoodie with a relaxed fit.",
                        1499.0,
                        14,
                        "https://images.unsplash.com/photo-1556821840-3a63f95609a7?auto=format&fit=crop&w=900&q=80",
                    ),
                    (
                        "Wireless Earbuds",
                        "Electronics",
                        "Compact earbuds with clear sound and a charging case.",
                        2199.0,
                        22,
                        "https://images.unsplash.com/photo-1590658268037-6bf12165a8df?auto=format&fit=crop&w=900&q=80",
                    ),
                    (
                        "Desk Lamp",
                        "Home",
                        "Adjustable LED lamp for study tables and workspaces.",
                        999.0,
                        11,
                        "https://images.unsplash.com/photo-1507473885765-e6ed057f782c?auto=format&fit=crop&w=900&q=80",
                    ),
                    (
                        "Running Shoes",
                        "Footwear",
                        "Lightweight shoes with cushioned soles for daily runs.",
                        2799.0,
                        9,
                        "https://images.unsplash.com/photo-1542291026-7eec264c27ff?auto=format&fit=crop&w=900&q=80",
                    ),
                    (
                        "Steel Water Bottle",
                        "Accessories",
                        "Reusable insulated bottle that keeps drinks cool.",
                        599.0,
                        30,
                        "https://images.unsplash.com/photo-1602143407151-7111542de6e8?auto=format&fit=crop&w=900&q=80",
                    ),
                ],
            )


def row_to_product(row):
    return {
        "id": row["id"],
        "name": row["name"],
        "category": row["category"],
        "description": row["description"],
        "price": row["price"],
        "stock": row["stock"],
        "image_url": row["image_url"],
    }


@app.route("/")
def index():
    return render_template("index.html")


@app.get("/api/products")
def products():
    category = request.args.get("category", "").strip()
    search = request.args.get("search", "").strip()

    query = "SELECT * FROM products WHERE 1 = 1"
    params = []

    if category and category != "All":
        query += " AND category = ?"
        params.append(category)

    if search:
        query += " AND (name LIKE ? OR description LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])

    query += " ORDER BY name"

    with get_db() as db:
        rows = db.execute(query, params).fetchall()
        categories = db.execute(
            "SELECT DISTINCT category FROM products ORDER BY category"
        ).fetchall()

    return jsonify(
        {
            "products": [row_to_product(row) for row in rows],
            "categories": ["All"] + [row["category"] for row in categories],
        }
    )


@app.post("/api/orders")
def create_order():
    payload = request.get_json(silent=True) or {}
    customer = payload.get("customer") or {}
    cart = payload.get("cart") or []

    required_fields = ["name", "email", "address"]
    if any(not str(customer.get(field, "")).strip() for field in required_fields):
        return jsonify({"error": "Please complete name, email, and address."}), 400

    if not cart:
        return jsonify({"error": "Your cart is empty."}), 400

    product_ids = [item.get("product_id") for item in cart]
    quantities = {
        int(item.get("product_id")): int(item.get("quantity", 0)) for item in cart
    }

    if any(quantity <= 0 for quantity in quantities.values()):
        return jsonify({"error": "Cart quantities must be positive."}), 400

    placeholders = ",".join("?" for _ in product_ids)

    with get_db() as db:
        products_by_id = {
            row["id"]: row
            for row in db.execute(
                f"SELECT * FROM products WHERE id IN ({placeholders})", product_ids
            ).fetchall()
        }

        if len(products_by_id) != len(quantities):
            return jsonify({"error": "One or more products are unavailable."}), 400

        for product_id, quantity in quantities.items():
            product = products_by_id[product_id]
            if quantity > product["stock"]:
                return jsonify(
                    {"error": f"Only {product['stock']} units left for {product['name']}."}
                ), 400

        total = sum(products_by_id[product_id]["price"] * quantity for product_id, quantity in quantities.items())
        created_at = datetime.utcnow().isoformat(timespec="seconds")

        cursor = db.execute(
            """
            INSERT INTO orders (customer_name, email, address, total, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                customer["name"].strip(),
                customer["email"].strip(),
                customer["address"].strip(),
                total,
                created_at,
            ),
        )
        order_id = cursor.lastrowid

        for product_id, quantity in quantities.items():
            product = products_by_id[product_id]
            db.execute(
                """
                INSERT INTO order_items (order_id, product_id, quantity, price)
                VALUES (?, ?, ?, ?)
                """,
                (order_id, product_id, quantity, product["price"]),
            )
            db.execute(
                "UPDATE products SET stock = stock - ? WHERE id = ?",
                (quantity, product_id),
            )

    return jsonify({"message": "Order placed successfully.", "order_id": order_id, "total": total}), 201


@app.get("/api/orders")
def list_orders():
    with get_db() as db:
        rows = db.execute(
            """
            SELECT id, customer_name, email, total, created_at
            FROM orders
            ORDER BY id DESC
            """
        ).fetchall()

    return jsonify({"orders": [dict(row) for row in rows]})


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
