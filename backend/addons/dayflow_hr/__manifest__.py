{
    "name": "Dayflow HR Foundation",
    "summary": "Native Odoo authentication, profiles, attendance, and leave for Dayflow",
    "version": "17.0.4.0.0",
    "category": "Human Resources/Employees",
    "author": "Dayflow",
    "license": "LGPL-3",
    "depends": ["base", "hr", "hr_attendance", "hr_holidays"],
    "data": [
        "data/dayflow_leave_types.xml",
        "security/dayflow_security.xml",
        "security/ir.model.access.csv",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
