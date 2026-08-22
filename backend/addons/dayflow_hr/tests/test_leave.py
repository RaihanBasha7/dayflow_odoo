from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase, new_test_user


@tagged("dayflow_leave", "post_install", "-at_install")
class TestDayflowLeave(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.employee_user = new_test_user(
            cls.env,
            login="leave.employee",
            groups="base.group_user",
            name="Leave Employee",
            email="leave.employee@dayflow.test",
        )
        cls.other_user = new_test_user(
            cls.env,
            login="leave.other",
            groups="base.group_user",
            name="Other Leave Employee",
            email="leave.other@dayflow.test",
        )
        cls.hr_user = new_test_user(
            cls.env,
            login="leave.hr",
            groups="hr.group_hr_user,hr_holidays.group_hr_holidays_manager",
            name="Leave HR",
            email="leave.hr@dayflow.test",
        )
        employee_model = cls.env["hr.employee"]
        cls.employee = employee_model.create(
            {
                "name": "Leave Employee",
                "user_id": cls.employee_user.id,
                "company_id": cls.env.company.id,
                "tz": "UTC",
            }
        )
        cls.other_employee = employee_model.create(
            {
                "name": "Other Leave Employee",
                "user_id": cls.other_user.id,
                "company_id": cls.env.company.id,
                "tz": "UTC",
            }
        )
        cls.hr_employee = employee_model.create(
            {
                "name": "Leave HR",
                "user_id": cls.hr_user.id,
                "company_id": cls.env.company.id,
                "tz": "UTC",
            }
        )

    def _submit(
        self,
        leave_type="paid",
        start="2026-09-07",
        end="2026-09-07",
        user=None,
        remarks="Dayflow leave request",
    ):
        user = user or self.employee_user
        result = user.with_user(user).dayflow_leave_submit(
            leave_type, start, end, remarks
        )
        return self.env["hr.leave"].browse(result["id"]), result

    def _approve(self, leave):
        return self.hr_user.with_user(self.hr_user).dayflow_leave_hr_approve(
            leave.id
        )

    def _reject(self, leave):
        return self.hr_user.with_user(self.hr_user).dayflow_leave_hr_reject(
            leave.id
        )

    def test_employee_can_submit_leave(self):
        leave, result = self._submit(remarks="Family commitment")

        self.assertEqual(leave.state, "confirm")
        self.assertEqual(leave.notes, "Family commitment")
        self.assertEqual(result["status"], "pending")

    def test_employee_identity_comes_from_authenticated_user(self):
        leave, _result = self._submit()
        self.assertEqual(leave.employee_id, self.employee)
        self.assertEqual(leave.user_id, self.employee_user)

    def test_paid_leave_type_works(self):
        leave, result = self._submit("paid")
        self.assertEqual(
            leave.holiday_status_id,
            self.env.ref("dayflow_hr.dayflow_leave_type_paid"),
        )
        self.assertEqual(result["leave_type"], "paid")

    def test_sick_leave_type_works(self):
        leave, result = self._submit("sick")
        self.assertEqual(
            leave.holiday_status_id,
            self.env.ref("dayflow_hr.dayflow_leave_type_sick"),
        )
        self.assertEqual(result["leave_type"], "sick")

    def test_unpaid_leave_type_works(self):
        leave, result = self._submit("unpaid")
        self.assertEqual(
            leave.holiday_status_id,
            self.env.ref("dayflow_hr.dayflow_leave_type_unpaid"),
        )
        self.assertTrue(leave.holiday_status_id.unpaid)
        self.assertEqual(result["leave_type"], "unpaid")

    def test_required_dates_are_validated(self):
        profile = self.employee_user.with_user(self.employee_user)
        with self.assertRaises(ValidationError):
            profile.dayflow_leave_submit("paid", False, "2026-09-07")
        with self.assertRaises(ValidationError):
            profile.dayflow_leave_submit("paid", "2026-09-07", False)

    def test_invalid_date_range_is_rejected(self):
        with self.assertRaisesRegex(ValidationError, "cannot be before"):
            self.employee_user.with_user(self.employee_user).dayflow_leave_submit(
                "paid", "2026-09-08", "2026-09-07"
            )

    def test_employee_can_list_and_read_own_requests(self):
        leave, _result = self._submit()
        profile = self.employee_user.with_user(self.employee_user)

        listed = profile.dayflow_leave_list()
        detail = profile.dayflow_leave_get(leave.id)

        self.assertEqual(listed[0]["id"], leave.id)
        self.assertEqual(detail["status_label"], "Pending")

    def test_employee_cannot_access_another_employee_leave(self):
        other_leave, _result = self._submit(user=self.other_user)
        profile = self.employee_user.with_user(self.employee_user)

        with self.assertRaises(AccessError):
            profile.dayflow_leave_get(other_leave.id)
        with self.assertRaises(AccessError):
            other_leave.with_user(self.employee_user).read(["notes", "state"])

    def test_employee_cannot_approve_own_leave(self):
        leave, _result = self._submit()
        with self.assertRaises(AccessError):
            leave.with_user(self.employee_user).action_approve()

    def test_employee_cannot_reject_own_leave(self):
        leave, _result = self._submit()
        with self.assertRaises(AccessError):
            leave.with_user(self.employee_user).action_refuse()

    def test_hr_cannot_decide_own_leave(self):
        leave, _result = self._submit(user=self.hr_user)
        hr_profile = self.hr_user.with_user(self.hr_user)

        with self.assertRaises(AccessError):
            hr_profile.dayflow_leave_hr_approve(leave.id)
        with self.assertRaises(AccessError):
            hr_profile.dayflow_leave_hr_reject(leave.id)

    def test_direct_decision_state_write_is_rejected(self):
        leave, _result = self._submit()
        with self.assertRaises(AccessError):
            leave.with_user(self.hr_user).write({"state": "validate"})

    def test_hr_can_view_pending_requests(self):
        leave, _result = self._submit()
        pending = self.hr_user.with_user(self.hr_user).dayflow_leave_hr_pending()

        self.assertIn(leave.id, [request["id"] for request in pending])
        self.assertEqual(pending[0]["status"], "pending")

    def test_hr_can_approve_leave(self):
        leave, _result = self._submit()
        result = self._approve(leave)

        self.assertEqual(leave.state, "validate")
        self.assertEqual(result["status"], "approved")

    def test_hr_can_reject_leave(self):
        leave, _result = self._submit()
        result = self._reject(leave)

        self.assertEqual(leave.state, "refuse")
        self.assertEqual(result["status"], "rejected")

    def test_hr_can_add_comments(self):
        leave, _result = self._submit()
        result = self.hr_user.with_user(self.hr_user).dayflow_leave_hr_comment(
            leave.id, "Approved after document review"
        )

        self.assertEqual(leave.report_note, "Approved after document review")
        self.assertEqual(result["hr_comment"], "Approved after document review")

    def test_employee_sees_approved_status_after_approval(self):
        leave, _result = self._submit()
        self._approve(leave)
        result = self.employee_user.with_user(self.employee_user).dayflow_leave_get(
            leave.id
        )

        self.assertEqual(result["status"], "approved")
        self.assertEqual(result["status_label"], "Approved")

    def test_employee_sees_rejected_status_after_rejection(self):
        leave, _result = self._submit()
        self._reject(leave)
        result = self.employee_user.with_user(self.employee_user).dayflow_leave_get(
            leave.id
        )

        self.assertEqual(result["status"], "rejected")
        self.assertEqual(result["status_label"], "Rejected")

    def test_approved_leave_produces_attendance_leave_status(self):
        leave, _result = self._submit()
        self._approve(leave)
        daily = self.employee_user.with_user(
            self.employee_user
        ).dayflow_attendance_daily("2026-09-07", "2026-09-07")[0]

        self.assertEqual(daily["status"], "leave")
        self.assertEqual(daily["status_label"], "Leave")

    def test_pending_leave_does_not_produce_attendance_leave_status(self):
        self._submit()
        daily = self.employee_user.with_user(
            self.employee_user
        ).dayflow_attendance_daily("2026-09-07", "2026-09-07")[0]

        self.assertEqual(daily["status"], "absent")

    def test_rejected_leave_does_not_produce_attendance_leave_status(self):
        leave, _result = self._submit()
        self._reject(leave)
        daily = self.employee_user.with_user(
            self.employee_user
        ).dayflow_attendance_daily("2026-09-07", "2026-09-07")[0]

        self.assertEqual(daily["status"], "absent")
