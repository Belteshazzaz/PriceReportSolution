# app.py

import json # For converting Plotly figure to JSON
import pandas as pd # For efficient data manipulation
import plotly.graph_objects as go # For creating the charts
import plotly.utils
from flask_login import LoginManager, UserMixin, login_user, logout_user, current_user, login_required
from flask import Flask, render_template, request, redirect, url_for, flash, get_flashed_messages # ADDED flash and get_flashed_messages
from flask_sqlalchemy import SQLAlchemy  # <-- NEW IMPORT
from werkzeug.security import generate_password_hash, check_password_hash # NEW IMPORT
from functools import wraps
import secrets # For generating passwords
import string # For generating passwords

# ... (rest of your imports) ...

# 1. Initialize the Flask Application
# --- LIST OF NIGERIAN STATES ---
NIGERIAN_STATES = [
    'Abia', 'Adamawa', 'Akwa Ibom', 'Anambra', 'Bauchi', 'Bayelsa', 'Benue', 
    'Borno', 'Cross River', 'Delta', 'Ebonyi', 'Edo', 'Ekiti', 'Enugu', 
    'Gombe', 'Imo', 'Jigawa', 'Kaduna', 'Kano', 'Katsina', 'Kebbi', 
    'Kogi', 'Kwara', 'Lagos', 'Nasarawa', 'Niger', 'Ogun', 'Ondo', 
    'Osun', 'Oyo', 'Plateau', 'Rivers', 'Sokoto', 'Taraba', 'Yobe', 'Zamf', 
    'FCT - Abuja' # Include the Federal Capital Territory
]
# ------------------------------


# 1. Initialize the Flask Application
app = Flask(__name__)
# ...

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

# app.py (New Charting Function)

def create_price_trend_chart(reports):
    # Convert the list of PriceReport objects into a Pandas DataFrame
    # This is the fastest way to aggregate and group data
    df = pd.DataFrame([r.__dict__ for r in reports])

    # If the reports list is empty, return an empty figure
    if df.empty:
        return None

    # Clean up the date to just the date part (ignoring the time)
    df['date_only'] = df['date_recorded'].dt.date
    
    # Calculate the average price per day
    daily_avg_price = df.groupby('date_only')['price'].mean().reset_index()

    # --- Plotly Chart Creation ---
    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=daily_avg_price['date_only'],
        y=daily_avg_price['price'],
        mode='lines+markers',
        name='Average Price (NGN)',
        line=dict(color='#007bff')
    ))

    # Configure the chart layout
    fig.update_layout(
        title_text='Average Price Trend Over Time',
        xaxis_title='Date Recorded',
        yaxis_title='Average Price (NGN)',
        hovermode='x unified',
        margin=dict(l=20, r=20, t=60, b=20)
    )

    # Convert the Plotly figure object into a JSON string
    # This is the format the HTML template will use to render the chart
    chart_json = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)
    return chart_json

# START: USER AUTHENTICATION & DATABASE MODELS (All models go here)

# ... (After PriceReport class definition) ...

class User(db.Model, UserMixin):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False) # Used for login
    password_hash = db.Column(db.String(128), nullable=False)
    # Role: 1 for Agent, 2 for Admin (simple role management)
    role = db.Column(db.Integer, default=1) 
    name = db.Column(db.String(100), nullable=False)
    sex = db.Column(db.String(10), nullable=False)
    fccpc_office = db.Column(db.String(100), nullable=False)
    # Link reports to the agent who submitted them
    reports = db.relationship('PriceReport', backref='reporter', lazy=True) 

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def is_admin(self):
        return self.role == 2

# We need to link reports to the user. UPDATE the PriceReport Model!
# In the PriceReport class, add a foreign key:
# user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)

# Organized PriceReport model

class PriceReport(db.Model):
    # Optional: table name for clarity
    __tablename__ = 'price_reports'
    
    # 1. Primary and Foreign Keys
    id = db.Column(db.Integer, primary_key=True)
    # This links the report to the user who submitted it
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    # 2. Core Data Fields
    agent_name = db.Column(db.String(80), nullable=False)
    product_name = db.Column(db.String(100), nullable=False)
    market_location = db.Column(db.String(100), nullable=False)
    price = db.Column(db.Float, nullable=False)
    unit = db.Column(db.String(50), nullable=False)
    
    # 3. Timestamp
    # This automatically records the time of creation
    date_recorded = db.Column(db.DateTime, default=db.func.now())

    # This method is used for printing the object for easy debugging
    def __repr__(self):
        return f'<Report {self.id}: {self.product_name} at {self.price}>'

login_manager = LoginManager()
login_manager.init_app(app)
# This sets the page users are redirected to if they try to access a protected page
login_manager.login_view = 'login' 
# Optional: A friendly message displayed when they are redirected
login_manager.login_message = 'Please log in to access this page.' 

# User loader function: tells Flask-Login how to find a user by their ID
@login_manager.user_loader
def load_user(user_id):
    # We'll define the User class next!
    return User.query.get(int(user_id))

# app.py (Inside register function)
# -------------------------------------------------------------------
# NEW: CUSTOM ADMIN ACCESS DECORATOR - PLACE IT HERE
# -------------------------------------------------------------------

def admin_required(f):
    """Custom decorator to restrict access to only users with role=2 (Admin)."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Check if user is logged in AND if they are an admin
        if not current_user.is_authenticated or not current_user.is_admin():
            flash('Access denied: You must be an administrator.', 'danger')
            return redirect(url_for('dashboard')) # Redirect to the standard dashboard
        return f(*args, **kwargs)
    return decorated_function
# -------------------------------------------------------------------

# NOW you can define the admin routes and use the decorator:

@app.route('/admin')
@admin_required # <-- This now works correctly!
def admin_dashboard():
    # Fetches all users for the admin to manage
    users = User.query.all()
    return render_template('admin_dashboard.html', users=users)


@app.route('/admin/reset/<int:user_id>', methods=['POST'])
@admin_required
def reset_password(user_id):
    # Retrieve the user to be reset
    user = User.query.get_or_404(user_id)

    # 1. Generate a secure, temporary password (10 characters)
    characters = string.ascii_letters + string.digits
    temp_password = ''.join(secrets.choice(characters) for i in range(10))

    # 2. Update the user's password hash
    user.set_password(temp_password)
    db.session.commit()

    # 3. Flash the temporary password to the ADMIN for IT support purposes
    flash(f"Password for **{user.name} ({user.email})** has been reset. New Temporary Password: **{temp_password}**", 'warning')
    
    return redirect(url_for('admin_dashboard'))


# app.py (New Route for Admin Role Assignment)

@app.route('/elevate_user/<int:user_id>')
@admin_required # Only existing Admins can run this function
def elevate_user(user_id):
    # 1. Find the user to be promoted
    user = User.query.get_or_404(user_id)

    # Prevent accidental demotion (if the user is already admin, do nothing)
    if user.is_admin:
        flash(f'{user.name} is already an Admin.', 'info')
        return redirect(url_for('admin_dashboard'))

    # 2. Update the user's role
    user.is_admin = True
    
    try:
        # 3. Commit the change to the database
        db.session.commit()
        flash(f'Success! {user.name} has been assigned the Admin role.', 'success')
        return redirect(url_for('admin_dashboard'))
    except:
        db.session.rollback()
        flash('An error occurred while assigning the Admin role.', 'danger')
        return redirect(url_for('admin_dashboard'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    # Only allow registration if no users exist (initial admin setup)
    if User.query.count() > 0 and not current_user.is_authenticated:
        flash('Registration is currently restricted. Please contact an Admin.', 'warning')
        return redirect(url_for('login'))
        
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        # --- CAPTURE NEW FIELDS ---
        name = request.form['name']
        sex = request.form['sex']
        fccpc_office = request.form['fccpc_office']
        # --------------------------

        if User.query.filter_by(email=email).first():
            flash('Email already registered!', 'danger')
            return redirect(url_for('register'))
            
        new_user = User(
            email=email,
            name=name, # PASS NEW FIELDS TO CONSTRUCTOR
            sex=sex,
            fccpc_office=fccpc_office
        )
        new_user.set_password(password)
        
        # Keep initial admin logic (first user is Admin)
        if User.query.count() == 0:
            new_user.role = 2 # Admin
            flash('Initial Admin account created! Please log in.', 'success')
        else:
            flash('Agent account created! You can now log in.', 'success')

        db.session.add(new_user)
        db.session.commit()
        return redirect(url_for('login'))
        
    return render_template('register.html', states=NIGERIAN_STATES)

# Login Route and Template

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard')) # If already logged in, go to dashboard
        
    if request.method == 'POST':
        user = User.query.filter_by(email=request.form['email']).first()
        
        if user and user.check_password(request.form['password']):
            login_user(user) # Logs the user in with Flask-Login
            flash('Logged in successfully!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password.', 'danger')
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

# 2. Define the main route (The Dashboard)
# ... (rest of your app.py code for the dashboard route) ...

# app.py (Updated dashboard function)

# app.py (CORRECTED and MERGED dashboard function)

@app.route('/')
@login_required
def dashboard():
    # 1. Fetch reports based on role (Admin vs. Agent)
    if current_user.is_admin():
        reports = PriceReport.query.order_by(PriceReport.date_recorded.desc()).all()
        view_title = "Admin View (All Reports)"
    else:
        # NOTE: Using current_user.name for friendly view, not email
        reports = PriceReport.query.filter_by(user_id=current_user.id).order_by(PriceReport.date_recorded.desc()).all()
        view_title = f"Agent View (Your Reports - {current_user.name})" 

    # 2. Generate the chart data (Must be done AFTER fetching reports and BEFORE return)
    # NOTE: If you implemented the geographic chart, include that logic here too!
    price_trend_chart_json = create_price_trend_chart(reports)

    # 3. Render the template once, passing all necessary data
    return render_template(
        'dashboard.html', 
        data=reports, 
        view_title=view_title, 
        price_trend_chart_json=price_trend_chart_json,
        # geographic_chart_json=geographic_chart_json # Uncomment if you added the second chart
    )

# ... (All your PriceReport class, routes, and functions go above this) ...

# app.py (New route for displaying the form)

@app.route('/report')
@login_required
def report_form():
    """Renders the HTML form for data entry."""
    # It just loads and displays the report_form.html file
    return render_template('report_form.html')

# app.py (New route for handling form submission)

@app.route('/submit', methods=['POST'])  # Only responds to POST requests from the form
@login_required
def submit_report():
    # Get the data submitted via the form
    if request.method == 'POST':
        # Collect data from the form fields using their 'name' attributes
        # 1. Automatically get the agent name from the logged-in user
        agent_name = current_user.name
        # 2. Collect other data from the form fields
        product_name = request.form['product_name']
        market_location = request.form['market_location']
        price = float(request.form['price']) # Convert to a floating point number
        unit = request.form['unit']

        # Create a new PriceReport object
        new_report = PriceReport(
            agent_name=agent_name, # Use the automated name
            product_name=product_name,
            market_location=market_location,
            price=price,
            unit=unit,
            # NEW: Link the report to the currently logged-in user
            user_id=current_user.id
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

# app.py (New Route for Deleting Reports - Add this to your routes section)

@app.route('/delete/<int:report_id>', methods=['POST'])
@admin_required # Only admins can delete reports
def delete_report(report_id):
    # Get the report by its ID, or return 404 if not found
    report_to_delete = PriceReport.query.get_or_404(report_id)

    try:
        db.session.delete(report_to_delete)
        db.session.commit()
        flash(f'Report ID {report_id} ({report_to_delete.product_name}) deleted successfully.', 'danger')
        return redirect(url_for('dashboard'))
    except:
        db.session.rollback()
        flash('An error occurred during report deletion.', 'danger')
        return redirect(url_for('dashboard'))
    
    
# app.py (New Route for Editing Reports - Add this to your routes section)

@app.route('/edit/<int:report_id>', methods=['GET', 'POST'])
@admin_required # Only admins can edit reports
def edit_report(report_id):
    report = PriceReport.query.get_or_404(report_id)
    
    global NIGERIAN_STATES
    
    if request.method == 'POST':
        # 1. Update the object properties with new form data
        # IMPORTANT: The agent_name is NOT updated as it is tied to the submitting user
        report.product_name = request.form['product_name']
        report.market_location = request.form['market_location']
        report.price = float(request.form['price'])
        report.unit = request.form['unit']
        
        try:
            # 2. Commit the changes to the database
            db.session.commit()
            flash(f'Report ID {report_id} updated successfully!', 'success')
            return redirect(url_for('dashboard'))
        except:
            db.session.rollback()
            flash('An error occurred while updating the report.', 'danger')
            return redirect(url_for('dashboard'))

    # GET request: Render the pre-filled form
    return render_template(
        'report_form.html', 
        report=report, # Pass the report object
        states=NIGERIAN_STATES, # Pass the states list
        form_title=f"Edit Report ID {report_id} by {report.agent_name}"
    )

# 5. Run the Application
if __name__ == '__main__':
    # 'app.run()' starts the server. debug=True makes it reload on changes.
    app.run(debug=True)