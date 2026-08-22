from odoo import api, fields, models, _
from odoo.exceptions import AccessError


DAYFLOW_SELF_SERVICE_EMPLOYEE_FIELDS = frozenset(
    {
        "mobile_phone",
        "private_phone",
        "private_street",
        "private_street2",
        "private_city",
        "private_state_id",
        "private_zip",
        "private_country_id",
        "image_1920",
    }
)

DAYFLOW_HR_CONTROLLED_USER_FIELDS = frozenset(
    {
        "name",
        "email",
        "login",
        "groups_id",
        "company_id",
        "company_ids",
        "dayflow_employee_id",
    }
)


class ResUsers(models.Model):
    _inherit = "res.users"

    dayflow_role = fields.Selection(
        selection=[
            ("employee", "Employee"),
            ("hr", "HR / Admin"),
        ],
        compute="_compute_dayflow_role",
        string="Dayflow Role",
        help="Role derived from native Odoo HR group membership.",
    )
    dayflow_employee_id = fields.Char(
        related="employee_id.dayflow_employee_id",
        string="Dayflow Employee ID",
        readonly=True,
        related_sudo=False,
    )

    @property
    def SELF_READABLE_FIELDS(self):
        """Allow a user to read their derived role on their own profile."""
        return super().SELF_READABLE_FIELDS + [
            "dayflow_employee_id",
            "dayflow_role",
        ]

    @api.depends("groups_id")
    def _compute_dayflow_role(self):
        for user in self:
            if user.has_group("hr.group_hr_user"):
                user.dayflow_role = "hr"
            elif user.has_group("base.group_user"):
                user.dayflow_role = "employee"
            else:
                user.dayflow_role = False

    def write(self, vals):
        """Limit employee self-service to Dayflow's explicit profile fields."""
        is_own_profile = self == self.env.user
        is_hr = self.env.user.has_group("hr.group_hr_user")
        if not is_hr and is_own_profile:
            employee_related_fields = {
                name
                for name in vals
                if self._fields[name].related_field
                and self._fields[name].related_field.model_name == "hr.employee"
            }
            forbidden_fields = (
                employee_related_fields - DAYFLOW_SELF_SERVICE_EMPLOYEE_FIELDS
            ) | (set(vals) & DAYFLOW_HR_CONTROLLED_USER_FIELDS)
            if forbidden_fields:
                raise AccessError(
                    _(
                        "Only phone, address, profile image, and user preferences "
                        "may be changed through employee self-service."
                    )
                )

            employee_values = {
                name: vals[name]
                for name in DAYFLOW_SELF_SERVICE_EMPLOYEE_FIELDS
                if name in vals
            }
            if employee_values:
                employee = self.env["hr.employee"].sudo().search(
                    [
                        *self.env["hr.employee"]._check_company_domain(
                            self.env.company
                        ),
                        ("user_id", "=", self.id),
                    ],
                    limit=1,
                )
                if not employee:
                    raise AccessError(_("No employee profile is linked to this user."))
                employee.write(employee_values)
                vals = {
                    name: value
                    for name, value in vals.items()
                    if name not in employee_values or name == "image_1920"
                }
                if not vals:
                    return True

        return super().write(vals)
