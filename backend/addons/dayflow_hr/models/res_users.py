from odoo import api, fields, models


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

    @property
    def SELF_READABLE_FIELDS(self):
        """Allow a user to read their derived role on their own profile."""
        return super().SELF_READABLE_FIELDS + ["dayflow_role"]

    @api.depends("groups_id")
    def _compute_dayflow_role(self):
        for user in self:
            if user.has_group("hr.group_hr_user"):
                user.dayflow_role = "hr"
            elif user.has_group("base.group_user"):
                user.dayflow_role = "employee"
            else:
                user.dayflow_role = False
