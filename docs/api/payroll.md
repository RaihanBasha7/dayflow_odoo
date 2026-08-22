# Payroll and salary integration

The official `odoo:17.0` image used by Dayflow does not contain the
Enterprise `hr_payroll` addon. It does contain the installable Community
`hr_contract` addon. Dayflow therefore uses native `hr.contract` records as
the salary system of record and does not implement payslips, calculations,
taxes, deductions, bonuses, or a duplicate payroll engine.

## Salary contract

The employee response exposes this fixed allowlist from the current native
contract:

| Response field | Native source |
| --- | --- |
| `contract_id`, `contract_reference` | `hr.contract.id`, `name` |
| `base_salary` | `hr.contract.wage` |
| `currency` | `hr.contract.currency_id` |
| `pay_frequency` | Fixed `monthly`, matching native wage semantics |
| `effective_from`, `effective_to` | `date_start`, `date_end` |
| `native_state` | `state` |
| `salary_structure` | `structure_type_id` |
| `job` | `job_id` |

When the employee has no current contract, the response still identifies the
employee and returns `contract: false`.

## Authenticated RPC contract

Call the methods on the authenticated user's own `res.users` ID through the
normal Odoo session.

| Method | Authorization | Purpose |
| --- | --- | --- |
| `dayflow_payroll_summary()` | Internal employee | Read the caller's own current salary contract. |
| `dayflow_payroll_hr_list()` | HR Officer + Contract Administrator | List accessible employee contracts and salary summaries. |
| `dayflow_payroll_hr_get(contract_id)` | HR Officer + Contract Administrator | Read one accessible contract. |
| `dayflow_payroll_hr_update(contract_id, values)` | HR Officer + Contract Administrator | Update an allowed subset of native contract fields. |

HR update keys are `base_salary`, `effective_from`, `effective_to`, `job_id`,
and `salary_structure_id`. Pay frequency is not editable because Community
Odoo 17 defines `hr.contract.wage` as monthly gross wage and provides no native
frequency field.

## Security boundaries

Employees receive no direct `hr.contract` ACL. The own-summary RPC validates
that its record is the authenticated user, resolves that user's linked
employee server-side, uses elevated access only for that one contract, and
serializes only the documented fields. It cannot accept an employee or
contract owner from the caller.

HR methods require both Odoo's native `hr.group_hr_user` (HR Officer) and
`hr_contract.group_hr_contract_manager` (Contract Administrator). Requiring
both matches the employee/job fields returned and the contract fields being
managed. Native ACL, record-rule, multi-company, and field checks remain
active. The update RPC rejects `employee_id`, `company_id`, and `user_id` as
well as every field outside its allowlist. Native Odoo administrative screens
remain governed by native Contract permissions.

## Community limitation

This integration is salary visibility and controlled contract maintenance,
not payroll processing. Payslip APIs can be added only in an environment where
`hr_payroll` is legitimately available, installed, and separately secured.
