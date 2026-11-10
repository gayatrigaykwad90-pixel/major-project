# Email delivery foundation

EduGraph has a persisted mail boundary, but no real provider adapter is
implemented or selected. Registration creates a pending verification email in
the outbox. With `EMAIL_PROVIDER=unconfigured` the worker stops before claiming
rows, so messages remain pending and no message is marked delivered.

## Components

- `EmailVerificationToken` stores a SHA-256 digest, user, expiration, optional
  consumption time, and creation time. The outbox stores a random event nonce,
  not the verification URL. The worker derives the URL in memory with a
  domain-separated HMAC keyed by `JWT_SECRET`; only the digest is persisted.
  Keep the configured key stable until queued verification events expire.
- `EmailNotificationOutbox` stores a unique business `event_key`, recipient,
  notification type, and only the subject/body needed to deliver the message.
  Future assessment notices should contain a link to the existing authorized
  report/result endpoint rather than full result data.
- `enqueue_email()` flushes the outbox row but does not commit. The caller must
  add it to the same database transaction as the business event. Delivery runs
  separately, so a provider timeout/rejection does not roll back business data.
- `run_once()` claims a bounded batch, sends using a provider adapter, and
  records sent, retryable, or permanently failed state. Retryable failures use
  exponential backoff capped by `EMAIL_RETRY_MAX_SECONDS`; attempts are bounded
  by `EMAIL_MAX_ATTEMPTS`. Expired worker leases can be reclaimed.
- Supported choices today are `unconfigured` and `fake`. `fake` performs no
  network I/O and is rejected in production. A real provider must be implemented
  and registered in `app.services.mail_provider` before production delivery can
  work; no vendor, credentials, or production adapter is included. The adapter
  must honor the passed timeout (which must be shorter than the worker lease)
  and use the supplied idempotency key if supported by that provider.

The worker is intentionally single-shot and can be invoked with
`python -m app.services.notification_worker` from `backend/`; schedule it with
the deployment's existing process scheduler after a real provider adapter is
implemented and configured. No task queue is added.

## Claiming and delivery guarantees

Claims are conditional database state transitions from `pending`/`retryable`
(or an expired `sending` lease) to `sending`, guarded by a per-claim lease token.
PostgreSQL serializes concurrent updates to the same row and rechecks the state
predicate after lock waits. SQLite has no row-level `SELECT FOR UPDATE`; its
single-writer behavior plus the conditional update prevents two successful
claims of the same row. A SQLite `busy`/`locked` race yields an empty batch, so a
later invocation can retry it. The unit tests exercise separate concurrent
SQLite sessions; PostgreSQL-specific concurrency has not been run here.

Delivery is **at least once**, not exactly once. If a provider accepts a message
and the worker crashes before recording `sent`, the expired lease can be
reclaimed and the same event sent again. Stable `event_key` values prevent
duplicate outbox events, and adapters pass that key to providers that support
idempotency. Providers without idempotency may deliver duplicates in this
crash window. Delivery errors are stored/logged only by exception class; raw
provider text, credentials, recipient, and message body are excluded.

## Persistence and migration

Migration `0008_email_delivery_infrastructure` adds nullable
`users.email_verified_at`, the verification-token table, the notification
outbox, constraints, and indexes. A partial unique index permits at most one
unconsumed token per user. Existing users remain `NULL` and must use the
enumeration-resistant resend endpoint before student login/protected APIs are
available. The explicit local demo seeder marks its gated demo student as
verified; its safeguards remain unchanged.

The migration was created but not run. Never infer that an existing database
has these tables until its migration state is checked in the appropriate
deployment process.

Revision `0008_email_delivery_infrastructure` is currently being validated
before its first tracked release. If an environment has already applied an
earlier, externally distributed definition of revision 0008 (for example, one
whose outbox state constraint omits `cancelled`), editing this revision will
not update that database. Confirm migration history through the deployment's
approved process; such databases need a new forward migration rather than a
rerun or rewrite of an applied revision.

### Downgrading from revision 0008 — destructive operation

Downgrading from revision 0008 to any prior revision **permanently destroys
email-specific schema and persisted verification state**. A downgrade
removes, in the order documented by `alembic/versions/0008_email_delivery_infrastructure.py`:

1. The `email_verification_tokens` table and all of its rows (verification
   tokens, user bindings, expiry timestamps, and consumption state).
2. The `email_notification_outbox` table and all of its rows (queued,
   claimed, sent, retryable, and permanently failed delivery records, with
   `event_key`, recipient, subject, body, attempt history, and lease data).
3. The `users.email_verified_at` column and all of its values (persisted
   verification timestamps per student user).

This is an intentional and irreversible data-loss event. Any email tokens,
verification links, or queued/outbox delivery records that existed before the
downgrade are unrecoverable. Users whose `email_verified_at` is removed will
be forced to re-verify their email before student login or protected API
access, because every student-only dependency checks `email_verified_at` is
non-null.

**Operator approval is mandatory before downgrading.** Review the impact
assessment before performing a downgrade:
- Confirm in writing that the immediate data loss (tokens, outbox history,
  verification timestamps) is intended and accepted.
- Confirm that re-verification that the affected users actually need.
- Coordinate with all stakeholders before the downgrade.
- Do not downgrade in a production or shared environment without explicit,
  documented operator approval.

A downgrade is not a rollback of the application code; it only changes the
database schema. Recreating the lost state requires a forward migration or a
manual re-creation of the schema and data.

## Configuration

`Settings` reads conventional environment variables such as
`EMAIL_PROVIDER` (`unconfigured` or `fake`), `EMAIL_TIMEOUT_SECONDS`, `EMAIL_MAX_ATTEMPTS`,
`EMAIL_RETRY_BASE_SECONDS`, `EMAIL_RETRY_MAX_SECONDS`,
`EMAIL_WORKER_BATCH_SIZE`, and `EMAIL_WORKER_LEASE_SECONDS`. No provider
credentials or `.env` values are included in this change. Provider-specific
secret names and storage must be chosen with the provider integration.
`EMAIL_VERIFICATION_BASE_URL` selects the frontend origin for verification
links and must use HTTPS in production. `EMAIL_VERIFICATION_TOKEN_MINUTES`,
`EMAIL_VERIFICATION_RATE_LIMIT_ATTEMPTS`, and
`EMAIL_VERIFICATION_RATE_LIMIT_WINDOW_SECONDS` bound link lifetime and resend
frequency. Resend throttles are process-local like the existing login limiter;
multi-worker deployments need shared rate-limit storage. The in-process store is
bounded and fails closed for new keys when full.

Pending/retryable verification messages are marked `cancelled` when their token
is superseded or successfully consumed. Already-sending or already-delivered
messages cannot be recalled; their tokens are nevertheless invalidated.
