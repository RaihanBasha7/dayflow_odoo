from datetime import datetime, timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase, new_test_user


@tagged("dayflow_attendance", "post_install", "-at_install")
class TestDayflowAttendance(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.employee_user = new_test_user(
            cls.env,
            login="attendance.employee",
            groups="base.group_user",
            name="Attendance Employee",
            email="attendance.employee@dayflow.test",
        )
        cls.other_user = new_test_user(
            cls.env,
            login="attendance.other",
            groups="base.group_user",
            name="Other Attendance Employee",
            email="attendance.other@dayflow.test",
        )
        cls.hr_user = new_test_user(
            cls.env,
            login="attendance.hr",
            groups="hr.group_hr_user,hr_attendance.group_hr_attendance_manager",
            name="Attendance HR",
            email="attendance.hr@dayflow.test",
        )
        employee_model = cls.env["hr.employee"]
        cls.employee = employee_model.create(
            {
                "name": "Attendance Employee",
                "user_id": cls.employee_user.id,
                "company_id": cls.env.company.id,
                "tz": "UTC",
            }
        )
        cls.other_employee = employee_model.create(
            {
                "name": "Other Attendance Employee",
                "user_id": cls.other_user.id,
                "company_id": cls.env.company.id,
                "tz": "UTC",
            }
        )

    def _create_attendance(self, employee=None, check_in=None, check_out=None):
        employee = employee or self.employee
        check_in = check_in or datetime(2026, 8, 17, 8, 0, 0)
        values = {"employee_id": employee.id, "check_in": check_in}
        if check_out:
            values["check_out"] = check_out
        return self.env["hr.attendance"].create(values)

    def test_employee_check_in_succeeds(self):
        now = datetime(2026, 8, 17, 8, 0, 0)
        with patch.object(fields.Datetime, "now", return_value=now):
            result = self.employee_user.with_user(
                self.employee_user
            ).dayflow_attendance_check_in()

        attendance = self.env["hr.attendance"].browse(result["id"])
        self.assertEqual(result["state"], "checked_in")
        self.assertEqual(attendance.employee_id, self.employee)
        self.assertEqual(attendance.check_in, now)
        self.assertFalse(attendance.check_out)

    def test_employee_check_out_succeeds(self):
        attendance = self._create_attendance(check_in=datetime(2026, 8, 17, 8))
        now = datetime(2026, 8, 17, 17, 0, 0)
        with patch.object(fields.Datetime, "now", return_value=now):
            result = self.employee_user.with_user(
                self.employee_user
            ).dayflow_attendance_check_out()

        self.assertEqual(result["state"], "checked_out")
        self.assertEqual(attendance.check_out, now)

    def test_repeated_check_in_is_rejected(self):
        self._create_attendance()
        with self.assertRaisesRegex(UserError, "already checked in"):
            self.employee_user.with_user(
                self.employee_user
            ).dayflow_attendance_check_in()

    def test_check_out_without_open_attendance_is_rejected(self):
        with self.assertRaisesRegex(UserError, "without an open check-in"):
            self.employee_user.with_user(
                self.employee_user
            ).dayflow_attendance_check_out()

    def test_attendance_belongs_to_authenticated_employee(self):
        result = self.employee_user.with_user(
            self.employee_user
        ).dayflow_attendance_check_in()
        attendance = self.env["hr.attendance"].browse(result["id"])
        self.assertEqual(attendance.employee_id.user_id, self.employee_user)

    def test_employee_cannot_check_in_or_out_for_another_employee(self):
        other_profile = self.other_user.with_user(self.employee_user)
        with self.assertRaises(AccessError):
            other_profile.dayflow_attendance_check_in()
        with self.assertRaises(AccessError):
            other_profile.dayflow_attendance_check_out()

    def test_employee_cannot_modify_another_employee_attendance(self):
        attendance = self._create_attendance(employee=self.other_employee)
        with self.assertRaises(AccessError):
            attendance.with_user(self.employee_user).write(
                {"check_out": datetime(2026, 8, 17, 17)}
            )

    def test_employee_cannot_create_arbitrary_attendance(self):
        with self.assertRaises(AccessError):
            self.env["hr.attendance"].with_user(self.employee_user).create(
                {
                    "employee_id": self.employee.id,
                    "check_in": datetime(2026, 8, 17, 5),
                    "check_out": datetime(2026, 8, 17, 23),
                }
            )

    def test_employee_can_view_own_attendance(self):
        attendance = self._create_attendance(
            check_out=datetime(2026, 8, 17, 10)
        )
        visible = self.env["hr.attendance"].with_user(self.employee_user).search(
            [("id", "=", attendance.id)]
        )
        daily = self.employee_user.with_user(self.employee_user).dayflow_attendance_daily(
            "2026-08-17", "2026-08-17"
        )

        self.assertEqual(visible, attendance)
        self.assertEqual(daily[0]["records"][0]["id"], attendance.id)

    def test_employee_cannot_read_another_employee_attendance(self):
        attendance = self._create_attendance(employee=self.other_employee)
        with self.assertRaises(AccessError):
            attendance.with_user(self.employee_user).read(["check_in", "check_out"])

    def test_hr_user_can_view_and_manage_attendance(self):
        attendance = self._create_attendance(employee=self.other_employee)
        hr_attendance = attendance.with_user(self.hr_user)

        self.assertEqual(hr_attendance.read(["employee_id"])[0]["employee_id"][0], self.other_employee.id)
        hr_attendance.write({"check_out": datetime(2026, 8, 17, 17)})
        self.assertEqual(attendance.check_out, datetime(2026, 8, 17, 17))

    def test_daily_attendance_result_is_correct(self):
        attendance = self._create_attendance(
            check_in=datetime(2026, 8, 17, 8),
            check_out=datetime(2026, 8, 17, 10),
        )
        result = self.employee_user.with_user(
            self.employee_user
        ).dayflow_attendance_daily("2026-08-17", "2026-08-17")[0]

        self.assertEqual(result["date"], "2026-08-17")
        self.assertEqual(result["status"], "half_day")
        self.assertEqual(result["status_label"], "Half-day")
        self.assertEqual(result["worked_hours"], 2.0)
        self.assertGreater(result["expected_hours"], 2.0)
        self.assertEqual(result["records"][0]["id"], attendance.id)

    def test_weekly_attendance_result_is_correct(self):
        self._create_attendance(
            check_in=datetime(2026, 8, 17, 8),
            check_out=datetime(2026, 8, 17, 10),
        )
        self._create_attendance(
            check_in=datetime(2026, 8, 18, 8),
            check_out=datetime(2026, 8, 18, 17),
        )
        result = self.employee_user.with_user(
            self.employee_user
        ).dayflow_attendance_week("2026-08-19")

        self.assertEqual(result["week_start"], "2026-08-17")
        self.assertEqual(result["week_end"], "2026-08-23")
        self.assertEqual(len(result["days"]), 7)
        self.assertEqual(result["days"][0]["status"], "half_day")
        self.assertEqual(result["days"][1]["status"], "present")
        self.assertEqual(result["worked_hours"], 10.0)
