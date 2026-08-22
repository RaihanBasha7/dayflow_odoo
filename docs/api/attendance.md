# Attendance integration

Dayflow uses Odoo 17's native `hr.attendance` records. The addon depends on
`hr_attendance`; it does not create a second attendance table or authentication
mechanism.

## Employee RPC contract

Call these methods on the authenticated user's own `res.users` ID through the
normal Odoo session-authenticated model RPC interface:

| Method | Result |
| --- | --- |
| `dayflow_attendance_check_in()` | Creates an open attendance with a server-generated check-in time. |
| `dayflow_attendance_check_out()` | Closes the authenticated employee's open attendance using a server-generated time. |
| `dayflow_attendance_today()` | Returns the current local day's summary. |
| `dayflow_attendance_daily(date_from, date_to)` | Returns inclusive daily summaries; omitted dates default to today. |
| `dayflow_attendance_week(week_start)` | Returns the Monday-Sunday week containing the supplied date, or the current week. |

Daily results contain `date`, `status`, `status_label`, `worked_hours`,
`expected_hours`, `is_checked_in`, and native attendance `records`. Weekly
results contain `week_start`, `week_end`, aggregate hours, and seven daily
results. Date arguments use `YYYY-MM-DD`; ranges are limited to 367 days.

Check-in rejects an existing open attendance. Check-out rejects a missing open
attendance. Neither method accepts an employee ID or timestamp, and both verify
that their `res.users` record is the authenticated user.

## Status rules

- `present` / **Present**: an open attendance exists, or completed work exceeds
  half of that day's expected calendar hours.
- `half_day` / **Half-day**: completed positive work is at most half of the
  expected calendar hours.
- `absent` / **Absent**: no worked time and no known leave state exist.
- `leave` / **Leave**: reserved through the
  `_dayflow_attendance_leave_dates()` extension hook.

This branch intentionally does not install or implement leave requests. The
future leave integration must override the hook using approved native leave
records before `leave` is emitted.

## Permissions

Employees retain native read-only access to their own `hr.attendance` records.
The Dayflow transition methods use tightly scoped server-side elevation only
after resolving the authenticated user's linked employee. Employees cannot
create arbitrary attendance rows, edit timestamps, or access another employee.

HR attendance management uses Odoo's native
`hr_attendance.group_hr_attendance_officer` and
`hr_attendance.group_hr_attendance_manager` permissions and record rules. HR
membership alone does not silently grant attendance-administrator access.
