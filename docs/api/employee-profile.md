# Employee profile integration

Odoo's `hr.employee` is the employee system of record. Authentication remains
on `res.users`, linked through `hr.employee.user_id`; no duplicate profile
model or custom authentication endpoint is used.

## Employee self-service contract

After Odoo session authentication, read the current `res.users` record through
native model RPC. The profile fields are:

| Purpose | Odoo field |
| --- | --- |
| Employee ID | `dayflow_employee_id` |
| Name | `name` |
| Work and private email | `work_email`, `private_email` |
| Work, mobile, and private phone | `work_phone`, `mobile_phone`, `private_phone` |
| Address | `private_street`, `private_street2`, `private_city`, `private_state_id`, `private_zip`, `private_country_id` |
| Job and department | `job_title`, `department_id` |
| Profile image | `image_1920` |
| Personal details | `birthday`, `gender`, `marital`, `employee_country_id`, `emergency_contact`, `emergency_phone` |
| Authorization display | `dayflow_role` |

Employees may write only `mobile_phone`, `private_phone`, the listed private
address fields, `image_1920`, and normal Odoo preference fields on their own
`res.users` record. The related `hr.employee` remains the stored source.

Name, email, employee ID, job, department, manager, HR membership, and all
other private HR fields are HR-controlled. Employees cannot use this contract
for another user or bypass it by writing `hr.employee` directly.

## HR contract

Users in `hr.group_hr_user` manage `hr.employee` through native Odoo RPC and
native multi-company rules. `dayflow_employee_id` is generated as `DF-NNNNNN`
for new records, cannot be cleared, and has a database uniqueness constraint.
No custom controller or JWT is introduced.
