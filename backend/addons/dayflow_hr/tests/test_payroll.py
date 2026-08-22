from odoo import fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase, new_test_user


@tagged("dayflow_payroll", "post_install", "-at_install")
class TestDayflowPayroll(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.employee_user = new_test_user(
            cls.env,
            login="payroll.employee",
            groups="base.group_user",
            name="Payroll Employee",
        )
        cls.other_user = new_test_user(
            cls.env,
            login="payroll.other",
            groups="base.group_user",
            name="Other Payroll Employee",
        )
        cls.manager_user = new_test_user(
            cls.env,
            login="payroll.manager",
            groups="hr.group_hr_user,hr_contract.group_hr_contract_manager",
            name="Payroll Contract Administrator",
        )
        cls.employee = cls.env["hr.employee"].create(
            {
                "name": "Payroll Employee",
                "user_id": cls.employee_user.id,
                "company_id": cls.env.company.id,
            }
        )
        cls.other_employee = cls.env["hr.employee"].create(
            {
                "name": "Other Payroll Employee",
                "user_id": cls.other_user.id,
                "company_id": cls.env.company.id,
            }
        )
        cls.job = cls.env["hr.job"].create({"name": "Backend Engineer"})
        cls.other_job = cls.env["hr.job"].create({"name": "Staff Engineer"})
        cls.structure = cls.env["hr.payroll.structure.type"].create(
            {"name": "Monthly Employee"}
        )
        cls.contract = cls.env["hr.contract"].create(
            {
                "name": "PAY-EMP-001",
                "employee_id": cls.employee.id,
                "job_id": cls.job.id,
                "date_start": fields.Date.today(),
                "wage": 75000.0,
                "state": "open",
                "structure_type_id": cls.structure.id,
            }
        )
        cls.other_contract = cls.env["hr.contract"].create(
            {
                "name": "PAY-EMP-002",
                "employee_id": cls.other_employee.id,
                "date_start": fields.Date.today(),
                "wage": 90000.0,
                "state": "open",
                "structure_type_id": cls.structure.id,
            }
        )

    def test_employee_can_read_own_salary_summary(self):
        summary = self.employee_user.with_user(
            self.employee_user
        ).dayflow_payroll_summary()

        self.assertEqual(summary["employee"]["id"], self.employee.id)
        self.assertEqual(summary["contract"]["contract_id"], self.contract.id)
        self.assertEqual(summary["contract"]["base_salary"], 75000.0)
        self.assertEqual(summary["contract"]["pay_frequency"], "monthly")
        self.assertEqual(
            summary["contract"]["currency"]["code"], self.env.company.currency_id.name
        )

    def test_employee_without_contract_gets_predictable_empty_summary(self):
        no_contract_user = new_test_user(
            self.env,
            login="payroll.no.contract",
            groups="base.group_user",
            name="No Contract Employee",
        )
        employee = self.env["hr.employee"].create(
            {"name": "No Contract Employee", "user_id": no_contract_user.id}
        )

        summary = no_contract_user.with_user(
            no_contract_user
        ).dayflow_payroll_summary()

        self.assertEqual(summary["employee"]["id"], employee.id)
        self.assertFalse(summary["contract"])

    def test_employee_cannot_update_salary(self):
        with self.assertRaises(AccessError):
            self.contract.with_user(self.employee_user).write({"wage": 1.0})
        self.assertEqual(self.contract.wage, 75000.0)

    def test_employee_cannot_read_another_salary(self):
        with self.assertRaises(AccessError):
            self.other_user.with_user(self.employee_user).dayflow_payroll_summary()
        with self.assertRaises(AccessError):
            self.other_contract.with_user(self.employee_user).read(["wage"])

    def test_employee_cannot_modify_another_payroll_record(self):
        with self.assertRaises(AccessError):
            self.other_contract.with_user(self.employee_user).write({"wage": 1.0})
        self.assertEqual(self.other_contract.wage, 90000.0)

    def test_contract_administrator_can_list_and_view_salary(self):
        manager = self.manager_user.with_user(self.manager_user)
        contracts = manager.dayflow_payroll_hr_list()
        contract_ids = {item["contract_id"] for item in contracts}
        detail = manager.dayflow_payroll_hr_get(self.contract.id)

        self.assertIn(self.contract.id, contract_ids)
        self.assertIn(self.other_contract.id, contract_ids)
        self.assertEqual(detail["employee"]["id"], self.employee.id)
        self.assertEqual(detail["base_salary"], 75000.0)

    def test_contract_administrator_can_update_allowed_fields(self):
        result = self.manager_user.with_user(
            self.manager_user
        ).dayflow_payroll_hr_update(
            self.contract.id,
            {
                "base_salary": 80000.0,
                "effective_to": "2099-12-31",
                "job_id": self.other_job.id,
            },
        )

        self.assertEqual(result["base_salary"], 80000.0)
        self.assertEqual(result["effective_to"], "2099-12-31")
        self.assertEqual(result["job"]["id"], self.other_job.id)
        self.assertEqual(self.contract.wage, 80000.0)

    def test_unauthorized_payroll_administration_fails(self):
        employee = self.employee_user.with_user(self.employee_user)
        with self.assertRaises(AccessError):
            employee.dayflow_payroll_hr_list()
        with self.assertRaises(AccessError):
            employee.dayflow_payroll_hr_get(self.contract.id)
        with self.assertRaises(AccessError):
            employee.dayflow_payroll_hr_update(
                self.contract.id, {"base_salary": 1.0}
            )

    def test_payroll_rpc_protects_contract_ownership(self):
        manager = self.manager_user.with_user(self.manager_user)
        for values in (
            {"employee_id": self.other_employee.id},
            {"company_id": self.env.company.id},
            {"user_id": self.other_user.id},
        ):
            with self.subTest(values=values), self.assertRaises(AccessError):
                manager.dayflow_payroll_hr_update(self.contract.id, values)
        self.assertEqual(self.contract.employee_id, self.employee)

    def test_payroll_rpc_rejects_unsupported_or_invalid_values(self):
        manager = self.manager_user.with_user(self.manager_user)
        for values in (
            {"pay_frequency": "weekly"},
            {"base_salary": -1},
            {"effective_from": "not-a-date"},
            {"job_id": "1"},
        ):
            with self.subTest(values=values), self.assertRaises(ValidationError):
                manager.dayflow_payroll_hr_update(self.contract.id, values)
