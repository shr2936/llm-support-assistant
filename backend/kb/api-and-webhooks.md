# API and webhooks

## API keys
API access is included in the Studio plan. Create keys under Settings > Developers. A key is shown once at creation; if it is lost, revoke it and create a new one.

## Rate limits
The API allows 120 requests per minute per account. Requests over the limit receive status 429 with a Retry-After header giving the number of seconds to wait.

## Webhooks
Webhooks notify your server when a booking is created, moved or cancelled. Each delivery is signed with an HMAC-SHA256 signature in the X-Harbourlight-Signature header; verify it against the raw request body.

## Webhook retries
A delivery that does not get a 2xx response within 10 seconds is retried with increasing delays for up to 24 hours. An endpoint that fails for three days in a row is disabled and the owner is emailed. Deliveries can arrive more than once, so handlers should use the event ID to ignore repeats.
