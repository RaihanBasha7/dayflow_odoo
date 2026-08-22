from numbers import Real

from odoo import fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError


DAYFLOW_PAYROLL_MANAGER_GROUP = "hr_contract.group_hr_contract_manager"
DAYFLOW_PAYROLL_UPDATE_FIELDS = frozenset(
    {
        "base_salary",
        "effective_from",
        "effective_to",
        "job_id",
        "salary_structure_id",
    }
)
DAYFLOW_PAYROLL_OWNERSHIP_FIELDS = frozenset(
    {"employee_id", "company_id", "user_id"}
)


class ResUsers(models.Model):
    _inherit = "res.users"

    def _dayflow_payroll_require_self(self):
        self.ensure_one()
        if self != self.env.user or not self.env.user.has_group("base.group_user"):
            raise AccessError(_("Payroll access is limited to your own authenticated user."))

    def _dayflow_payroll_employee(self):
        self._dayflow_payroll_require_self()
        employee = self.sudo().with_company(self.env.company).employee_id
        if not employee:
            raise UserError(_("No employee profile is linked to this user."))
        return employee

    def _dayflow_payroll_require_manager(self):
        self._dayflow_payroll_require_self()
        if not (
            self.env.user.has_group("hr.group_hr_user")
            and self.env.user.has_group(DAYFLOW_PAYROLL_MANAGER_GROUP)
        ):
            raise AccessError(
                _(
                    "Native HR Officer and Contract Administrator authorization "
                    "is required."
                )
            )

    @staticmethod
    def _dayflow_payroll_payload(contract, include_employee=False):
        currency = contract.currency_id
        structure = contract.structure_type_id
        job = contract.job_id
        payload = {
            "contract_id": contract.id,
            "contract_reference": contract.name,
            "base_salary": contract.wage,
            "currency": {
                "id": currency.id,
                "code": currency.name,
                "symbol": currency.symbol,
            },
            # Community hr.contract defines wage as the monthly gross wage.
            "pay_frequency": "monthly",
            "pay_frequency_label": _("Monthly"),
            "effective_from": fields.Date.to_string(contract.date_start),
            "effective_to": (
                fields.Date.to_string(contract.date_end) if contract.date_end else False
            ),
            "native_state": contract.state,
            "salary_structure": (
                {"id": structure.id, "name": structure.name} if structure else False
            ),
            "job": {"id": job.id, "name": job.name} if job else False,
        }
        if include_employee:
            payload["employee"] = {
                "id": contract.employee_id.id,
                "name": contract.employee_id.name,
                "dayflow_employee_id": contract.employee_id.dayflow_employee_id,
            }
        return payload

    @staticmethod
    def _dayflow_payroll_empty_payload(employee):
        return {
            "employee": {
                "id": employee.id,
                "name": employee.name,
                "dayflow_employee_id": employee.dayflow_employee_id,
            },
            "contract": False,
        }

    def dayflow_payroll_summary(self):
        """Return only the authenticated employee's current native contract."""
        employee = self._dayflow_payroll_employee()
        contract = employee.sudo().contract_id
        if not contract:
            return self._dayflow_payroll_empty_payload(employee)
        return {
            "employee": {
                "id": employee.id,
                "name": employee.name,
                "dayflow_employee_id": employee.dayflow_employee_id,
            },
            "contract": self._dayflow_payroll_payload(contract),
        }

    def _dayflow_payroll_manager_contract(self, contract_id):
        self._dayflow_payroll_require_manager()
        if not isinstance(contract_id, int) or isinstance(contract_id, bool):
            raise ValidationError(_("A valid contract ID is required."))
        contract = self.env["hr.contract"].browse(contract_id).exists()
        if not contract or len(contract) != 1:
            raise AccessError(_("The contract is unavailable."))
        contract.check_access_rights("read")
        contract.check_access_rule("read")
        return contract

    def dayflow_payroll_hr_list(self):
        self._dayflow_payroll_require_manager()
        contracts = self.env["hr.contract"].search(
            [("employee_id", "!=", False)],
            order="employee_id, date_start desc, id desc",
        )
        return [
            self._dayflow_payroll_payload(contract, include_employee=True)
            for contract in contracts
        ]

    def dayflow_payroll_hr_get(self, contract_id):
        contract = self._dayflow_payroll_manager_contract(contract_id)
        return self._dayflow_payroll_payload(contract, include_employee=True)

    @staticmethod
    def _dayflow_payroll_date(value, label, allow_false=False):
        if allow_false and not value:
            return False
        try:
            parsed = fields.Date.to_date(value)
        except (TypeError, ValueError):
            parsed = False
        if not parsed:
            raise ValidationError(_("%(field)s must be a valid date.", field=label))
        return fields.Date.to_string(parsed)

    def _dayflow_payroll_update_values(self, values):
        if not isinstance(values, dict):
            raise ValidationError(_("Payroll updates must be provided as an object."))
        ownership_fields = set(values) & DAYFLOW_PAYROLL_OWNERSHIP_FIELDS
        if ownership_fields:
            raise AccessError(_("Contract and employee ownership cannot be changed here."))
        unsupported = set(values) - DAYFLOW_PAYROLL_UPDATE_FIELDS
        if unsupported:
            raise ValidationError(_("One or more payroll update fields are unsupported."))

        native_values = {}
        if "base_salary" in values:
            wage = values["base_salary"]
            if (
                not isinstance(wage, Real)
                or isinstance(wage, bool)
                or wage < 0
            ):
                raise ValidationError(_("Base salary must be a non-negative number."))
            native_values["wage"] = float(wage)
        if "effective_from" in values:
            native_values["date_start"] = self._dayflow_payroll_date(
                values["effective_from"], _("Effective from")
            )
        if "effective_to" in values:
            native_values["date_end"] = self._dayflow_payroll_date(
                values["effective_to"], _("Effective to"), allow_false=True
            )
        for rpc_field, native_field in (
            ("job_id", "job_id"),
            ("salary_structure_id", "structure_type_id"),
        ):
            if rpc_field in values:
                record_id = values[rpc_field]
                if record_id is not False and (
                    not isinstance(record_id, int) or isinstance(record_id, bool)
                ):
                    raise ValidationError(_("Record references must use integer IDs."))
                native_values[native_field] = record_id
        return native_values

    def dayflow_payroll_hr_update(self, contract_id, values):
        contract = self._dayflow_payroll_manager_contract(contract_id)
        native_values = self._dayflow_payroll_update_values(values)
        if native_values:
            contract.check_access_rights("write")
            contract.check_access_rule("write")
            contract.write(native_values)
        return self._dayflow_payroll_payload(contract, include_employee=True)
