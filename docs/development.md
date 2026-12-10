# Development

## Structure

- `unotes_project/`: Django settings, root URLs, and WSGI/ASGI entry points.
- `notes/models.py`: courses, topics, notes, documents, sharing, study data, and reminders.
- `notes/views.py`, `notes/forms.py`, and `notes/urls.py`: application behavior, validation, and routes.
- `notes/templates/notes/`: server-rendered pages. `base.html` supplies navigation and shared styling.
- `notes/migrations/`: database schema history.
- `static/`: Tailwind source and generated CSS. Templates currently load Tailwind via CDN.

See the [README](../README.md) for local setup, migrations, and test commands.

## Main workflows

Users organize notes and documents under topics and courses they own. A new user can follow the onboarding sequence or skip it. Notes may be shared with specific users for viewing or editing; shared editors cannot move a note to another topic.

Summaries and flashcards use the selected provider (`AI_PROVIDER=gemini`, the default, or `AI_PROVIDER=groq`) when its API key is configured and the request succeeds, otherwise they use basic rule-based fallbacks. The first 2,000 characters are sent to the selected provider; the application does not automatically send notes to a second provider on failure. Flashcard review status is stored per user. Reminders are displayed in the application; no background notification delivery is implemented. Note-form drafts are stored in the current browser tab and can be restored there; they are not a server-side backup or cross-device autosave.

Search operates on the signed-in user's notes and supports course, topic, and update-date filters. The analytics dashboard displays available counts and activity data, but activity and study-session tracking are not comprehensive.

## Tests and checks

```bash
python manage.py test notes
python manage.py check
```

Tests use a separate Django test database. Add tests for both authorized and unauthorized access when changing ownership or sharing behavior. For deployment checks, also run `python manage.py check --deploy` with representative production settings and review the results; passing checks alone does not establish security.

## UI and accessibility

Templates use Tailwind utility classes, Alpine.js for navigation interactions, and CKEditor for rich-text editing. The project also has a Tailwind build script:

```bash
npm install
npm run build
```

The current base template uses the Tailwind CDN rather than the generated stylesheet; building CSS alone does not switch it to local assets.

When changing pages, test narrow and wide viewports, keyboard navigation, visible focus, form errors, dark mode, and the mobile menu. Earlier responsiveness reports are historical observations, not evidence that the current application has been verified on every device.

## Password reset

Development email uses the console backend. The application has custom reset request and confirmation views and templates, but the configured success URLs for the done and complete pages are not currently registered in `notes/urls.py`. Signup uses Django's standard `UserCreationForm`, which does not collect an email address. Address and test these gaps before relying on password reset.
