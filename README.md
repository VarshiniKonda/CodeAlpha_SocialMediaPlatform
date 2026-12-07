# CodeAlpha Social Media Platform

Gather is a beginner-friendly social media application built with Django. Members can create a profile, share text and images, and connect through likes, comments, and follows.

## Features

- Django-powered registration, login, logout, and built-in password validation.
- Personal profiles with an optional picture, short bio, joined date, post list, and follower/following lists.
- Image and text posts, shown newest first, with author-only editing and deletion.
- Likes, comments, and follow/unfollow actions with database uniqueness constraints.
- Responsive layouts for mobile, tablet, and desktop.
- Server-side validation, CSRF protection, private-operation authentication, and ownership checks.
- Django admin pages for application data.

## Technology stack

- Python 3.10+
- Django 5.2
- SQLite
- HTML, CSS, and vanilla JavaScript
- Pillow for image validation and processing

## Project structure

```text
CodeAlpha_SocialMediaPlatform/
├── config/
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
├── social/
│   ├── __init__.py
│   ├── migrations/
│   │   ├── __init__.py
│   │   └── 0001_initial.py
│   ├── static/social/
│   │   ├── css/styles.css
│   │   ├── favicon.ico
│   │   └── js/app.js
│   ├── templates/social/
│   │   ├── _post_card.html
│   │   ├── base.html
│   │   ├── edit_profile.html
│   │   ├── feed.html
│   │   ├── follow_list.html
│   │   ├── login.html
│   │   ├── post_form.html
│   │   ├── profile.html
│   │   └── register.html
│   ├── admin.py
│   ├── apps.py
│   ├── forms.py
│   ├── models.py
│   ├── signals.py
│   ├── tests.py
│   ├── test_urls.py
│   ├── urls.py
│   └── views.py
├── .env.example
├── .gitignore
├── manage.py
├── requirements.txt
└── README.md
```

## Screenshots

Screenshots are optional and have not been included. If you add them later, place the images in a `screenshots/` directory and link them here.

## Installation on Windows

1. Install Python 3.10 or later and open PowerShell in the project folder.
2. Create and activate a virtual environment:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   If PowerShell blocks activation, use `.\.venv\Scripts\activate.bat` from Command Prompt instead.
3. Install dependencies:

   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```
4. Create the local database tables:

   ```powershell
   python manage.py migrate
   ```
5. (Optional) Create an admin account:

   ```powershell
   python manage.py createsuperuser
   ```
6. Start the development server and open http://127.0.0.1:8000/:

   ```powershell
   python manage.py runserver
   ```

The development server serves uploaded media locally with SQLite and `DEBUG=True` by default. These defaults are for local development only.

## Run tests

Run the complete Django test suite:

```powershell
python manage.py test
```

Useful project checks:

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
```

Static assets are served by Django's development server and can be verified with:

```powershell
python manage.py findstatic social/css/styles.css
python manage.py collectstatic --noinput
```

## Important limitations

- This project is intended for learning and local development, not as-is for production deployment.
- The default database is SQLite and the default media backend stores uploads on the local filesystem.
- There are no private accounts, direct messages, content moderation tools, password-reset email workflow, or production-ready upload storage.
- Authentication uses Django's default username/password model; registration requires an email, but email ownership is not verified.
- Local development uses a clearly marked, insecure fallback secret key. Never use it outside local development; set a newly generated `DJANGO_SECRET_KEY` for production.
- Feed pagination and automated integration tests against external email or storage services are not included.
