"""Profile text used by the static cards. Edit here, then run:

    PYTHONPATH=src python -m cards

Only facts supplied by Om Modi belong here. No invented outcomes or credentials.
"""

NAME = "OM MODI"
ROLE = "BUSINESS ANALYST  |  STRATEGY & CONSULTING  |  TRANSFORMATION"  # resume headline, shortened to fit the hero
TAGLINE = ("Turning Business Questions into", "Data-Driven Decisions.")
HERO_TOOLS = ("POWER BI", "SQL", "PYTHON", "TABLEAU", "EXCEL")
HERO_META = "MUMBAI, INDIA  ·  1.8+ YEARS  ·  PGDM BUSINESS ANALYTICS"

INTERESTS = (
    ("Analytics", ("Business Intelligence", "Data Analytics", "Data Visualization", "Predictive Analytics")),
    ("Business", ("Business Strategy", "Management Consulting", "Business Transformation", "Operational Excellence")),
    ("Problem Solving", ("Root Cause Analysis", "Structured Problem Solving", "Decision Support", "Process Improvement")),
)

# Lines for the animated typing headline under the hero (typed, held, erased, next).
TYPING = (
    "Business Analyst @ Xanadu Reality, Mumbai",
    "Turning business questions into data-driven decisions",
    "Power BI · SQL · Python · Excel · Tableau",
    "1,800+ customer journeys analysed · 3–5% lower churn",
    "Open to Management & Strategy Consulting roles",
)

# Core competencies from the resume, grouped so a recruiter can scan them in seconds.
COMPETENCIES = (
    ("Strategy & Consulting", ("Strategic Problem-Solving", "Strategy Development", "Management Consulting",
                               "Business Transformation", "Strategic Recommendations", "Market Insights")),
    ("Business Analysis", ("Business Analysis", "Business Requirements", "Business Research",
                           "Stakeholder Management", "Cross-Functional Collaboration", "Customer Journey Analysis")),
    ("Performance & Operations", ("Performance Analysis", "KPI Monitoring", "Process Improvement",
                                  "Operational Excellence", "Root Cause Analysis", "Data-Driven Decision-Making")),
)

SKILLS = (
    ("BI & Visualization", ("Power BI", "DAX", "Tableau", "Looker Studio", "Excel")),
    ("Data & Programming", ("SQL", "Microsoft SQL Server", "Python", "Pandas", "NumPy", "R")),
    ("Platforms & Tools", ("Azure Databricks", "Microsoft Office", "GitHub", "Canva")),
    ("Analytical Methods", ("EDA", "Statistical Modelling", "Time Series Analysis", "Predictive Modelling")),
    ("Business", ("KPI Frameworks", "Stakeholder Management", "Customer Journey Analysis", "Root Cause Analysis")),
)

# (value, label) — all figures from Om's resume.
IMPACT = (
    ("1,800+", "customer journeys analysed"),
    ("3–5%", "reduction in customer churn"),
    ("~40%", "fewer reporting inconsistencies"),
    ("200+", "franchise consultants on dashboards"),
    ("5+", "business functions in one KPI framework"),
    ("10,000+", "customer records segmented"),
)

# Tech stack in tiers, like a "what I use" board. (monogram, name, note) — monograms are
# plain text tiles, not product logos. Everything here comes from the resume.
STACK = (
    ("DAILY DRIVERS", "Core tools at work", (
        ("PBI", "Power BI", "dashboards"),
        ("SQL", "SQL", "querying"),
        ("XL", "Excel", "models"),
        ("Py", "Python", "analysis"),
        ("DAX", "DAX", "measures"),
    )),
    ("ALSO IN MY TOOLKIT", "Used on projects", (
        ("Tb", "Tableau", "visuals"),
        ("LS", "Looker Studio", "reports"),
        ("DBx", "Azure Databricks", "big data"),
        ("R", "R", "statistics"),
        ("pd", "Pandas", "wrangling"),
        ("np", "NumPy", "numerics"),
    )),
    ("CERTIFIED IN", "Recent certifications", (
        ("GenAI", "Generative AI", "IIM Mumbai"),
        ("λ", "AWS Serverless", "Udemy"),
        ("PG", "PostgreSQL", "Udemy"),
        ("DV", "Data Viz", "Accenture"),
        ("XL", "Excel Skills", "JPMorgan · Forage"),
    )),
)
STACK_METHODS = ("EDA", "Statistical Modelling", "Time Series Analysis", "Predictive Modelling",
                 "KPI Frameworks", "Root Cause Analysis")

# (metric, metric label, title, story) — Key Achievements, worded as on the resume.
ACHIEVEMENTS = (
    ("3–5%", "LOWER CHURN", "Improved Customer Retention",
     ("Analysed 1,800+ customer journeys, identifying", "funnel drop-offs and contributing to a 3–5%", "reduction in customer churn.")),
    ("5+", "FUNCTIONS UNIFIED", "Strengthened Performance Visibility",
     ("Consolidated data across 5+ business functions", "into a unified KPI framework, improving", "performance monitoring and decision-making.")),
    ("~40%", "FEWER INCONSISTENCIES", "Enhanced Operational Efficiency",
     ("Standardised KPI definitions and reporting", "processes, reducing reporting inconsistencies", "by approximately 40%.")),
    ("200+", "CONSULTANTS COVERED", "Delivered Data-Driven Insights",
     ("Built performance dashboards for 200+ franchise", "consultants, identifying performance gaps and", "supporting strategic resource allocation.")),
)

# (role, company, dates, location, highlights)
EXPERIENCE = (
    ("Business Analyst", "Xanadu Reality", "Feb 2025 – Present", "Mumbai", (
        "Consolidated data from 5+ functional areas into a unified KPI framework for performance and funnel visibility",
        "Analysed 1,800+ customer journeys to find booking-funnel drop-offs, supporting a 3–5% reduction in churn",
        "Built performance dashboards for 200+ franchise consultants to spot gaps and guide resource allocation",
        "Standardised KPI definitions and reporting, reducing reporting inconsistencies by approximately 40%",
    )),
    ("Data Analyst Intern", "LiquidMind AI Ltd", "May 2024 – Jun 2024", "Remote", (
        "Evaluated customer behaviour and business performance data to identify engagement trends",
        "Developed 3+ analytical data models with 3+ cross-functional teams to support product decisions",
    )),
    ("Business Analyst Intern", "Imagine PowerTree Ltd", "Dec 2023 – Jan 2024", "Ahmedabad", (
        "Turned customer feedback and operational data into insights, improving actionable insight quality by 16%",
        "Contributed to 4 innovation proposals presented at Gujarat Vibrant 2024 to the Hon. Chief Minister of Gujarat",
    )),
)

# (title lines, focus, glyph, tag)
PROJECTS = (
    (("Customer Churn Diagnostic", "& Retention Strategy"), "10,000+ records, churn drivers ranked", "segments", "CASE · MAR 2025"),
    (("Why People Are Attracted", "to Fake Links?"), "1,000+ samples, phishing-risk patterns", "scatter", "RESEARCH · JAN 2025"),
    (("From Data to Decisions:", "Commerce Insight Framework"), "Demand and inventory planning insights", "flow", "ANALYTICS · JAN 2025"),
    (("Revenue Performance", "Analytics"), "Revenue trends, drivers and variance", "line", "DASHBOARD"),
    (("Revenue Billing &", "Collection Dashboard"), "Billing, collections and receivables", "stack", "DASHBOARD"),
    (("Inventory", "Analytics"), "Stock levels, movement and ageing", "bars", "DASHBOARD"),
    (("Lead Conversion", "Analysis"), "Funnel stages and lead-to-conversion", "funnel", "DASHBOARD"),
    (("Business Performance", "Monitoring"), "KPI frameworks for performance tracking", "gauge", "DASHBOARD"),
    (("Brokerage", "Analytics"), "Brokerage performance and revenue mix", "donut", "DASHBOARD"),
)

EDUCATION = (
    ("PGDM – Business Analytics", "Pune Institute of Business Management (PIBM)", "Pune · Jun 2025"),
    ("B.Tech – Electrical Engineering", "Institute of Infrastructure Technology Research and Management (IITRAM)", "Ahmedabad"),
)

CERTIFICATIONS = (
    ("Generative AI for Data-Driven Business Decision-Making", "IIM Mumbai"),
    ("Data Analytics and Visualization Job Simulation", "Accenture"),
    ("Excel Skills Job Simulation", "JPMorgan Chase & Co. · Forage"),
    ("PostgreSQL: Become an SQL Developer", "Udemy"),
    ("Mastering AWS Serverless: Hands-On with Core AWS Services", "Udemy"),
)

OPEN_TO = ("Management Consulting", "Strategy Consulting", "Business Consulting", "Business Analyst roles")

LINKS = {
    "linkedin": ("LinkedIn", "https://linkedin.com/in/om-modi-connect"),
    "email": ("Email", "mailto:om.modi.info@gmail.com"),
    "github": ("GitHub", "https://github.com/OmModi-164"),
    "portfolio": ("Portfolio", "https://github.com/OmModi-164?tab=repositories"),
    "instagram": ("Instagram", "https://instagram.com/ommodi_164"),
    "theme": ("Theme", "https://github.com/settings/appearance"),
}
