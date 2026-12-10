# U-Notes

U-Notes is a Django application for organizing study materials by course and topic. It includes rich-text notes, documents, note sharing and comments, search, flashcards, summaries, study reminders, and an analytics dashboard.

## Local development

The application runs on Python 3.12 with SQLite. Create a virtual environment, activate it, and install the dependencies:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

`requirements.txt` is the installation source used here. `Pipfile` and `Pipfile.lock` need reconciliation with it; do not assume they describe the same environment.

Initialize the database and start the development server:

```bash
python manage.py migrate
python manage.py runserver
```

Open <http://127.0.0.1:8000/> and create an account. New users can follow the setup flow to create a course, a topic, and their first note. To create an administrator, run `python manage.py createsuperuser`.

Run the automated tests and Django's system checks:

```bash
python manage.py test notes
python manage.py check
```

Local data defaults to `db.sqlite3` and `media/`. Development email is printed to the console. The optional `GEMINI_API_KEY` enables Gemini-backed summaries and flashcards; the application uses a basic fallback when it is absent or the API fails. `GEMINI_MODEL` can override the default model; verify its availability with your provider.

To use Groq instead, set `AI_PROVIDER=groq` and `GROQ_API_KEY` in the server environment. `GROQ_MODEL` defaults to `openai/gpt-oss-120b`; check your account's available models and free-tier limits. The selected provider receives up to 2,000 characters of the note when a user requests generation. No API key is needed for the basic local fallback. Avoid sending private notes before reviewing the provider's terms.

## Documentation

- [Development guide](docs/development.md): architecture, workflows, and testing.
- [Deployment guide](docs/deployment.md): configuration, storage, email, and deployment limitations.
- [Security guide](docs/security.md): existing controls and known risks.
- [TODO](TODO.md): outstanding work.

**Production warning:** The current upload and media setup is not yet suitable for private student data. Review the deployment and security guides before deploying.
