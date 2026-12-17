"""
Excel 导出工具（扩展功能 1：列表数据导出为 Excel）

用法：
    workbook = make_xlsx("图书列表", headers, rows, widths=[10, 26, ...])
    return xlsx_response(workbook, "图书列表_20261127.xlsx")
"""
from io import BytesIO
from urllib.parse import quote

from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

HEAD_FILL = PatternFill("solid", fgColor="2F6F4E")
HEAD_FONT = Font(name="微软雅黑", size=11, bold=True, color="FFFFFF")
BODY_FONT = Font(name="微软雅黑", size=10)
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def make_xlsx(sheet_title, headers, rows, widths=None, number_formats=None):
    """按表头 + 数据行生成带样式的 Workbook

    number_formats: {列序号(从1开始): "0.00"} 之类的数字格式映射
    """
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = sheet_title[:31] or "Sheet1"

    sheet.append(headers)
    for col in range(1, len(headers) + 1):
        cell = sheet.cell(row=1, column=col)
        cell.fill = HEAD_FILL
        cell.font = HEAD_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = BORDER
    sheet.row_dimensions[1].height = 26

    for row in rows:
        sheet.append(list(row))

    for row_index in range(2, len(rows) + 2):
        for col in range(1, len(headers) + 1):
            cell = sheet.cell(row=row_index, column=col)
            cell.font = BODY_FONT
            cell.border = BORDER
            cell.alignment = Alignment(vertical="center")
            if number_formats and col in number_formats:
                cell.number_format = number_formats[col]
        sheet.row_dimensions[row_index].height = 20

    for col in range(1, len(headers) + 1):
        width = widths[col - 1] if widths and col - 1 < len(widths) else 16
        sheet.column_dimensions[get_column_letter(col)].width = width

    sheet.freeze_panes = "A2"
    if rows:
        sheet.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(rows) + 1}"
    return workbook


def xlsx_response(workbook, filename):
    """把 Workbook 作为附件下载（中文文件名用 RFC5987 编码，避免乱码）"""
    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    response = HttpResponse(
        buffer.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = "attachment; filename*=UTF-8''%s" % quote(filename)
    return response
