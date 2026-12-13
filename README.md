# BlogSpace Pro – Thiranex Task 4

A responsive Flask blogging platform with accounts, post management, categories, search, likes, comments, profile editing and a personal dashboard.

## Run on Windows / VS Code
1. Extract the ZIP and open this folder in VS Code.
2. In the terminal run:
   `py -m venv venv`
3. Install packages:
   `.\venv\Scripts\python.exe -m pip install -r requirements.txt`
4. Start:
   `.\venv\Scripts\python.exe app.py`
5. Visit `http://127.0.0.1:5000` and register an account.

## Features
- Registration, login, logout and password hashing
- Create, edit and delete your own posts
- Categories and keyword search
- Like / unlike posts
- Comment on posts
- Dashboard with post, comment and received-like counts
- Editable user bio
- About and contact pages
- SQLite database auto-created in `instance/blog.db`

## Notes
This is a local demonstration project. The contact form displays a confirmation but does not send email. Before public deployment, set a strong SECRET_KEY, disable debug mode and use a production server.
