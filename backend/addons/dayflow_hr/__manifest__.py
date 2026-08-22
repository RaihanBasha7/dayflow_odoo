{
    "name": "Dayflow HR Foundation",
    "summary": "Native Odoo authentication and employee profiles for Dayflow",
    "version": "17.0.2.0.0",
    "category": "Human Resources/Employees",
    "author": "Dayflow",
    "license": "LGPL-3",
    "depends": ["base", "hr"],
    "data": [
        "security/dayflow_security.xml",
        "security/ir.model.access.csv",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
