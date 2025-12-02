# -*- coding: utf-8 -*-
{
    "name": "Smartsheet ↔ Odoo 18 (Change Tracking)",
    "version": "18.0.1.0.0",
    "summary": "Track Smartsheet cell/row changes, store history in Odoo, webhook + cron.",
    "author": "CodeNest (Gaurav)",
    "category": "Productivity",
    "depends": ["base", "web", 'contacts'],
    "data": [
        "security/ir.model.access.csv",
        # "views/smartsheet_views.xml",
        "views/res_config_settings_views.xml",
        "views/smartsheet_sync_views.xml",
        "wizard/smartsheet_sync_wizard_view.xml",
        "wizard/smartsheet_work_report_wizard.xml",
        "views/report_action.xml",
        # "views/smartsheet_menu.xml",
        # "data/ir_cron.xml",
    ],
    "application": True,
    "license": "LGPL-3",
}   