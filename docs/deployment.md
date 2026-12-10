# Deployment

**The current repository is not production-ready for private student data.** In particular, private persistent media storage, upload handling, rich-text security, and a complete password-reset flow need work. See [security.md](security.md) and [TODO.md](../TODO.md).

## Current configuration

`unotes_project/settings.py` configures SQLite, not PostgreSQL. It does not parse `DATABASE_URL`; provisioning a PostgreSQL database alone will not connect it to the application. The SQLite database defaults to `db.sqlite3`, and uploads default to `media/` under the project directory.

These paths can be changed:

| Variable | Purpose |
| --- | --- |
| `DJANGO_SQLITE_PATH` | SQLite database file path |
| `DJANGO_MEDIA_ROOT` | Directory for uploaded files |

A persistent disk only provides persistence if these paths actually point to it, the application can access it, and the hosting platform supports the chosen arrangement. Configure and test backups and restores separately. The current file URLs and editor upload handling do not provide a complete private-media solution; do not expose sensitive uploads based on persistence alone.

## Environment variables

Set a strong, unique `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=False`, a comma-separated `DJANGO_ALLOWED_HOSTS`, and HTTPS origins in `DJANGO_CSRF_TRUSTED_ORIGINS`. Do not use the development secret or wildcard hosts as a production shortcut.

Optional settings include `AI_PROVIDER` (`gemini` or `groq`), `GEMINI_API_KEY`, `GEMINI_MODEL`, `GROQ_API_KEY`, `GROQ_MODEL`, `DJANGO_ADMIN_URL`, the SQLite and media paths above, and SMTP settings (`EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, and `DEFAULT_FROM_EMAIL`). Provider availability and free limits can change. Inspect `unotes_project/settings.py` for the full list and defaults. `.env.example` is a reference only; Django does not automatically load that file.

With `DJANGO_DEBUG=False`, the settings select SMTP; with debug enabled, they select the console email backend. The password-reset workflow has unresolved routing and email-collection gaps; see [development.md](development.md).

## Build and launch

Use the dependency installation described in the [README](../README.md); the Pipfile and requirements file still need reconciliation. For a verified environment, the usual Django steps are:

```bash
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py check --deploy
gunicorn unotes_project.wsgi:application --bind 0.0.0.0:8000
```

Use the hosting platform's assigned port and configure HTTPS, hosts, trusted origins, secrets, writable paths, and logging appropriately. `render.yaml`, `Procfile`, and `deploy/` are starting points, not a guarantee of a working or secure deployment. In particular, `render.yaml` declares a disk but does not set the database and media paths to that disk. Review the configuration against the platform's current documentation and test migrations, static files, uploads, restarts, and backup restoration.

For a VPS, `deploy/gunicorn.service` and `deploy/nginx.conf` are examples requiring site-specific paths and configuration. Do not expose the development server to the internet.

## GitHub Actions CI/CD

`.github/workflows/ci-cd.yml` runs Django checks, checks for missing migrations, applies migrations to an ephemeral SQLite database, collects static files, and runs the `notes` test suite on pull requests and pushes to `main`. The workflow also supports manual test runs.

After a successful push to `main`, the deployment job sends the tested commit SHA to a Render deploy hook. Pull requests and manual runs do not deploy. To enable this:

1. Connect the Render service to this repository and configure its build, runtime, environment variables, and storage as appropriate.
2. In Render, copy the service's **Deploy Hook** URL from its settings. Treat the entire URL as a secret.
3. In GitHub, create a `production` environment and add `RENDER_DEPLOY_HOOK_URL` as an environment secret (or add it as a repository secret). Configure environment approvals if desired.
4. Disable Render's automatic deploy-on-push for this service so it cannot bypass the test job.
5. Push to `main` and inspect both GitHub Actions and Render. If the hook is missing, the deployment job fails with a configuration message.

The workflow confirms that Render **accepted the deployment request**; it does not wait for the build, migration, or rollout to succeed. Verify the actual deployment in Render. A newer workflow run cancels an in-progress run on the same ref, but it cannot cancel a deployment request Render has already accepted.

## Operational checks

- Run tests and Django deployment checks with production-like settings.
- Confirm HTTPS, allowed hosts, CSRF origins, and cookie settings.
- Verify database and media persistence across restarts and deployments; test backups and restores.
- Configure and test email only after fixing the password-reset flow.
- Monitor application logs, disk usage, and failed requests without logging secrets or private note contents.
- Review the [security guide](security.md); do not enable debug mode publicly to troubleshoot.
