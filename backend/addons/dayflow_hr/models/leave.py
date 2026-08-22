from datetime import timedelta

from odoo import fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError


DAYFLOW_LEAVE_TYPE_XMLIDS = {
    "paid": "dayflow_hr.dayflow_leave_type_paid",
    "sick": "dayflow_hr.dayflow_leave_type_sick",
    "unpaid": "dayflow_hr.dayflow_leave_type_unpaid",
}

DAYFLOW_LEAVE_STATUS_MAP = {
    "draft": ("pending", "Pending"),
    "confirm": ("pending", "Pending"),
    "validate1": ("pending", "Pending"),
    "validate": ("approved", "Approved"),
    "refuse": ("rejected", "Rejected"),
}

DAYFLOW_LEAVE_DECISION_STATES = frozenset({"validate", "validate1", "refuse"})


class HrLeave(models.Model):
    _inherit = "hr.leave"

    def _dayflow_leave_type_ids(self):
        return {
            self.env.ref(xmlid).id
            for xmlid in DAYFLOW_LEAVE_TYPE_XMLIDS.values()
        }

    def _dayflow_check_no_self_decision(self):
        own_requests = self.filtered(
            lambda leave: leave.holiday_status_id.id
            in leave._dayflow_leave_type_ids()
            and leave.employee_id.user_id == self.env.user
        )
        if own_requests:
            raise AccessError(_("You cannot approve or reject your own leave request."))

    def write(self, values):
        if (
            values.get("state") in DAYFLOW_LEAVE_DECISION_STATES
            and not self.env.context.get("dayflow_leave_transition")
            and any(
                leave.holiday_status_id.id in leave._dayflow_leave_type_ids()
                for leave in self
            )
        ):
            raise AccessError(
                _("Use the approved leave workflow actions to change a decision.")
            )
        return super().write(values)

    def action_approve(self, check_state=True):
        self._dayflow_check_no_self_decision()
        return super(HrLeave, self.with_context(dayflow_leave_transition=True)).action_approve(
            check_state=check_state
        )

    def action_validate(self):
        self._dayflow_check_no_self_decision()
        return super(HrLeave, self.with_context(dayflow_leave_transition=True)).action_validate()

    def action_refuse(self):
        self._dayflow_check_no_self_decision()
        return super(HrLeave, self.with_context(dayflow_leave_transition=True)).action_refuse()


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    def _dayflow_attendance_leave_dates(self, date_from, date_to):
        self.ensure_one()
        leave_dates = super()._dayflow_attendance_leave_dates(date_from, date_to)
        approved_leaves = self.env["hr.leave"].sudo().search(
            [
                ("employee_id", "=", self.id),
                ("state", "=", "validate"),
                ("holiday_status_id.request_unit", "=", "day"),
                ("request_date_from", "<=", date_to),
                ("request_date_to", ">=", date_from),
            ]
        )
        for leave in approved_leaves:
            day = max(date_from, leave.request_date_from)
            end = min(date_to, leave.request_date_to)
            while day <= end:
                leave_dates.add(day)
                day += timedelta(days=1)
        return leave_dates


class ResUsers(models.Model):
    _inherit = "res.users"

    def _dayflow_leave_employee(self):
        self.ensure_one()
        if self != self.env.user or not self.env.user.has_group("base.group_user"):
            raise AccessError(_("Leave self-service is limited to your own user."))
        employee = self.sudo().with_company(self.env.company).employee_id
        if not employee:
            raise UserError(_("No employee profile is linked to this user."))
        return employee

    @staticmethod
    def _dayflow_leave_date(value, field_label):
        try:
            parsed = fields.Date.to_date(value)
        except (TypeError, ValueError):
            parsed = False
        if not parsed:
            raise ValidationError(_("%(field)s is required and must be a valid date.", field=field_label))
        return parsed

    def _dayflow_leave_types(self):
        return {
            code: self.env.ref(xmlid)
            for code, xmlid in DAYFLOW_LEAVE_TYPE_XMLIDS.items()
        }

    def _dayflow_leave_payload(self, leave, include_employee=False, include_comment=False):
        type_codes = {
            leave_type.id: code
            for code, leave_type in self._dayflow_leave_types().items()
        }
        status, status_label = DAYFLOW_LEAVE_STATUS_MAP.get(
            leave.state, ("pending", "Pending")
        )
        payload = {
            "id": leave.id,
            "leave_type": type_codes.get(leave.holiday_status_id.id),
            "leave_type_label": leave.holiday_status_id.name,
            "start_date": fields.Date.to_string(leave.request_date_from),
            "end_date": fields.Date.to_string(leave.request_date_to),
            "remarks": leave.notes or False,
            "status": status,
            "status_label": status_label,
            "native_state": leave.state,
            "number_of_days": leave.number_of_days,
        }
        if include_employee:
            payload.update(
                {
                    "employee_id": leave.employee_id.id,
                    "employee_name": leave.employee_id.name,
                }
            )
        if include_comment:
            payload["hr_comment"] = leave.report_note or False
        return payload

    def _dayflow_leave_own_record(self, leave_id):
        employee = self._dayflow_leave_employee()
        leave = self.env["hr.leave"].sudo().browse(leave_id).exists()
        if (
            not leave
            or len(leave) != 1
            or leave.employee_id != employee
            or leave.holiday_status_id.id
            not in {leave_type.id for leave_type in self._dayflow_leave_types().values()}
        ):
            raise AccessError(_("You can access only your own Dayflow leave requests."))
        return leave

    def dayflow_leave_types(self):
        self._dayflow_leave_employee()
        return [
            {"code": code, "name": leave_type.name}
            for code, leave_type in self._dayflow_leave_types().items()
        ]

    def dayflow_leave_submit(self, leave_type, start_date, end_date, remarks=None):
        employee = self._dayflow_leave_employee()
        leave_types = self._dayflow_leave_types()
        if leave_type not in leave_types:
            raise ValidationError(_("Unsupported Dayflow leave type."))
        start = self._dayflow_leave_date(start_date, _("Start date"))
        end = self._dayflow_leave_date(end_date, _("End date"))
        if end < start:
            raise ValidationError(_("The end date cannot be before the start date."))

        leave = self.env["hr.leave"].create(
            {
                "employee_id": employee.id,
                "holiday_status_id": leave_types[leave_type].id,
                "holiday_type": "employee",
                "request_date_from": start,
                "request_date_to": end,
                "notes": remarks or False,
            }
        )
        return self._dayflow_leave_payload(leave)

    def dayflow_leave_list(self):
        employee = self._dayflow_leave_employee()
        type_ids = [leave_type.id for leave_type in self._dayflow_leave_types().values()]
        leaves = self.env["hr.leave"].sudo().search(
            [
                ("employee_id", "=", employee.id),
                ("holiday_status_id", "in", type_ids),
            ],
            order="request_date_from desc, id desc",
        )
        return [self._dayflow_leave_payload(leave) for leave in leaves]

    def dayflow_leave_get(self, leave_id):
        return self._dayflow_leave_payload(self._dayflow_leave_own_record(leave_id))

    def _dayflow_leave_require_hr(self, manager=False):
        self._dayflow_leave_employee()
        group = (
            "hr_holidays.group_hr_holidays_manager"
            if manager
            else "hr_holidays.group_hr_holidays_user"
        )
        if not self.env.user.has_group(group):
            raise AccessError(_("Native Time Off authorization is required."))

    def _dayflow_leave_hr_record(self, leave_id):
        self._dayflow_leave_require_hr()
        leave = self.env["hr.leave"].browse(leave_id).exists()
        if not leave or len(leave) != 1:
            raise AccessError(_("The leave request is unavailable."))
        leave.check_access_rights("read")
        leave.check_access_rule("read")
        if leave.holiday_status_id.id not in {
            leave_type.id for leave_type in self._dayflow_leave_types().values()
        }:
            raise AccessError(_("The leave request is not a Dayflow request."))
        return leave

    def dayflow_leave_hr_list(self, status=None):
        self._dayflow_leave_require_hr()
        if status and status not in {"pending", "approved", "rejected"}:
            raise ValidationError(_("Unsupported Dayflow leave status."))
        native_states = {
            "pending": ["draft", "confirm", "validate1"],
            "approved": ["validate"],
            "rejected": ["refuse"],
        }
        domain = [
            (
                "holiday_status_id",
                "in",
                [leave_type.id for leave_type in self._dayflow_leave_types().values()],
            )
        ]
        if status:
            domain.append(("state", "in", native_states[status]))
        leaves = self.env["hr.leave"].search(
            domain, order="request_date_from desc, id desc"
        )
        include_comment = self.env.user.has_group(
            "hr_holidays.group_hr_holidays_manager"
        )
        return [
            self._dayflow_leave_payload(
                leave, include_employee=True, include_comment=include_comment
            )
            for leave in leaves
        ]

    def dayflow_leave_hr_pending(self):
        return self.dayflow_leave_hr_list("pending")

    def dayflow_leave_hr_approve(self, leave_id):
        leave = self._dayflow_leave_hr_record(leave_id)
        if leave.employee_id.user_id == self.env.user:
            raise AccessError(_("You cannot approve your own leave request."))
        if leave.state not in {"confirm", "validate1"}:
            raise UserError(_("Only a pending leave request can be approved."))
        leave.action_approve()
        return self._dayflow_leave_payload(leave, include_employee=True)

    def dayflow_leave_hr_reject(self, leave_id):
        leave = self._dayflow_leave_hr_record(leave_id)
        if leave.employee_id.user_id == self.env.user:
            raise AccessError(_("You cannot reject your own leave request."))
        if leave.state not in {"confirm", "validate1"}:
            raise UserError(_("Only a pending leave request can be rejected."))
        leave.action_refuse()
        return self._dayflow_leave_payload(leave, include_employee=True)

    def dayflow_leave_hr_comment(self, leave_id, comment):
        self._dayflow_leave_require_hr(manager=True)
        leave = self._dayflow_leave_hr_record(leave_id)
        leave.write({"report_note": comment or False})
        return self._dayflow_leave_payload(
            leave, include_employee=True, include_comment=True
        )
