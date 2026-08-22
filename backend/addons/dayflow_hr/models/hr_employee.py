from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    dayflow_employee_id = fields.Char(
        string="Dayflow Employee ID",
        copy=False,
        groups="hr.group_hr_user",
        index=True,
        tracking=True,
        help="Stable employee identifier used by Dayflow integrations.",
    )

    _sql_constraints = [
        (
            "dayflow_employee_id_uniq",
            "unique (dayflow_employee_id)",
            "The Dayflow Employee ID must be unique.",
        ),
    ]

    def init(self):
        """Backfill identifiers for employees that predate this extension."""
        self.env.cr.execute(
            """
            UPDATE hr_employee
               SET dayflow_employee_id = 'DF-' || LPAD(id::text, 6, '0')
             WHERE dayflow_employee_id IS NULL OR dayflow_employee_id = ''
            """
        )

    @api.model_create_multi
    def create(self, vals_list):
        employees = super().create(vals_list)
        for employee in employees:
            if not employee.dayflow_employee_id:
                employee.dayflow_employee_id = f"DF-{employee.id:06d}"
        return employees

    def write(self, vals):
        if "dayflow_employee_id" in vals and not vals["dayflow_employee_id"]:
            raise ValidationError(_("A Dayflow Employee ID is required."))
        return super().write(vals)
