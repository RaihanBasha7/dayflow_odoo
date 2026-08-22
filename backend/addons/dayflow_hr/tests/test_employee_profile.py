import base64

from psycopg2 import IntegrityError

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase, new_test_user


@tagged("dayflow_employee", "post_install", "-at_install")
class TestDayflowEmployeeProfile(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["ir.config_parameter"].set_param("hr.hr_employee_self_edit", False)

        cls.employee_user = new_test_user(
            cls.env,
            login="profile.employee",
            groups="base.group_user",
            name="Profile Employee",
            email="profile.employee@dayflow.test",
        )
        cls.other_user = new_test_user(
            cls.env,
            login="profile.other",
            groups="base.group_user",
            name="Other Profile Employee",
            email="profile.other@dayflow.test",
        )
        cls.hr_user = new_test_user(
            cls.env,
            login="profile.hr",
            groups="hr.group_hr_user",
            name="Profile HR",
            email="profile.hr@dayflow.test",
        )

        department_model = cls.env["hr.department"]
        cls.department = department_model.create({"name": "Engineering"})
        cls.other_department = department_model.create({"name": "Operations"})
        employee_model = cls.env["hr.employee"]
        cls.employee = employee_model.create(
            {
                "name": "Profile Employee",
                "user_id": cls.employee_user.id,
                "company_id": cls.env.company.id,
                "work_email": "profile.employee@dayflow.test",
                "private_email": "employee.private@dayflow.test",
                "job_title": "Engineer",
                "department_id": cls.department.id,
                "private_phone": "+1 555 0100",
                "private_street": "1 Original Street",
            }
        )
        cls.other_employee = employee_model.create(
            {
                "name": "Other Profile Employee",
                "user_id": cls.other_user.id,
                "company_id": cls.env.company.id,
                "private_email": "other.private@dayflow.test",
            }
        )

    def test_employee_is_linked_to_own_employee(self):
        self.assertEqual(self.employee.user_id, self.employee_user)
        self.assertEqual(self.employee_user.employee_id, self.employee)

    def test_employee_can_read_own_profile_contract(self):
        profile = self.employee_user.with_user(self.employee_user).read(
            [
                "dayflow_employee_id",
                "name",
                "work_email",
                "mobile_phone",
                "private_phone",
                "private_street",
                "job_title",
                "department_id",
                "image_1920",
                "birthday",
                "gender",
            ]
        )[0]

        self.assertEqual(profile["dayflow_employee_id"], self.employee.dayflow_employee_id)
        self.assertEqual(profile["job_title"], "Engineer")
        self.assertEqual(profile["department_id"][0], self.department.id)
        self.assertEqual(profile["private_phone"], "+1 555 0100")

    def test_employee_can_modify_permitted_self_service_fields(self):
        image = base64.b64encode(
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
            b"\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00"
            b"\x1f\x15\xc4\x89\x00\x00\x00\rIDAT\x08\xd7c\xf8\xcf\xc0\xf0"
            b"\x1f\x00\x05\x00\x01\xff\x89\x99=\x1d\x00\x00\x00\x00IEND"
            b"\xaeB`\x82"
        )
        self.employee_user.with_user(self.employee_user).write(
            {
                "mobile_phone": "+1 555 0101",
                "private_phone": "+1 555 0102",
                "private_street": "2 Updated Street",
                "private_city": "Pune",
                "private_zip": "411001",
                "image_1920": image,
            }
        )

        self.assertEqual(self.employee.mobile_phone, "+1 555 0101")
        self.assertEqual(self.employee.private_phone, "+1 555 0102")
        self.assertEqual(self.employee.private_street, "2 Updated Street")
        self.assertEqual(self.employee.private_city, "Pune")
        self.assertEqual(self.employee.private_zip, "411001")
        self.assertTrue(self.employee_user.image_1920)
        self.assertTrue(self.employee.image_1920)

    def test_employee_cannot_modify_hr_controlled_fields(self):
        attempts = (
            {"job_title": "Chief Executive"},
            {"department_id": self.other_department.id},
            {"employee_parent_id": self.other_employee.id},
            {"name": "Changed Identity"},
            {"work_email": "changed@dayflow.test"},
        )
        for values in attempts:
            with self.subTest(values=values), self.assertRaises(AccessError):
                self.employee_user.with_user(self.employee_user).write(values)

        self.assertEqual(self.employee.job_title, "Engineer")
        self.assertEqual(self.employee.department_id, self.department)

    def test_employee_cannot_read_another_private_profile(self):
        with self.assertRaises(AccessError):
            self.other_employee.with_user(self.employee_user).read(["private_email"])

    def test_employee_cannot_modify_another_employee(self):
        with self.assertRaises(AccessError):
            self.other_employee.with_user(self.employee_user).write(
                {"private_phone": "+1 555 0199"}
            )

    def test_employee_cannot_modify_another_user_profile(self):
        with self.assertRaises(AccessError):
            self.other_user.with_user(self.employee_user).write(
                {"private_phone": "+1 555 0199"}
            )

    def test_hr_user_can_read_employees(self):
        values = (self.employee | self.other_employee).with_user(self.hr_user).read(
            ["dayflow_employee_id", "private_email"]
        )
        self.assertEqual(len(values), 2)
        self.assertEqual(values[0]["private_email"], "employee.private@dayflow.test")

    def test_hr_user_can_update_hr_fields(self):
        self.employee.with_user(self.hr_user).write(
            {
                "job_title": "Senior Engineer",
                "department_id": self.other_department.id,
            }
        )

        self.assertEqual(self.employee.job_title, "Senior Engineer")
        self.assertEqual(self.employee.department_id, self.other_department)

    def test_duplicate_employee_id_is_rejected(self):
        with self.assertRaises(IntegrityError), self.cr.savepoint():
            self.env["hr.employee"].create(
                {
                    "name": "Duplicate Identifier",
                    "company_id": self.env.company.id,
                    "dayflow_employee_id": self.employee.dayflow_employee_id,
                }
            )

    def test_employee_id_cannot_be_cleared(self):
        with self.assertRaises(ValidationError):
            self.employee.write({"dayflow_employee_id": False})
