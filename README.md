# Medicine Reminder System

A Flask and SQLite app to add medicines, see today's doses, mark them taken or skipped, and view history.

## Run
    python -m venv venv
    venv\Scripts\activate        # Windows
    source venv/bin/activate     # macOS / Linux
    pip install -r requirements.txt
    python app.py

Open http://127.0.0.1:5000

## Notes
- Browser reminders work only while the Today page is open. Reload it each new day.
- Single user, no login. Run it locally only.
- A study project, not a medical device.
