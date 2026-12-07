# Gather – Social Media Platform

Gather is a Django-based social media web application developed as part of the CodeAlpha Full Stack Development Internship.

It allows users to create profiles, share posts, interact with others, and build connections through a simple social platform.

## Features

- User registration, login, and logout.
- Create and edit user profiles.
- Upload profile pictures.
- Create text and image posts.
- View posts in a social feed.
- Edit and delete your own posts.
- Like and unlike posts.
- Comment on posts and manage your own comments.
- Follow and unfollow users.
- View followers and following lists.
- Responsive user interface.

## Technology Stack

- Python
- Django
- HTML, CSS, JavaScript
- SQLite
- Pillow

## Installation and Setup

**1. Clone the repository**

```bash
git clone https://github.com/VarshiniKonda/CodeAlpha_SocialMediaPlatform.git
cd CodeAlpha_SocialMediaPlatform
```

**2. Create and activate a virtual environment**

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**3. Install dependencies**

```bash
pip install -r requirements.txt
```

**4. Apply database migrations**

```bash
python manage.py migrate
```

**5. Start the development server**

```bash
python manage.py runserver
```

Open the application:

http://127.0.0.1:8000/

## Tests and Checks

Run automated tests:

```bash
python manage.py test social
```

Run Django system checks:

```bash
python manage.py check
```

## Project Information

- **Internship:** CodeAlpha Full Stack Development
- **Task:** Task 2 – Social Media Platform
- **Project Name:** Gather
- **GitHub:** https://github.com/VarshiniKonda/CodeAlpha_SocialMediaPlatform
