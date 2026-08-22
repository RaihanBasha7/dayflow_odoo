# Dayflow backend architecture

Dayflow uses Odoo 17 as its business system of record. The current foundation
contains one custom addon, `dayflow_hr`, and deliberately depends only on
Odoo's `base` and `hr` addons.

## Runtime

The development stack consists of:

- Odoo 17, with the repository's `backend/addons` directory mounted at
  `/mnt/extra-addons`.
- PostgreSQL 15, using a named Docker volume for database data.
- A named Odoo volume for filestore and runtime data.

No attendance, time-off, payroll, frontend, or AI modules are part of this
foundation.

## Identity model

`res.users` is the authentication identity. Password validation, password
hashing, login throttling hooks, and sessions remain owned by Odoo. Dayflow
does not have a second credential store or JWT issuer.

An employee is linked to a user through the native `hr.employee.user_id`
relationship. Odoo exposes the current-company employee as
`res.users.employee_id`.

The only Dayflow field is `res.users.dayflow_role`, a non-stored, read-only
value derived from native group membership:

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

System administrators remain a separate Odoo concern. HR users should receive
`hr.group_hr_user` or `hr.group_hr_manager`; they should not receive
`base.group_system` merely to manage employees.
