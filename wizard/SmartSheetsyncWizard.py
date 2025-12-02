from odoo import fields,models,api
from odoo.exceptions import UserError, ValidationError

class SmartsheetSyncWizard(models.TransientModel):
    _name = 'smartsheet.sync.wizard'
    _description = 'Manual Smartsheet Sync'


    message = fields.Char(
        string="Message",
        default="Click the button below to sync Smartsheet manually."
    )

    def action_run_sync(self):
        self.env['smartsheet.sync'].cron_sync_sheets_batch()
        return {'type': 'ir.actions.act_window_close'}