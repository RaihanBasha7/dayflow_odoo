from datetime import datetime, time, timedelta

import pytz

from odoo import fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.float_utils import float_round


DAYFLOW_ATTENDANCE_STATUS_LABELS = {
    "present": "Present",
    "absent": "Absent",
    "half_day": "Half-day",
    "leave": "Leave",
}


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    def _dayflow_attendance_leave_dates(self, date_from, date_to):
        """Extension hook for a future leave module; no leave workflow lives here."""
        self.ensure_one()
        return set()


class ResUsers(models.Model):
    _inherit = "res.users"

    def _dayflow_attendance_employee(self):
        self.ensure_one()
        if self != self.env.user or not self.env.user.has_group("base.group_user"):
            raise AccessError(_("Attendance self-service is limited to your own user."))

        employee = self.sudo().with_company(self.env.company).employee_id
        if not employee:
            raise UserError(_("No employee profile is linked to this user."))
        return employee

    @staticmethod
    def _dayflow_attendance_date(value, field_label):
        try:
            parsed = fields.Date.to_date(value)
        except (TypeError, ValueError):
            parsed = False
        if not parsed:
            raise ValidationError(_("%(field)s must be a valid date.", field=field_label))
        return parsed

    @staticmethod
    def _dayflow_attendance_bounds(employee, day):
        timezone = pytz.timezone(employee._get_tz())
        start_local = timezone.localize(datetime.combine(day, time.min))
        end_local = timezone.localize(datetime.combine(day + timedelta(days=1), time.min))
        start_utc = start_local.astimezone(pytz.utc).replace(tzinfo=None)
        end_utc = end_local.astimezone(pytz.utc).replace(tzinfo=None)
        return start_local, end_local, start_utc, end_utc

    @staticmethod
    def _dayflow_attendance_payload(attendance):
        return {
            "id": attendance.id,
            "check_in": fields.Datetime.to_string(attendance.check_in),
            "check_out": (
                fields.Datetime.to_string(attendance.check_out)
                if attendance.check_out
                else False
            ),
            "worked_hours": float_round(attendance.worked_hours, 2),
        }

    def dayflow_attendance_check_in(self):
        employee = self._dayflow_attendance_employee()
        attendance_model = self.env["hr.attendance"].sudo()
        open_attendance = attendance_model.search(
            [("employee_id", "=", employee.id), ("check_out", "=", False)],
            limit=1,
        )
        if open_attendance:
            raise UserError(_("You are already checked in."))

        attendance = attendance_model.create(
            {
                "employee_id": employee.id,
                "check_in": fields.Datetime.now(),
                "in_mode": "systray",
            }
        )
        return {
            **self._dayflow_attendance_payload(attendance),
            "state": "checked_in",
        }

    def dayflow_attendance_check_out(self):
        employee = self._dayflow_attendance_employee()
        attendance = self.env["hr.attendance"].sudo().search(
            [("employee_id", "=", employee.id), ("check_out", "=", False)],
            order="check_in desc",
            limit=1,
        )
        if not attendance:
            raise UserError(_("You cannot check out without an open check-in."))

        attendance.write(
            {
                "check_out": fields.Datetime.now(),
                "out_mode": "systray",
            }
        )
        return {
            **self._dayflow_attendance_payload(attendance),
            "state": "checked_out",
        }

    def _dayflow_attendance_daily_values(self, employee, date_from, date_to):
        if date_to < date_from:
            raise ValidationError(_("The end date cannot be before the start date."))
        if (date_to - date_from).days > 366:
            raise ValidationError(_("Attendance queries are limited to 367 days."))

        first_bounds = self._dayflow_attendance_bounds(employee, date_from)
        last_bounds = self._dayflow_attendance_bounds(employee, date_to)
        range_start = first_bounds[2]
        range_end = last_bounds[3]
        now = fields.Datetime.now()
        attendances = self.env["hr.attendance"].sudo().search(
            [
                ("employee_id", "=", employee.id),
                ("check_in", "<", range_end),
                "|",
                ("check_out", "=", False),
                ("check_out", ">", range_start),
            ],
            order="check_in asc",
        )
        leave_dates = employee._dayflow_attendance_leave_dates(date_from, date_to)

        results = []
        day = date_from
        while day <= date_to:
            start_local, end_local, start_utc, end_utc = (
                self._dayflow_attendance_bounds(employee, day)
            )
            day_attendances = attendances.filtered(
                lambda attendance: attendance.check_in < end_utc
                and (not attendance.check_out or attendance.check_out > start_utc)
            )
            records = []
            worked_hours = 0.0
            for attendance in day_attendances:
                if attendance.check_out:
                    duration = attendance._get_worked_hours_in_range(
                        start_utc, end_utc
                    )
                else:
                    duration_end = min(now, end_utc)
                    duration_start = max(attendance.check_in, start_utc)
                    duration = max(
                        0.0,
                        (duration_end - duration_start).total_seconds() / 3600.0,
                    )
                worked_hours += duration
                payload = self._dayflow_attendance_payload(attendance)
                payload["worked_hours"] = float_round(duration, 2)
                records.append(payload)

            expected_intervals = employee._employee_attendance_intervals(
                start_local, end_local
            )
            expected_hours = sum(
                (stop - start).total_seconds() / 3600.0
                for start, stop, _records in expected_intervals
            )
            is_checked_in = any(not attendance.check_out for attendance in day_attendances)
            if day in leave_dates:
                status = "leave"
            elif worked_hours <= 0:
                status = "absent"
            elif (
                not is_checked_in
                and expected_hours > 0
                and worked_hours <= expected_hours / 2.0
            ):
                status = "half_day"
            else:
                status = "present"

            results.append(
                {
                    "date": fields.Date.to_string(day),
                    "status": status,
                    "status_label": DAYFLOW_ATTENDANCE_STATUS_LABELS[status],
                    "worked_hours": float_round(worked_hours, 2),
                    "expected_hours": float_round(expected_hours, 2),
                    "is_checked_in": is_checked_in,
                    "records": records,
                }
            )
            day += timedelta(days=1)
        return results

    def dayflow_attendance_daily(self, date_from=None, date_to=None):
        employee = self._dayflow_attendance_employee()
        timezone = pytz.timezone(employee._get_tz())
        today = pytz.utc.localize(fields.Datetime.now()).astimezone(timezone).date()
        start = (
            self._dayflow_attendance_date(date_from, _("Start date"))
            if date_from
            else today
        )
        end = (
            self._dayflow_attendance_date(date_to, _("End date"))
            if date_to
            else start
        )
        return self._dayflow_attendance_daily_values(employee, start, end)

    def dayflow_attendance_today(self):
        return self.dayflow_attendance_daily()[0]

    def dayflow_attendance_week(self, week_start=None):
        employee = self._dayflow_attendance_employee()
        timezone = pytz.timezone(employee._get_tz())
        today = pytz.utc.localize(fields.Datetime.now()).astimezone(timezone).date()
        requested = (
            self._dayflow_attendance_date(week_start, _("Week start"))
            if week_start
            else today
        )
        start = requested - timedelta(days=requested.weekday())
        end = start + timedelta(days=6)
        days = self._dayflow_attendance_daily_values(employee, start, end)
        return {
            "week_start": fields.Date.to_string(start),
            "week_end": fields.Date.to_string(end),
            "worked_hours": float_round(
                sum(day["worked_hours"] for day in days), 2
            ),
            "expected_hours": float_round(
                sum(day["expected_hours"] for day in days), 2
            ),
            "days": days,
        }
