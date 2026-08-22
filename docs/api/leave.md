# Leave integration

Dayflow uses Odoo 17 Time Off (`hr.leave`) as the system of record and depends
on the native `hr_holidays` addon. No duplicate request table, controller, or
authentication mechanism is introduced.

## Leave types

Three stable, allocation-free, full-day `hr.leave.type` records are installed
through XML data:

| Dayflow code | Native type | Validation |
| --- | --- | --- |
| `paid` | Paid | Time Off officer |
| `sick` | Sick | Time Off officer |
| `unpaid` | Unpaid, with native `unpaid` enabled | Time Off officer |

The records have fixed XML IDs and `noupdate="1"`, so module upgrades do not
create duplicates.

## Status mapping

| Dayflow status | Native `hr.leave.state` |
| --- | --- |
| Pending | `draft`, `confirm`, `validate1` |
| Approved | `validate` |
| Rejected | `refuse` |

## Employee RPC contract

Call these methods on the authenticated user's own `res.users` ID using the
normal Odoo session:

| Method | Purpose |
| --- | --- |
| `dayflow_leave_types()` | List Paid, Sick, and Unpaid choices. |
| `dayflow_leave_submit(type, start, end, remarks)` | Submit a request for the linked employee. |
| `dayflow_leave_list()` | List the employee's Dayflow requests. |
| `dayflow_leave_get(leave_id)` | Read one own request and mapped status. |

Dates use `YYYY-MM-DD`. The employee ID and initial pending state are resolved
server-side; callers cannot supply another employee or a decision state.

## HR RPC contract

The following require native Time Off Officer access. HR comments additionally
require the native Time Off Administrator group because they use Odoo's
manager-protected `report_note` field.

| Method | Purpose |
| --- | --- |
| `dayflow_leave_hr_pending()` | List pending Dayflow requests. |
| `dayflow_leave_hr_list(status)` | List request history, optionally filtered by mapped status. |
| `dayflow_leave_hr_approve(leave_id)` | Run native approval on a pending request. |
| `dayflow_leave_hr_reject(leave_id)` | Run native refusal on a pending request. |
| `dayflow_leave_hr_comment(leave_id, comment)` | Update the native HR comment. |

Native ACLs and multi-company rules remain active. Dayflow also rejects direct
decision-state writes and prevents every user, including Time Off officers and
administrators, from approving or rejecting their own Dayflow request.

## Attendance integration

Approved full-day native leave records extend
`_dayflow_attendance_leave_dates()`. Daily and weekly attendance therefore emit
`leave` only for dates covered by `validate` requests. Pending and refused
requests do not affect attendance status.
