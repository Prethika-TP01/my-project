# Shopping App

A small full-stack Python shopping app with:

- Flask backend
- SQLite database
- HTML, CSS, and JavaScript frontend
- Product listing, cart, checkout, and orders

## Run

```powershell
cd shopping_app
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Open:

```text
http://127.0.0.1:5000
```

The database is created automatically in your system temp folder as `shopping_app.db`.
To choose a custom database location, set `SHOPPING_DB_PATH` before starting the app.
