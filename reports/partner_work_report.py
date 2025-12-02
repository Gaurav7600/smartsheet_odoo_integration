from odoo import models
import xlsxwriter, base64
from io import BytesIO

class PartnerWorkReportXlsx(models.AbstractModel):
    _name = 'report.smartsheet.partner_work_report_xlsx'
    _description = 'Partner Detailed Work Report (Excel)'

    def generate_partner_work_report(self, partners):
        # Create an in-memory file to store the Excel data
        output = BytesIO()

        # Create an XLSX writer object
        workbook = xlsxwriter.Workbook(output)
        worksheet = workbook.add_worksheet("Partner Work Report")

        # Define cell styles
        bold = workbook.add_format({'bold': True, 'border': 1, 'align': 'center', 'valign': 'vcenter'})
        bold_center = workbook.add_format({'bold': True, 'align': 'center', 'valign': 'vcenter'})
        date_format = workbook.add_format({'num_format': 'yyyy-mm-dd hh:mm:ss', 'border': 1})
        header_format = workbook.add_format({'bold': True, 'bg_color': '#D3D3D3', 'border': 1, 'align': 'center', 'valign': 'vcenter'})
        total_format = workbook.add_format({'bold': True, 'bg_color': '#FFEB3B', 'border': 1, 'align': 'center', 'valign': 'vcenter'})

        # Header row (First, for Total Changes and Patients Worked)
        worksheet.merge_range('A1:B1', "Partner Work Report", bold_center)
        worksheet.merge_range('A2:B2', f"Partner: {partners.name}", bold_center)

        # Total number of changes and patients worked on
        total_changes = len(partners.smartsheet_log_ids)
        patient_names = partners.smartsheet_log_ids.mapped('patient_name')
        total_patients = len(set(patient_names))

        worksheet.merge_range('A3:B3', "Total Changes", header_format)
        worksheet.write('C3', total_changes, total_format)

        worksheet.merge_range('A4:B4', "Total Patients Worked On", header_format)
        worksheet.write('C4', total_patients, total_format)

        # Column headers
        worksheet.write('A5', "Partner Name", header_format)
        worksheet.write('B5', "Patient Name", header_format)
        worksheet.write('C5', "Action", header_format)
        worksheet.write('D5', "Modified At", header_format)
        worksheet.write('E5', "Column Name", header_format)
        worksheet.write('F5', "Old Value", header_format)
        worksheet.write('G5', "New Value", header_format)

        # Set column widths for better readability
        worksheet.set_column('A:G', 20)

        row_num = 5  # Start writing data from row 6 (since row 5 is the header)

        # Filter logs for the specific partner
        partner_logs = self.env['smartsheet.row.log'].search([('partner_id', '=', partners.id)])

        for log in partner_logs:
            worksheet.write(row_num, 0, log.partner_id.name, date_format)
            worksheet.write(row_num, 1, log.patient_name, date_format)
            worksheet.write(row_num, 2, log.action, date_format)
            worksheet.write(row_num, 3, log.modified_at, date_format)
            worksheet.write(row_num, 4, log.column_name, date_format)
            worksheet.write(row_num, 5, log.old_value or "N/A", date_format)
            worksheet.write(row_num, 6, log.new_value or "N/A", date_format)
            row_num += 1

        workbook.close()

        # Move the cursor to the beginning of the in-memory file
        output.seek(0)

        # Create a base64-encoded file to be served as a response
        file_data = base64.b64encode(output.read())

        return {
            'type': 'ir.actions.report',
            'report_name': 'smartsheet_odoo_integration.partner_work_report_xlsx',
            'data': {'file_data': file_data},
            'file_name': f"{partners.name}_work_report.xlsx",
        }
    
    # def generate_partner_work_report(self, workbook, data, partners):
    #     worksheet = workbook.add_worksheet("Partner Work Report")

    #     # Define cell styles
    #     bold = workbook.add_format({'bold': True, 'border': 1, 'align': 'center', 'valign': 'vcenter'})
    #     bold_center = workbook.add_format({'bold': True, 'align': 'center', 'valign': 'vcenter'})
    #     date_format = workbook.add_format({'num_format': 'yyyy-mm-dd hh:mm:ss', 'border': 1})
    #     header_format = workbook.add_format({'bold': True, 'bg_color': '#D3D3D3', 'border': 1, 'align': 'center', 'valign': 'vcenter'})
    #     total_format = workbook.add_format({'bold': True, 'bg_color': '#FFEB3B', 'border': 1, 'align': 'center', 'valign': 'vcenter'})

    #     # Header row (First, for Total Changes and Patients Worked)
    #     worksheet.merge_range('A1:B1', "Partner Work Report", bold_center)
    #     worksheet.merge_range('A2:B2', f"Partner: {partners.name}", bold_center)
        
    #     # Total number of changes and patients worked on
    #     total_changes = len(partners.smartsheet_log_ids)
    #     patient_names = partners.smartsheet_log_ids.mapped('patient_name')
    #     total_patients = len(set(patient_names))

    #     worksheet.merge_range('A3:B3', "Total Changes", header_format)
    #     worksheet.write('C3', total_changes, total_format)

    #     worksheet.merge_range('A4:B4', "Total Patients Worked On", header_format)
    #     worksheet.write('C4', total_patients, total_format)

    #     # Column headers
    #     worksheet.write('A5', "Partner Name", header_format)
    #     worksheet.write('B5', "Patient Name", header_format)
    #     worksheet.write('C5', "Action", header_format)
    #     worksheet.write('D5', "Modified At", header_format)
    #     worksheet.write('E5', "Column Name", header_format)
    #     worksheet.write('F5', "Old Value", header_format)
    #     worksheet.write('G5', "New Value", header_format)

    #     # Set column widths for better readability
    #     worksheet.set_column('A:G', 20)

    #     row_num = 5  # Start writing data from row 6 (since row 5 is the header)

    #     # Filter logs for the specific partner
    #     partner_logs = self.env['smartsheet.row.log'].search([('partner_id', '=', partners.id)])

    #     for log in partner_logs:
    #         worksheet.write(row_num, 0, log.partner_id.name, date_format)
    #         worksheet.write(row_num, 1, log.patient_name, date_format)
    #         worksheet.write(row_num, 2, log.action, date_format)
    #         worksheet.write(row_num, 3, log.modified_at, date_format)
    #         worksheet.write(row_num, 4, log.column_name, date_format)
    #         worksheet.write(row_num, 5, log.old_value or "N/A", date_format)
    #         worksheet.write(row_num, 6, log.new_value or "N/A", date_format)
    #         row_num += 1

