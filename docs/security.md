# Security

This document describes the current application and known gaps, not a security certification. Do not use U-Notes for private student data in production until the outstanding risks have been addressed and independently tested.

## Existing controls

- Django authentication, CSRF middleware, password validators, and owner checks protect many application views. Shared-note views also check sharing permissions.
- Document forms check upload extension and size; voice-note uploads check extension and size. These checks do **not** validate actual file content.
- Selected destructive actions use POST and CSRF protection.
- Production settings enable HTTPS-related options and secure cookies when `DJANGO_DEBUG=False`; custom middleware adds security headers and request-rate limits.

## Known limitations

- **Uploads and privacy:** Documents, voice notes, and CKEditor uploads need a private, persistent storage design and authorization-controlled delivery. Extension and size checks alone do not establish that a file is safe. Review all upload paths and avoid exposing media directly.
- **Rich text:** Note content is rendered as HTML. Review sanitization and the editor's upload and browsing endpoints, including shared-note access. Input-pattern blocking and browser headers are not substitutes for robust sanitization.
- **Rate limiting:** The default cache is process-local and the middleware reads `X-Forwarded-For`; it is not a distributed rate limiter and requires a trusted proxy design. It should not be represented as DDoS protection.
- **Production secrets:** The settings contain a development secret fallback and debug defaults to enabled. Explicitly configure production values.
- **Password reset:** The current flow has missing success routes and signup does not collect an email address. See [development.md](development.md).
- **Data retention:** Browser-tab drafts can contain note content on the user's device. Database backups, media backups, retention, and deletion policies require deliberate design.
- **Testing:** Existing tests cover selected ownership and sharing paths, not every endpoint or threat. Security assertions in older audit summaries were not independent verification.

## Before production

1. Resolve the issues above and review all endpoints, including direct file access and shared-note operations.
2. Configure HTTPS, a unique secret key, explicit allowed hosts and trusted origins, secure cookies, and a trusted proxy setup.
3. Run automated tests and `python manage.py check --deploy` with representative production settings; investigate every relevant warning.
4. Test upload restrictions, authorization, account recovery, backups, and restoration.
5. Arrange a security review and define an incident-response process before accepting sensitive information.
