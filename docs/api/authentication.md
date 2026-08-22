# Authentication integration

Dayflow implements no custom login controller. Clients authenticate against
Odoo 17 and use the Odoo session cookie for subsequent native JSON-RPC calls.

## Browser login

Interactive users can sign in at `/web/login`. Odoo validates the credentials
stored on `res.users` and creates the session.

## JSON-RPC login

An Odoo-compatible client can call the native endpoint:

```http
POST /web/session/authenticate
Content-Type: application/json

{
  "jsonrpc": "2.0",
  "params": {
    "db": "dayflow",
    "login": "employee@example.com",
    "password": "user-supplied-password"
  }
}
```

The client must retain Odoo's `session_id` cookie and send it on subsequent
requests. Browser clients should use same-origin deployment where practical,
or an explicitly configured trusted reverse proxy, and include credentials in
requests. Credentials and session identifiers must not be written to logs or
browser storage.

The database name in the example is the development default. Deployments must
use their configured database name.

## Current user and employee

After authentication, clients can use native Odoo model RPC calls on the
current `res.users` record. The safe profile fields for this foundation are:

- `name`
- `employee_id`
- `work_email`
- `dayflow_role`

`employee_id` is Odoo's native current-company relationship. The
`dayflow_role` value is derived from `hr.group_hr_user`; it does not grant
permissions. Every protected operation is still checked by Odoo ACLs and
record rules.

Ordinary employees should use their own `res.users` profile for permitted
personal information and `hr.employee.public` for directory information. They
must not query private `hr.employee` records. HR clients may use
`hr.employee` only when the authenticated user belongs to the appropriate
native HR group.

## Logout

Use Odoo's native web logout/session-destruction behavior. Dayflow does not
issue refresh tokens or maintain a separate token revocation list.

## Error handling

Clients must treat Odoo authentication failures and `AccessError` responses as
authorization failures. They must not retry an HR-only operation with `sudo`,
another account, or client-supplied role data.
