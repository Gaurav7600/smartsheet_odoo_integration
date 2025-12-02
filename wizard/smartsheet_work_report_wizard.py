from odoo import fields, models, api
import base64
from io import BytesIO
import xlsxwriter
from datetime import datetime
import logging
_logger = logging.getLogger(__name__)


class SmartsheetWorkReportWizard(models.TransientModel):
    _name = 'smartsheet.work.report.wizard'
    _description = 'Smartsheet Work Report Wizard'

    user_ids = fields.Many2many(
        'res.partner', string="Users", required=True,
        domain=[('smartsheet_log_ids', '!=', False)],
        help="Select users for whom you want to generate the work report"
    )
    report_type = fields.Selection([
        ('user_wise', 'User-wise Report'),
        ('all_users', 'All Users Report')
    ], string="Report Type", default='user_wise', required=True)

    start_date = fields.Date("Start Date")  # For custom date range
    end_date = fields.Date("End Date")  # For custom date range

    download_url = fields.Char("Download URL", readonly=True)  # New field for download link
    total_patients = fields.Integer("Total Patients Worked On", compute='_compute_total_patients', store=True)

    @api.depends('user_ids', 'start_date', 'end_date')
    def _compute_total_patients(self):
        """Compute the total number of patients worked on by selected users"""
        for record in self:  # Loop over each wizard record (ensure singleton)
            total_patients = 0
            if record.report_type == 'user_wise':
                for partner in record.user_ids:
                    # Process each partner's smartsheet logs
                    logs = record._filter_logs_by_date(partner.smartsheet_log_ids)
                    total_patients += len(set(logs.mapped('patient_name')))
            else:
                all_logs = record._filter_logs_by_date(record.env['smartsheet.row.log'].search([]))
                total_patients = len(set(all_logs.mapped('patient_name')))
            record.total_patients = total_patients
    
    def _filter_logs_by_date(self, logs):
        """Helper function to filter logs based on date range"""
        if self.start_date and self.end_date:
            return logs.filtered(lambda log: self.start_date <= log.modified_at.date() <= self.end_date)
        return logs

    def action_generate_report(self):
        # Generate the report based on the selected parameters
        data = self._generate_report_data()

        # Generate and return the Excel report
        report_file = self._create_excel_report(data)

        # Update the download_url field with the generated report URL
        self.download_url = '/web/content/%s?download=true' % report_file.id

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'smartsheet.work.report.wizard',
            'view_mode': 'form',
            'res_id': self.id,
            'target': 'new',
        }

    
    def _generate_report_data(self):
        """Generate report data based on the selected users and report type"""
        data = []
        for record in self:  # Loop over each wizard record (ensure singleton)
            if record.report_type == 'user_wise':
                for partner in record.user_ids:
                    logs = record._filter_logs_by_date(partner.smartsheet_log_ids)
                    
                    _logger.debug("logs type: %s", type(logs))  # Debug log for logs type
                    
                    if isinstance(logs, list):
                        logs = self.env['smartsheet.row.log'].browse([log.id for log in logs])  # Convert to recordset
                    total_patients = len(set(logs.mapped('patient_name')))
                    data.append({
                        'user': partner.name,
                        'logs': logs,
                        'total_patients': total_patients,
                    })
            else:
                # For all users report, group logs by user
                all_logs = record._filter_logs_by_date(record.env['smartsheet.row.log'].search([]))
                _logger.debug("all_logs type: %s", type(all_logs))  # Debug log for all_logs type
                
                if isinstance(all_logs, list):
                    all_logs = self.env['smartsheet.row.log'].browse([log.id for log in all_logs])  # Convert to recordset
                grouped_logs = {}
                for log in all_logs:
                    if log.partner_id not in grouped_logs:
                        grouped_logs[log.partner_id] = []
                    grouped_logs[log.partner_id].append(log)


                for user, logs in grouped_logs.items():
                    # logs is a python list → convert to recordset
                    if isinstance(logs, list):
                        logs = self.env['smartsheet.row.log'].browse([l.id for l in logs])

                    total_patients = len(set(logs.mapped('patient_name')))

                    data.append({
                        'user': user.name,
                        'logs': logs,
                        'total_patients': total_patients,
                    })

        

        return data
    
    def _create_excel_report(self, data):
        """Create an Excel report and return it as an attachment"""
        # Prepare the Excel file in memory
        output = BytesIO()
        workbook = xlsxwriter.Workbook(output)
        worksheet = workbook.add_worksheet()

        # Define some formats to use in the report
        header_format = workbook.add_format({'bold': True, 'bg_color': '#D9EAD3', 'border': 1, 'align': 'center'})
        summary_format = workbook.add_format({'bold': True, 'bg_color': '#A9D08E', 'border': 1, 'align': 'center'})
        log_row_format = workbook.add_format({'border': 1, 'align': 'center'})
        total_row_format = workbook.add_format({'bg_color': '#D9EAD3', 'bold': True, 'border': 1, 'align': 'center'})

        # Set headers for the report
        worksheet.write(0, 0, 'User', header_format)
        worksheet.write(0, 1, 'Patient Name', header_format)
        worksheet.write(0, 2, 'Action', header_format)
        worksheet.write(0, 3, 'Column', header_format)
        worksheet.write(0, 4, 'Old Value', header_format)
        worksheet.write(0, 5, 'New Value', header_format)
        worksheet.write(0, 6, 'Modified At', header_format)

        # Write user summary rows at the top
        row = 1
        for record in data:
            user = record['user']
            total_patients = record['total_patients']
            
            # Add a highlighted summary row for each user
            worksheet.write(row, 0, f"Total Patients Worked On by {user}", summary_format)
            worksheet.write(row, 7, total_patients, summary_format)  # Total patients worked on for this user
            row += 1

        # Write the log data for each user
        for record in data:
            user = record['user']
            for log in record['logs']:
                worksheet.write(row, 0, user, log_row_format)  # User's name
                worksheet.write(row, 1, log.patient_name, log_row_format)
                worksheet.write(row, 2, dict(log._fields['action'].selection).get(log.action), log_row_format)
                worksheet.write(row, 3, log.column_name, log_row_format)
                worksheet.write(row, 4, log.old_value, log_row_format)
                worksheet.write(row, 5, log.new_value, log_row_format)
                worksheet.write(row, 6, log.modified_at.strftime('%Y-%m-%d %H:%M:%S'), log_row_format)
                row += 1

        workbook.close()

        # Save the file as a base64-encoded attachment
        file_data = base64.b64encode(output.getvalue())
        attachment = self.env['ir.attachment'].create({
            'name': 'work_report.xlsx',
            'type': 'binary',
            'datas': file_data,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        })

        return attachment