from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase, new_test_user


@tagged("dayflow_auth", "post_install", "-at_install")
class TestDayflowAuthenticationSecurity(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        cls.employee_user = new_test_user(
            cls.env,
            login="dayflow.employee",
            groups="base.group_user",
            name="Dayflow Employee",
            email="employee@dayflow.test",
        )
        cls.other_employee_user = new_test_user(
            cls.env,
            login="dayflow.other.employee",
            groups="base.group_user",
            name="Other Dayflow Employee",
            email="other.employee@dayflow.test",
        )
        cls.hr_user = new_test_user(
            cls.env,
            login="dayflow.hr",
            groups="hr.group_hr_user",
            name="Dayflow HR",
            email="hr@dayflow.test",
        )
        cls.inactive_user = new_test_user(
            cls.env,
            login="dayflow.inactive",
            groups="base.group_user",
            name="Inactive Dayflow Employee",
        )
        cls.inactive_user.active = False

        employee_model = cls.env["hr.employee"]
        cls.employee = employee_model.create(
            {
                "name": "Dayflow Employee",
                "user_id": cls.employee_user.id,
                "company_id": cls.env.company.id,
                "work_email": "employee@dayflow.test",
                "private_email": "employee.private@dayflow.test",
            }
        )
        cls.other_employee = employee_model.create(
            {
                "name": "Other Dayflow Employee",
                "user_id": cls.other_employee_user.id,
                "company_id": cls.env.company.id,
                "work_email": "other.employee@dayflow.test",
                "private_email": "other.private@dayflow.test",
            }
        )

    def test_employee_user_is_linked_to_employee(self):
        self.assertEqual(self.employee.user_id, self.employee_user)
        self.assertEqual(self.employee_user.employee_id, self.employee)
        self.assertEqual(self.employee_user.dayflow_role, "employee")

    def test_employee_can_read_own_permitted_profile(self):
        profile = self.employee_user.with_user(self.employee_user).read(
            ["name", "employee_id", "work_email", "dayflow_role"]
        )[0]

        self.assertEqual(profile["name"], "Dayflow Employee")
        self.assertEqual(profile["employee_id"][0], self.employee.id)
        self.assertEqual(profile["work_email"], "employee@dayflow.test")
        self.assertEqual(profile["dayflow_role"], "employee")

    def test_employee_cannot_read_another_private_employee_record(self):
        with self.assertRaises(AccessError):
            self.other_employee.with_user(self.employee_user).read(
                ["private_email"]
            )

    def test_employee_cannot_create_employee_records(self):
        with self.assertRaises(AccessError):
            self.env["hr.employee"].with_user(self.employee_user).create(
                {
                    "name": "Unauthorized Employee",
                    "company_id": self.env.company.id,
                }
            )

    def test_employee_cannot_grant_self_hr_access(self):
        hr_group = self.env.ref("hr.group_hr_user")

        with self.assertRaises(AccessError):
            self.employee_user.with_user(self.employee_user).write(
                {"groups_id": [(4, hr_group.id)]}
            )

        self.assertFalse(self.employee_user.has_group("hr.group_hr_user"))

    def test_hr_user_can_manage_employee_records(self):
        employee = self.employee.with_user(self.hr_user)
        values = employee.read(["name", "private_email"])[0]

        self.assertEqual(values["private_email"], "employee.private@dayflow.test")
        employee.write({"private_email": "updated.private@dayflow.test"})
        self.assertEqual(employee.private_email, "updated.private@dayflow.test")
        self.assertEqual(self.hr_user.dayflow_role, "hr")

    def test_inactive_user_is_excluded_from_authentication_lookup(self):
        active_lookup = self.env["res.users"].search(
            [("login", "=", self.inactive_user.login)]
        )
        inactive_lookup = self.env["res.users"].with_context(active_test=False).search(
            [("login", "=", self.inactive_user.login)]
        )

        self.assertFalse(active_lookup)
        self.assertEqual(inactive_lookup, self.inactive_user)

    def test_own_profile_does_not_expose_password_data(self):
        safe_fields = ["name", "employee_id", "work_email", "dayflow_role"]
        profile = self.employee_user.with_user(self.employee_user).read(safe_fields)[0]

        self.assertEqual(set(profile), {"id", *safe_fields})
        self.assertNotIn("password", profile)
        self.assertNotIn("new_password", profile)
        self.assertEqual(
            self.employee_user.with_user(self.employee_user).read(["password"])[0][
                "password"
            ],
            "",
        )
