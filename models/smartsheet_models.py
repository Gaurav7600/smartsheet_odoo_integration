from odoo import models, fields, api
import requests
import logging
from datetime import datetime
import xlsxwriter, base64
from io import BytesIO

_logger = logging.getLogger(__name__)

# -------------------------------
# Configuration Settings
# -------------------------------
class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    smartsheet_api_token = fields.Char(
        string="Smartsheet API Token", 
        config_parameter='smartsheet_api_token'
    )
    smartsheet_base_url = fields.Char(
        string="Smartsheet Base URL", 
        config_parameter='smartsheet_base_url',
        default='https://api.smartsheet.com/2.0/'
    )

# -------------------------------
# Extend res.partner (Instead of res.users)
# -------------------------------
class ResPartner(models.Model):
    _inherit = 'res.partner'

    smartsheet_log_ids = fields.One2many(
        'smartsheet.row.log', 
        'partner_id', 
        string="Smartsheet Work Logs"
    )

    total_patients = fields.Integer(
        string="Total Patients Worked On",
        compute='_compute_total_patients',
        store=True
    )

    total_changes = fields.Integer(
        string="Total Changes",
        compute='_compute_total_patients',
        store=True
    )

    @api.depends('smartsheet_log_ids')
    def _compute_total_patients(self):
        for partner in self:
            patient_names = partner.smartsheet_log_ids.mapped('patient_name')
            partner.total_patients = len(set(patient_names))
            partner.total_changes = len(partner.smartsheet_log_ids)


    def action_view_changes(self):
        # Create a search view or window action for changes linked to this partner
        return {
            'type': 'ir.actions.act_window',
            'name': 'Partner Changes',
            'res_model': 'smartsheet.row.log',
            'view_mode': 'list,form',
            'domain': [('partner_id', '=', self.id)],  # Filter by this partner
            'context': {'search_default_partner_id': self.id},  # Optional: Pre-fill filters
        }
    
    
    # def action_download_work_report(self, partners):
    #    pass
    
# -------------------------------
# Sheet Model
# -------------------------------
class SmartsheetSheet(models.Model):
    _name = 'smartsheet.sheet'
    _description = 'Smartsheet Sheet'

    name = fields.Char(string="Sheet Name", required=True)
    sheet_id = fields.Char(string="Sheet ID", required=True)
    last_sync_time = fields.Datetime(string="Last Sync Time")


# -------------------------------
# Row Log Model
# -------------------------------
class SmartsheetRowLog(models.Model):
    _name = 'smartsheet.row.log'
    _description = 'Smartsheet Row Log'
    _rec_name = 'patient_name'

    sheet_id = fields.Many2one('smartsheet.sheet', string="Sheet")
    row_id = fields.Char(string="Row ID")
    modified_at = fields.Datetime(string="Modified At")
    modified_by = fields.Char(string="Modified By")
    patient_name = fields.Char(string="Patient Name")
    action = fields.Selection([('created', 'Created'), ('updated', 'Updated')], default='updated')

    # Link to Partner (instead of User)
    partner_id = fields.Many2one('res.partner', string="Partner", compute='_compute_partner', store=True)

    # Track column-level changes
    column_name = fields.Char(string="Column Name")
    old_value = fields.Text(string="Old Value")
    new_value = fields.Text(string="New Value")

    @api.depends('modified_by')
    def _compute_partner(self):
        """Map Smartsheet modifiedBy name to Partner"""
        for rec in self:
            if not rec.modified_by:
                rec.partner_id = False
                continue
            partner = self.env['res.partner'].search([('name', '=', rec.modified_by)], limit=1)
            if not partner:
                partner = self.env['res.partner'].create({'name': rec.modified_by})
            rec.partner_id = partner.id

    def _log_column_change(self, sheet, row_id, modified_at, modified_by, patient_name, column_name, old_value, new_value):
        """Create a log record for a changed cell."""
        # Fetch or create partner
        # partner = self.env['res.partner'].search([('name', '=', modified_by)], limit=1)
        # if not partner:
        #     partner = self.env['res.partner'].create({'name': modified_by})

        partners_cache = {}  # key: modified_by name, value: partner record

        # Inside row/cell processing:
        if modified_by in partners_cache:
            partner = partners_cache[modified_by]
        else:
            partner = self.env['res.partner'].search([('name', '=', modified_by)], limit=1)
            if not partner:
                partner = self.env['res.partner'].create({'name': modified_by})
            partners_cache[modified_by] = partner


        self.create({
            'sheet_id': sheet.id,
            'row_id': row_id,
            'modified_at': modified_at,
            'modified_by': modified_by,
            'patient_name': patient_name,
            'partner_id': partner.id,
            'action': 'updated',
            'column_name': column_name,
            'old_value': old_value,
            'new_value': new_value,
        })




# -------------------------------
# Smartsheet Sync
# -------------------------------
class SmartsheetSync(models.Model):
    _name = 'smartsheet.sync'
    _description = 'Smartsheet Sync Cron'

    @api.model
    def cron_sync_sheets_batch(self):
        """Cron job: sync sheets in batches"""
        batch_size = 5
        sheets = self.env['smartsheet.sheet'].search([], order='id asc')
        if not sheets:
            _logger.info("No sheets found for syncing.")
            return

        last_batch_index = int(
            self.env['ir.config_parameter'].sudo().get_param('smartsheet_last_batch', 0)
        )

        batch_sheets = sheets[last_batch_index:last_batch_index + batch_size]
        for sheet in batch_sheets:
            self._sync_sheet(sheet)

        # Update last batch index for next cron
        new_index = (last_batch_index + batch_size) % len(sheets)
        self.env['ir.config_parameter'].sudo().set_param('smartsheet_last_batch', new_index)
        _logger.info(f"Batch sync complete. Next batch starts at index {new_index}")


    def _sync_sheet(self, sheet):
        """Sync a single sheet with Smartsheet"""
        api_token = self.env['ir.config_parameter'].sudo().get_param('smartsheet_api_token')
        base_url = self.env['ir.config_parameter'].sudo().get_param('smartsheet_base_url', 'https://api.smartsheet.com/2.0/')
        headers = {'Authorization': f'Bearer {api_token}'}

        url_meta = f"{base_url}sheets/{sheet.sheet_id}"
        meta_response = requests.get(url_meta, headers=headers, timeout=30)
        if meta_response.status_code != 200:
            _logger.warning(f"Failed to fetch sheet metadata {sheet.name}: {meta_response.text}")
            return

        sheet_data = meta_response.json()
        columns = {col['id']: col['title'] for col in sheet_data.get('columns', [])}

        url = f"{base_url}sheets/{sheet.sheet_id}?include=writerInfo"
        response = requests.get(url, headers=headers, timeout=30)
        if response.status_code != 200:
            _logger.warning(f"Failed to fetch sheet {sheet.name}: {response.text}")
            return

        data = response.json()
        rows = data.get('rows', [])

        for row in rows:
            modified_at_str = row.get('modifiedAt')
            if not modified_at_str:
                continue

            modified_dt = datetime.strptime(modified_at_str, "%Y-%m-%dT%H:%M:%SZ")
            if sheet.last_sync_time and modified_dt <= sheet.last_sync_time:
                continue

            patient_name = "Unknown"
            for cell in row.get('cells', []):
                if 'pt name' in columns.get(cell.get('columnId'), '').lower():
                    patient_name = cell.get('value', 'Unknown')
                    break

            modified_by = row.get('modifiedBy', {}).get('name', 'Unknown')

            
            # Detect column value changes (if applicable)
            for cell in row.get('cells', []):
                column_title = columns.get(cell.get('columnId'))
                new_value = cell.get('value', '')

                # Fetch last logged value for this patient + column
                last_log = self.env['smartsheet.row.log'].search([
                    ('sheet_id', '=', sheet.id),
                    ('row_id', '=', row.get('id')),
                    ('column_name', '=', column_title)
                ], order='modified_at desc', limit=1)

                old_value = last_log.new_value if last_log else None

                # Only create a log if the value changed
                if old_value != new_value:
                    self.env['smartsheet.row.log']._log_column_change(
                        sheet=sheet,
                        row_id=row.get('id'),
                        modified_at=modified_dt,
                        modified_by=modified_by,
                        patient_name=patient_name,
                        column_name=column_title,
                        old_value=old_value,
                        new_value=new_value
                    )


        sheet.last_sync_time = fields.Datetime.now()
        _logger.info(f"Sheet {sheet.name} synced successfully.")

