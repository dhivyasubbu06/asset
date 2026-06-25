"""
SAMS Reporting Module — Export Services
Provides PDF (ReportLab) and Excel (openpyxl) export for all 6 report types.
"""
import io
from datetime import datetime
from django.utils import timezone
from django.http import HttpResponse

# ─── ReportLab ─────────────────────────────────────────────────────────────
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, HRFlowable
)

# ─── openpyxl ──────────────────────────────────────────────────────────────
from openpyxl import Workbook
from openpyxl.styles import (
    Font, PatternFill, Alignment, Border, Side, numbers
)
from openpyxl.utils import get_column_letter


# ─────────────────────────────────────────────────────────────────────────────
# Shared Colour Palette
# ─────────────────────────────────────────────────────────────────────────────
BRAND_DARK   = colors.HexColor('#1e1b4b')  # Sidebar indigo 950
BRAND_INDIGO = colors.HexColor('#4f46e5')  # Primary indigo 600
BRAND_LIGHT  = colors.HexColor('#e0e7ff')  # Indigo 100
BRAND_WHITE  = colors.white
ROW_ALT      = colors.HexColor('#f8fafc')  # Slate 50


# ═════════════════════════════════════════════════════════════════════════════
# ─── PDF HELPERS ─────────────────────────────────────────────────────────────
# ═════════════════════════════════════════════════════════════════════════════

def _build_pdf_response(filename: str) -> tuple[HttpResponse, io.BytesIO, SimpleDocTemplate]:
    """Creates the HTTP response object and the ReportLab document."""
    buffer = io.BytesIO()
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
    )
    return response, buffer, doc


def _pdf_header(title: str, subtitle: str = '') -> list:
    """Returns title + subtitle paragraphs for the PDF report."""
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'SAMSTitle',
        fontName='Helvetica-Bold',
        fontSize=16,
        textColor=BRAND_DARK,
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        'SAMSSub',
        fontName='Helvetica',
        fontSize=9,
        textColor=colors.HexColor('#64748b'),
        spaceAfter=10,
    )
    elements = [
        Paragraph('SAMS — Smart Asset Management System', title_style),
        Paragraph(title, ParagraphStyle('h2', fontName='Helvetica-Bold', fontSize=13,
                                        textColor=BRAND_INDIGO, spaceAfter=2)),
    ]
    if subtitle:
        elements.append(Paragraph(subtitle, sub_style))
    elements.append(
        Paragraph(f'Generated: {timezone.now().strftime("%d %b %Y %H:%M")}', sub_style)
    )
    elements.append(HRFlowable(width='100%', thickness=1, color=BRAND_INDIGO, spaceAfter=10))
    return elements


def _styled_table(data: list, col_widths: list | None = None) -> Table:
    """Builds a styled ReportLab Table from a list of rows (first row = header)."""
    table = Table(data, colWidths=col_widths, repeatRows=1)
    style = TableStyle([
        # Header
        ('BACKGROUND',    (0, 0), (-1, 0),  BRAND_INDIGO),
        ('TEXTCOLOR',     (0, 0), (-1, 0),  BRAND_WHITE),
        ('FONTNAME',      (0, 0), (-1, 0),  'Helvetica-Bold'),
        ('FONTSIZE',      (0, 0), (-1, 0),  8),
        ('TOPPADDING',    (0, 0), (-1, 0),  6),
        ('BOTTOMPADDING', (0, 0), (-1, 0),  6),
        # Body
        ('FONTNAME',      (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE',      (0, 1), (-1, -1), 7.5),
        ('TOPPADDING',    (0, 1), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 4),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [BRAND_WHITE, ROW_ALT]),
        # Grid
        ('GRID',          (0, 0), (-1, -1), 0.4, colors.HexColor('#cbd5e1')),
        ('ALIGN',         (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN',        (0, 0), (-1, -1), 'MIDDLE'),
    ])
    table.setStyle(style)
    return table


def _finalise_pdf(response: HttpResponse, buffer: io.BytesIO, doc: SimpleDocTemplate,
                  elements: list) -> HttpResponse:
    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    response.write(pdf_bytes)
    return response


# ═════════════════════════════════════════════════════════════════════════════
# ─── EXCEL HELPERS ───────────────────────────────────────────────────────────
# ═════════════════════════════════════════════════════════════════════════════

_HEADER_FILL  = PatternFill('solid', fgColor='4F46E5')
_HEADER_FONT  = Font(bold=True, color='FFFFFF', size=10)
_TITLE_FONT   = Font(bold=True, color='1E1B4B', size=13)
_ALT_FILL     = PatternFill('solid', fgColor='F8FAFC')
_BORDER       = Border(
    left=Side(style='thin', color='CBD5E1'),
    right=Side(style='thin', color='CBD5E1'),
    top=Side(style='thin', color='CBD5E1'),
    bottom=Side(style='thin', color='CBD5E1'),
)
_CENTER       = Alignment(horizontal='center', vertical='center', wrap_text=True)
_LEFT         = Alignment(horizontal='left',   vertical='center', wrap_text=True)


def _excel_response(filename: str) -> tuple[HttpResponse, Workbook]:
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    wb = Workbook()
    return response, wb


def _write_excel_header(ws, title: str, headers: list, start_row: int = 1) -> int:
    """Writes the report title and column headers into the worksheet. Returns next data row."""
    # Title row
    ws.merge_cells(start_row=start_row, start_column=1, end_row=start_row, end_column=len(headers))
    title_cell = ws.cell(row=start_row, column=1, value=f'SAMS — {title}')
    title_cell.font = _TITLE_FONT
    title_cell.alignment = _CENTER
    start_row += 1

    # Generated at
    ws.merge_cells(start_row=start_row, start_column=1, end_row=start_row, end_column=len(headers))
    gen_cell = ws.cell(row=start_row, column=1,
                       value=f'Generated: {timezone.now().strftime("%d %b %Y %H:%M")}')
    gen_cell.font = Font(italic=True, color='64748B', size=9)
    gen_cell.alignment = _CENTER
    start_row += 1

    # Column headers
    for col_idx, header in enumerate(headers, 1):
        cell = ws.cell(row=start_row, column=col_idx, value=header)
        cell.font = _HEADER_FONT
        cell.fill = _HEADER_FILL
        cell.alignment = _CENTER
        cell.border = _BORDER
    ws.row_dimensions[start_row].height = 22
    return start_row + 1


def _write_excel_rows(ws, rows: list[list], start_row: int) -> None:
    """Writes data rows with alternating fills and borders."""
    for row_idx, row_data in enumerate(rows, start=start_row):
        fill = PatternFill('solid', fgColor='FFFFFF') if row_idx % 2 == 0 else _ALT_FILL
        for col_idx, value in enumerate(row_data, 1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            cell.fill   = fill
            cell.border = _BORDER
            cell.alignment = _LEFT
        ws.row_dimensions[row_idx].height = 16


def _auto_width(ws, min_width: int = 10, max_width: int = 40) -> None:
    """Auto-fits column widths based on content length."""
    for col in ws.columns:
        max_len = min_width
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            try:
                cell_len = len(str(cell.value)) if cell.value else 0
                if cell_len > max_len:
                    max_len = cell_len
            except Exception:
                pass
        ws.column_dimensions[col_letter].width = min(max_len + 2, max_width)


def _finalise_excel(response: HttpResponse, wb: Workbook) -> HttpResponse:
    wb.save(response)
    return response


# ═════════════════════════════════════════════════════════════════════════════
# 1. ASSET INVENTORY EXPORTS
# ═════════════════════════════════════════════════════════════════════════════

def export_asset_inventory_pdf(queryset) -> HttpResponse:
    response, buffer, doc = _build_pdf_response('asset_inventory.pdf')
    elements = _pdf_header(
        'Asset Inventory Report',
        f'Total Records: {queryset.count()}'
    )

    headers = ['#', 'Code', 'Asset Name', 'Category', 'Brand', 'Model',
               'Serial No.', 'Status', 'Location', 'Purchase Date',
               'Purchase Cost', 'Current Value', 'Health']
    rows = [headers]
    for i, a in enumerate(queryset, 1):
        rows.append([
            str(i), a.asset_code, a.asset_name, a.category.name,
            a.brand, a.model, a.serial_number, a.status,
            a.location.name if a.location else '—',
            str(a.purchase_date),
            f'₹{a.purchase_cost:,.2f}',
            f'₹{a.current_value:,.2f}' if a.current_value else '—',
            f'{a.health_score} ({a.health_status})',
        ])

    col_w = [0.5*cm, 1.6*cm, 3.5*cm, 2.5*cm, 2*cm, 2*cm,
             2.5*cm, 1.8*cm, 2*cm, 2*cm, 2.2*cm, 2.2*cm, 2.5*cm]
    elements.append(_styled_table(rows, col_w))
    return _finalise_pdf(response, buffer, doc, elements)


def export_asset_inventory_excel(queryset) -> HttpResponse:
    response, wb = _excel_response('asset_inventory.xlsx')
    ws = wb.active
    ws.title = 'Asset Inventory'

    headers = ['#', 'Asset Code', 'Asset Name', 'Category', 'Brand', 'Model',
               'Serial No.', 'Status', 'Location', 'Purchase Date',
               'Purchase Cost (₹)', 'Current Value (₹)', 'Health Score', 'Health Status']
    next_row = _write_excel_header(ws, 'Asset Inventory Report', headers)
    rows = []
    for i, a in enumerate(queryset, 1):
        rows.append([
            i, a.asset_code, a.asset_name, a.category.name,
            a.brand, a.model, a.serial_number, a.status,
            a.location.name if a.location else '',
            a.purchase_date,
            float(a.purchase_cost),
            float(a.current_value) if a.current_value else '',
            a.health_score, a.health_status,
        ])
    _write_excel_rows(ws, rows, next_row)
    _auto_width(ws)
    return _finalise_excel(response, wb)


# ═════════════════════════════════════════════════════════════════════════════
# 2. ASSIGNMENT EXPORTS
# ═════════════════════════════════════════════════════════════════════════════

def export_assignment_pdf(queryset) -> HttpResponse:
    response, buffer, doc = _build_pdf_response('assignment_report.pdf')
    elements = _pdf_header('Assignment Report', f'Total Records: {queryset.count()}')

    headers = ['#', 'Asset Code', 'Asset Name', 'Employee', 'Emp ID',
               'Assigned By', 'Assigned Date', 'Due Date', 'Return Date', 'Status']
    rows = [headers]
    for i, a in enumerate(queryset, 1):
        rows.append([
            str(i), a.asset.asset_code, a.asset.asset_name,
            f'{a.employee.first_name} {a.employee.last_name}',
            a.employee.employee_id,
            a.assigned_by.email if a.assigned_by else '—',
            str(a.assigned_date),
            str(a.due_date) if a.due_date else '—',
            str(a.return_date) if a.return_date else '—',
            a.status.title(),
        ])

    col_w = [0.5*cm, 1.8*cm, 3.5*cm, 3*cm, 1.8*cm, 3.5*cm, 2*cm, 2*cm, 2*cm, 1.8*cm]
    elements.append(_styled_table(rows, col_w))
    return _finalise_pdf(response, buffer, doc, elements)


def export_assignment_excel(queryset) -> HttpResponse:
    response, wb = _excel_response('assignment_report.xlsx')
    ws = wb.active
    ws.title = 'Assignments'

    headers = ['#', 'Asset Code', 'Asset Name', 'Employee Name', 'Employee ID',
               'Assigned By', 'Assigned Date', 'Due Date', 'Return Date', 'Status', 'Remarks']
    next_row = _write_excel_header(ws, 'Assignment Report', headers)
    rows = []
    for i, a in enumerate(queryset, 1):
        rows.append([
            i, a.asset.asset_code, a.asset.asset_name,
            f'{a.employee.first_name} {a.employee.last_name}',
            a.employee.employee_id,
            a.assigned_by.email if a.assigned_by else '',
            a.assigned_date, a.due_date, a.return_date,
            a.status.title(), a.remarks or '',
        ])
    _write_excel_rows(ws, rows, next_row)
    _auto_width(ws)
    return _finalise_excel(response, wb)


# ═════════════════════════════════════════════════════════════════════════════
# 3. MAINTENANCE EXPORTS
# ═════════════════════════════════════════════════════════════════════════════

def export_maintenance_pdf(queryset) -> HttpResponse:
    response, buffer, doc = _build_pdf_response('maintenance_report.pdf')
    elements = _pdf_header('Maintenance Report', f'Total Records: {queryset.count()}')

    headers = ['#', 'Ticket No.', 'Asset Code', 'Asset Name', 'Priority',
               'Status', 'Technician', 'Raised', 'Resolved']
    rows = [headers]
    for i, t in enumerate(queryset, 1):
        rows.append([
            str(i), t.ticket_number, t.asset.asset_code, t.asset.asset_name,
            t.priority, t.status,
            t.technician.email if t.technician else '—',
            t.created_at.strftime('%d %b %Y'),
            t.resolved_at.strftime('%d %b %Y') if t.resolved_at else '—',
        ])

    col_w = [0.5*cm, 1.8*cm, 1.8*cm, 3.5*cm, 1.8*cm, 2.2*cm, 4*cm, 2.2*cm, 2.2*cm]
    elements.append(_styled_table(rows, col_w))
    return _finalise_pdf(response, buffer, doc, elements)


def export_maintenance_excel(queryset) -> HttpResponse:
    response, wb = _excel_response('maintenance_report.xlsx')
    ws = wb.active
    ws.title = 'Maintenance'

    headers = ['#', 'Ticket No.', 'Asset Code', 'Asset Name', 'Category',
               'Priority', 'Status', 'Technician', 'Issue Description',
               'Date Raised', 'Date Resolved']
    next_row = _write_excel_header(ws, 'Maintenance Report', headers)
    rows = []
    for i, t in enumerate(queryset, 1):
        rows.append([
            i, t.ticket_number, t.asset.asset_code, t.asset.asset_name,
            t.asset.category.name, t.priority, t.status,
            t.technician.email if t.technician else '',
            t.issue_description,
            t.created_at.date(),
            t.resolved_at.date() if t.resolved_at else '',
        ])
    _write_excel_rows(ws, rows, next_row)
    _auto_width(ws)
    return _finalise_excel(response, wb)


# ═════════════════════════════════════════════════════════════════════════════
# 4. WARRANTY EXPORTS
# ═════════════════════════════════════════════════════════════════════════════

def export_warranty_pdf(queryset) -> HttpResponse:
    today = timezone.now().date()
    response, buffer, doc = _build_pdf_response('warranty_report.pdf')
    elements = _pdf_header('Warranty Report', f'Total Records: {queryset.count()}')

    headers = ['#', 'Code', 'Asset Name', 'Category', 'Vendor',
               'Warranty Start', 'Warranty End', 'Status', 'Days Remaining']
    rows = [headers]
    for i, a in enumerate(queryset, 1):
        if a.warranty_end:
            remaining = (a.warranty_end - today).days
            w_status = 'Active' if remaining >= 0 else 'Expired'
            days_label = f'{remaining} days' if remaining >= 0 else f'Expired {abs(remaining)}d ago'
        else:
            w_status = '—'
            days_label = '—'
        rows.append([
            str(i), a.asset_code, a.asset_name, a.category.name,
            a.vendor or '—',
            str(a.warranty_start) if a.warranty_start else '—',
            str(a.warranty_end) if a.warranty_end else '—',
            w_status, days_label,
        ])

    col_w = [0.5*cm, 1.8*cm, 3.5*cm, 2.5*cm, 2.5*cm, 2.3*cm, 2.3*cm, 1.8*cm, 2.5*cm]
    elements.append(_styled_table(rows, col_w))
    return _finalise_pdf(response, buffer, doc, elements)


def export_warranty_excel(queryset) -> HttpResponse:
    today = timezone.now().date()
    response, wb = _excel_response('warranty_report.xlsx')
    ws = wb.active
    ws.title = 'Warranty'

    headers = ['#', 'Asset Code', 'Asset Name', 'Category', 'Brand',
               'Vendor', 'Warranty Start', 'Warranty End', 'Status', 'Days Remaining']
    next_row = _write_excel_header(ws, 'Warranty Report', headers)
    rows = []
    for i, a in enumerate(queryset, 1):
        if a.warranty_end:
            remaining = (a.warranty_end - today).days
            w_status = 'Active' if remaining >= 0 else 'Expired'
            days_label = remaining
        else:
            w_status = ''
            days_label = ''
        rows.append([
            i, a.asset_code, a.asset_name, a.category.name, a.brand,
            a.vendor or '', a.warranty_start, a.warranty_end,
            w_status, days_label,
        ])
    _write_excel_rows(ws, rows, next_row)
    _auto_width(ws)
    return _finalise_excel(response, wb)


# ═════════════════════════════════════════════════════════════════════════════
# 5. HEALTH SCORE EXPORTS
# ═════════════════════════════════════════════════════════════════════════════

def export_health_pdf(queryset) -> HttpResponse:
    response, buffer, doc = _build_pdf_response('health_score_report.pdf')
    elements = _pdf_header('Asset Health Score Report', f'Total Records: {queryset.count()}')

    headers = ['#', 'Code', 'Asset Name', 'Category', 'Location',
               'Health Score', 'Health Status', 'Purchase Date', 'Last Calculated']
    rows = [headers]
    for i, a in enumerate(queryset, 1):
        rows.append([
            str(i), a.asset_code, a.asset_name, a.category.name,
            a.location.name if a.location else '—',
            str(a.health_score),
            a.health_status,
            str(a.purchase_date),
            a.last_health_calculated.strftime('%d %b %Y') if a.last_health_calculated else '—',
        ])

    col_w = [0.5*cm, 1.8*cm, 3.5*cm, 2.5*cm, 2.5*cm, 2*cm, 2.2*cm, 2.2*cm, 2.5*cm]
    elements.append(_styled_table(rows, col_w))
    return _finalise_pdf(response, buffer, doc, elements)


def export_health_excel(queryset) -> HttpResponse:
    response, wb = _excel_response('health_score_report.xlsx')
    ws = wb.active
    ws.title = 'Health Scores'

    headers = ['#', 'Asset Code', 'Asset Name', 'Category', 'Brand',
               'Location', 'Status', 'Health Score', 'Health Status',
               'Purchase Date', 'Last Calculated']
    next_row = _write_excel_header(ws, 'Asset Health Score Report', headers)
    rows = []
    for i, a in enumerate(queryset, 1):
        rows.append([
            i, a.asset_code, a.asset_name, a.category.name, a.brand,
            a.location.name if a.location else '', a.status,
            a.health_score, a.health_status,
            a.purchase_date,
            a.last_health_calculated.date() if a.last_health_calculated else '',
        ])
    _write_excel_rows(ws, rows, next_row)
    _auto_width(ws)
    return _finalise_excel(response, wb)


# ═════════════════════════════════════════════════════════════════════════════
# 6. IDLE ASSET EXPORTS
# ═════════════════════════════════════════════════════════════════════════════

def export_idle_pdf(data: list) -> HttpResponse:
    response, buffer, doc = _build_pdf_response('idle_asset_report.pdf')
    elements = _pdf_header('Idle Asset Detection Report', f'Total Records: {len(data)}')

    headers = ['#', 'Code', 'Asset Name', 'Category', 'Location',
               'Status', 'Idle Days', 'Tier', 'Est. Savings (₹)', 'Recommendation']
    rows = [headers]
    for i, item in enumerate(data, 1):
        a = item['asset']
        rows.append([
            str(i), a.asset_code, a.asset_name, a.category.name,
            a.location.name if a.location else '—',
            a.status,
            str(item['idle_days']),
            item['tier'],
            f"₹{item['estimated_savings']:,.2f}",
            item['recommendation'][:60] + '…' if len(item['recommendation']) > 60 else item['recommendation'],
        ])

    col_w = [0.5*cm, 1.8*cm, 3*cm, 2.3*cm, 2*cm, 1.8*cm, 1.5*cm, 1.8*cm, 2.5*cm, 5*cm]
    elements.append(_styled_table(rows, col_w))
    return _finalise_pdf(response, buffer, doc, elements)


def export_idle_excel(data: list) -> HttpResponse:
    response, wb = _excel_response('idle_asset_report.xlsx')
    ws = wb.active
    ws.title = 'Idle Assets'

    headers = ['#', 'Asset Code', 'Asset Name', 'Category', 'Brand',
               'Location', 'Asset Status', 'Idle Days', 'Utilization Tier',
               'Estimated Savings (₹)', 'Recommendation']
    next_row = _write_excel_header(ws, 'Idle Asset Detection Report', headers)
    rows = []
    for i, item in enumerate(data, 1):
        a = item['asset']
        rows.append([
            i, a.asset_code, a.asset_name, a.category.name, a.brand,
            a.location.name if a.location else '', a.status,
            item['idle_days'], item['tier'],
            float(item['estimated_savings']),
            item['recommendation'],
        ])
    _write_excel_rows(ws, rows, next_row)
    _auto_width(ws)
    return _finalise_excel(response, wb)


def log_report_export(user, report_type: str, file_type: str, file_path: str = ''):
    """
    Logs and keeps track of generated/exported documents in the database.
    """
    from apps.reports.models import ReportExport
    return ReportExport.objects.create(
        generated_by=user,
        report_type=report_type,
        file_type=file_type,
        file_path=file_path
    )
