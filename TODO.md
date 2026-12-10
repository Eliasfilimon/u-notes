# TODO

This is a working list, not a claim that the application is ready for production.

## Reliability and setup

- Reconcile `Pipfile` and `Pipfile.lock` with `requirements.txt` and verify a clean installation.
- Test Gemini live with non-sensitive sample notes and a configured API key; verify model availability and assess output quality.
- Complete and test the password-reset flow, including its done and complete routes and how users provide an email address.
- Expand tests for signup, file uploads, exports, sharing, reminders, and the complete onboarding flow.
- Review analytics activity tracking and study-session collection for completeness.

## Security and deployment

- Design and implement private, persistent storage for documents, voice notes, and editor uploads, with authorization on access and a migration plan for existing files.
- Review rich-text sanitization, upload content validation, and the security of the current editor.
- Review rate limiting, trusted proxy configuration, production secrets, backups, and logging.
- Decide on a production database and implement and test its configuration; the current settings use SQLite.
- Verify the complete deployment process on the intended hosting platform.

## Product improvements

- Add actual email or push delivery and scheduling if reminders should notify users outside the application. Current reminders are in-app only.
- Improve accessibility and test responsive layouts across devices.
- Evaluate more durable, conflict-aware note drafts; current drafts are stored in a browser tab.
