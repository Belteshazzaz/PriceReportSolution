# app.py

from flask import Flask, render_template, request, redirect, url_for, flash, get_flashed_messages # ADDED flash and get_flashed_messages
from flask_sqlalchemy import SQLAlchemy  # <-- NEW IMPORT

# ... (rest of your imports) ...

# 1. Initialize the Flask Application
app = Flask(__name__)

# --- NEW CONFIGURATION START ---

# Tell Flask where the SQLite database file will be stored.
# 'sqlite:///project.db' means a file named 'project.db' in the project directory.
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///project.db'

# Disable a deprecation warning (good practice)
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# --- NEW: Add a secret key for session management and flashing messages ---
app.config['SECRET_KEY'] = 'a_very_secret_key_that_should_be_complex_in_production'

# Create the database object
db = SQLAlchemy(app)

# --- NEW CONFIGURATION END ---

# 2. Define the main route (The Dashboard)
# ... (rest of your app.py code for the dashboard route) ...

# app.py (continued)

# ... (after db = SQLAlchemy(app)) ...

# 3. Define the Database Model
class PriceReport(db.Model):
    # __tablename__ is optional but good for clarity
    __tablename__ = 'price_reports'
    
    # Define the columns (fields) for the table
    id = db.Column(db.Integer, primary_key=True)
    agent_name = db.Column(db.String(80), nullable=False)
    product_name = db.Column(db.String(100), nullable=False)
    market_location = db.Column(db.String(100), nullable=False)
    price = db.Column(db.Float, nullable=False)
    unit = db.Column(db.String(50), nullable=False)
    # default=datetime.utcnow is used to automatically record the time of creation
    date_recorded = db.Column(db.DateTime, default=db.func.now())

    # This method is used for printing the object for easy debugging
    def __repr__(self):
        return f'<Report {self.id}: {self.product_name} at {self.price}>'

# ... (rest of your app.py code) ...

# app.py (Updated dashboard function)

# 4. Define the main route (The Dashboard)
@app.route('/')
def dashboard():
    # --- CHANGED: Fetch ALL reports from the database, ordered by date (newest first) ---
    reports = PriceReport.query.order_by(PriceReport.date_recorded.desc()).all()
    # ----------------------------------------------------------------------------------

    # The 'reports' object is passed to the template using a variable named 'data'.
    return render_template('dashboard.html', data=reports)

# ... (rest of your app.py code) ...

# app.py (Final Section)

# ... (All your PriceReport class, routes, and functions go above this) ...

# app.py (New route for displaying the form)

@app.route('/report')
def report_form():
    """Renders the HTML form for data entry."""
    # It just loads and displays the report_form.html file
    return render_template('report_form.html')

# app.py (New route for handling form submission)

@app.route('/submit', methods=['POST'])  # Only responds to POST requests from the form
def submit_report():
    # Get the data submitted via the form
    if request.method == 'POST':
        # Collect data from the form fields using their 'name' attributes
        agent_name = request.form['agent_name']
        product_name = request.form['product_name']
        market_location = request.form['market_location']
        price = float(request.form['price']) # Convert to a floating point number
        unit = request.form['unit']

        # Create a new PriceReport object
        new_report = PriceReport(
            agent_name=agent_name,
            product_name=product_name,
            market_location=market_location,
            price=price,
            unit=unit
        )

        try:
            # Add the new object to the database session
            db.session.add(new_report)
            # Commit the changes
            db.session.commit()

            # --- NEW: Flash a success message ---
            flash(f'Report for "{product_name}" saved successfully!', 'success')

            # Redirect the user back to the dashboard
            return redirect(url_for('dashboard'))
        except:
            # Basic error handling
            db.session.rollback()
            return "There was an issue submitting your report.", 500 # Return an error status

    # If someone tries to visit /submit directly (GET), send them back to the form
    return redirect(url_for('report_form'))

# 5. Run the Application
if __name__ == '__main__':
    # 'app.run()' starts the server. debug=True makes it reload on changes.
    app.run(debug=True)