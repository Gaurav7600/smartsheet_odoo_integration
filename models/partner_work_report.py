import io
import xlsxwriter
from odoo import models, fields, api

class ResPartner(models.Model):
    _inherit = 'res.partner'

    def generate_partner_work_report(self):
        """Generate an Excel report of partner work logs"""

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        worksheet = workbook.add_worksheet("Partner Work Report")

        # Define header format
        header_format = workbook.add_format({'bold': True, 'bg_color': '#D7E4BC'})

        # Headers
        headers = ['Partner', 'Patient', 'Column Name', 'Old Value', 'New Value', 'Action', 'Modified At']
        for col_num, header in enumerate(headers):
            worksheet.write(0, col_num, header, header_format)

        row_num = 1
        for partner in self:
            for log in partner.smartsheet_log_ids.sorted(key='modified_at'):
                worksheet.write(row_num, 0, partner.name)
                worksheet.write(row_num, 1, log.patient_name)
                worksheet.write(row_num, 2, log.column_name)
                worksheet.write(row_num, 3, log.old_value or '')
                worksheet.write(row_num, 4, log.new_value or '')
                worksheet.write(row_num, 5, log.action)
                worksheet.write(row_num, 6, str(log.modified_at))
                row_num += 1

        workbook.close()
        output.seek(0)

        # Prepare download
        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/?model=res.partner&id=%s&field=dummy_excel_file&download=true&filename=Partner_Work_Report.xlsx' % (self.id),
            'target': 'self',
        }

    # Add a dummy binary field to hold file temporarily
    dummy_excel_file = fields.Binary("Excel File")