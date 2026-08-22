# Dayflow backend architecture

Dayflow uses Odoo 17 as its business system of record. The current foundation
contains one custom addon, `dayflow_hr`, and depends on Odoo's `base`, `hr`,
`hr_attendance`, and `hr_holidays` addons.

## Runtime

The development stack consists of:

- Odoo 17, with the repository's `backend/addons` directory mounted at
  `/mnt/extra-addons`.
- PostgreSQL 15, using a named Docker volume for database data.
- A named Odoo volume for filestore and runtime data.

No duplicate attendance or leave model, payroll, frontend, or AI module is
part of this foundation.

## Identity model

`res.users` is the authentication identity. Password validation, password
hashing, login throttling hooks, and sessions remain owned by Odoo. Dayflow
does not have a second credential store or JWT issuer.

An employee is linked to a user through the native `hr.employee.user_id`
relationship. Odoo exposes the current-company employee as
`res.users.employee_id`.

Dayflow adds a unique `hr.employee.dayflow_employee_id` for stable integration
references. It is surfaced read-only on the linked user's own profile. The
`res.users.dayflow_role` field remains a non-stored, read-only value derived
from native group membership:

| Dayflow role | Native Odoo group |
| --- | --- |
| Employee | `base.group_user` without `hr.group_hr_user` |
| HR / Admin | `hr.group_hr_user` or its manager group |

The field is included in Odoo's safe self-readable fields so an authenticated
user can determine their own role without receiving elevated user-management
access.

## Authorization boundary

Dayflow reuses the ACLs and record rules loaded by `base` and `hr`:

| Capability | Employee | HR officer | HR manager |
| --- | --- | --- | --- |
| Authenticate with an internal account | Yes | Yes | Yes |
| Read own permitted profile through `res.users` | Yes | Yes | Yes |
| Read public employee directory fields | Yes | Yes | Yes |
| Read private `hr.employee` fields | No | Yes | Yes |
| Create or update employee records | No | Yes | Yes |
| Configure HR | No | No | Yes |

Odoo's global employee multi-company rule remains active for HR users. The
module does not create an additional employee group, ACL, or record rule:
native Odoo already provides the intended split, and additive group rules can
accidentally broaden access if duplicated incorrectly.

A narrow server-side user-profile write path permits employees to update only
their own phone, private address, and image while HR retains all other employee
fields.

## Attendance boundary

`hr.attendance` remains the attendance system of record. Authenticated
employees use explicit methods on their own `res.users` profile to check in,
check out, and retrieve daily or weekly summaries. The methods resolve only the
linked current-company employee and generate transition timestamps on the
server. Native attendance ACLs retain direct employee access as read-only.

Attendance officers and managers use the groups and record rules supplied by
`hr_attendance`. Approved full-day `hr.leave` records populate the attendance
leave-status hook.

## Leave boundary

`hr.leave` and `hr.leave.type` remain the leave systems of record. Dayflow
provides stable Paid, Sick, and Unpaid types and session-authenticated methods
for own request submission and native HR decisions. Native Time Off groups,
record rules, workflow actions, and multi-company limits remain authoritative.
Dayflow adds a stricter no-self-decision rule and does not implement payroll,
notifications, analytics, or a separate approval engine.

System administrators remain a separate Odoo concern. HR users should receive
`hr.group_hr_user` or `hr.group_hr_manager`; they should not receive
`base.group_system` merely to manage employees.
