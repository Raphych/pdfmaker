from reportlab.platypus import Table, TableStyle, Paragraph
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from babel.numbers import format_currency, format_decimal


def format_packages(packages):
    """[{count: 45, type: 'Roll'}, ...] -> '45 Roll(s) / 2 Pallet(s)'; '' when empty."""
    parts = []
    for p in packages or []:
        count = p.get('count') or 0
        if count <= 0:
            continue
        count_text = format_decimal(count, '#,##0.##', locale='en_US')
        kind = (p.get('type') or '').strip()
        parts.append(f"{count_text} {kind}(s)" if kind else count_text)
    return ' / '.join(parts)


def draw_items_table(items=None, discount=None, tax=None, totalQuantity=None, subTotal=None, discountTotal=None, total=None, currency='USD', packages=None):
    data = [['DESCRIPTION', 'QTY', 'UOM', 'PRICE', 'TOTAL']]

    styles = getSampleStyleSheet()
    right_align_style = ParagraphStyle(name='RightAlign', parent=styles['Normal'], alignment=2)
    bold_style = ParagraphStyle(name='Bold', parent=styles['Normal'], fontName='Helvetica-Bold')
    bold_right_align_style = ParagraphStyle(name='BoldRightAlign', parent=bold_style, alignment=2)
    bold_left_align_style = ParagraphStyle(name='BoldLeftAlign', parent=bold_style, alignment=0)

    # --- Items Rows ---
    if items is not None:
        for item in items:
            data.append([
                Paragraph(f"{(item['product']['name']).upper()}<br />{item['description']}", styles['Normal']),
                Paragraph(f"{item['quantity']}", styles['Normal']),
                Paragraph(f"{item['uom']}", styles['Normal']),
                Paragraph(format_currency(item['unitPrice'], currency, '#,##0.00 ¤', locale='en_US'), right_align_style),
                Paragraph(format_currency(item['total'], currency, '#,##0.00 ¤', locale='en_US'), right_align_style),
            ])


    # --- Add total quantity line before discounts/taxes ---
    # Packages (e.g. "45 Roll(s)") from the packing list, on a second line; hidden when empty
    totals_text = f"TOTAL WEIGHT: {format_decimal(totalQuantity, '#,##0.000', locale='en_US')}"
    packages_text = format_packages(packages)
    if packages_text:
        totals_text += f"<br/>TOTAL PACKAGES: {packages_text}"
    data.append([
        Paragraph(totals_text, bold_right_align_style),
        '', '', '', ''
    ])

    # --- Subtotal if taxes or discount exist ---
    if tax and len(tax) > 0 or discount is not None:
        data.append(['', '', Paragraph('SUBTOTAL', bold_style), '', Paragraph(format_currency(f"{subTotal}", currency, '#,##0.## ¤', locale='en_US'), bold_right_align_style)])


    # --- Discounts ---
    discount_count = 0
    if discount is not None:
        discount_count = 1

        # Make the label green inline
        green_bold_left = ParagraphStyle(
            name='GreenBoldLeft',
            parent=bold_style,
            textColor=colors.green,
            alignment=0  # left
        )
        green_bold_right = ParagraphStyle(
            name='GreenBoldRight',
            parent=bold_style,
            textColor=colors.green,
            alignment=2  # right
        )
        operator = discount.get('operator')
        amount = discount.get('amount') or 0
        if operator == 'percentage':
            amount_str = f"{format_decimal(amount, '#,##0.##', locale='en_US')}%"
        elif operator == 'unit':
            amount_str = f"{format_currency(amount, currency, '#,##0.00 ¤', locale='en_US')}/unit"
        elif operator == 'fixed':
            amount_str = format_currency(amount, currency, '#,##0.00 ¤', locale='en_US')
        else:
            amount_str = ''

        description = discount.get('description', '') or ''
        label_inner = ', '.join(p for p in [description, amount_str] if p)
        discount_label = f"Discount ({label_inner})" if label_inner else "Discount"

        data.append([
            '', '', Paragraph(discount_label, green_bold_left),
            '', Paragraph(format_currency(f"{-discountTotal}", currency, '#,##0.00 ¤', locale='en_US'), green_bold_right)
        ])

    # --- Taxes ---
    if tax:
        for taxItem in tax:
            label = f"{taxItem['label']}"
            percentage = f"({str(round(taxItem['percentage'], 3)).rstrip('.0')}%)"
            data.append([
                '', '', Paragraph(f"{label} {percentage}", bold_style),
                '', format_currency(f"{taxItem['total']}", currency, '#,##0.00 ¤', locale='en_US')
            ])

    # --- Grand Total ---
    data.append([
        '', '', Paragraph('TOTAL', bold_style),
        '', Paragraph(format_currency(f"{total}", currency, '#,##0.00 ¤', locale='en_US'), bold_right_align_style)
    ])

    # --- Table Setup ---
    items_count = len(items) if items else 0
    total_rows_count = 1  # base total row
    total_rows_count += discount_count
    if isinstance(tax, list) and len(tax) > 0:
        total_rows_count += len(tax) + 1  # subtotal + each tax
    if discount is not None or (isinstance(tax, list) and len(tax) > 0):
        total_rows_count += 1  # subtotal row

    table = Table(
        data,
        repeatRows=1,
        colWidths=[4 * inch, 0.8 * inch, 0.7 * inch, 0.9 * inch, 1.1 * inch]
    )

    style = TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#272b29')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),

        ('BOTTOMPADDING', (0, 0), (-1, 0), 8), # Header padding
        ('TOPPADDING', (0, 0), (-1, 0), 8), # Header padding
        ('LEFTPADDING', (0, 0), (-1, -1), 8), # Header padding
        ('RIGHTPADDING', (0, 0), (-1, -1), 8), # Header padding

        ('BOTTOMPADDING', (0, 1), (-1, items_count+1), 5), # Items rows padding
        ('TOPPADDING', (0, 1), (-1, items_count+1), 5), # Items rows padding
        ('SPAN', (0, items_count + 1), (1, items_count + 1)) ,  # Span Total Weight row
        # ('ALIGN', (0, items_count + 1), (2, items_count + 1), 'RIGHT'),  # Align Total Weight right

        # Grid for items rows only
        ('GRID', (0, 0), (-1, items_count), 0.1, colors.black),
        ('BOX', (0, 0), (-1, items_count + 1), 0.8, colors.black),

        # Bold text for totals area
        ('FONTNAME', (2, items_count + 1), (-1, -1), 'Helvetica-Bold'),
    ])

    # --- Outer border for Total Weight row only (no internal grid) ---
    # style.add('BOX', (0, items_count + 1), (-1, items_count + 1), 0.8, colors.black)

    # --- Grids for the totals area below Total Weight ---
    style.add('GRID', (2, items_count + 2), (-1, -1), 0.4, colors.black)
    style.add('BOX', (2, items_count + 2), (-1, -1), 1.2, colors.black)
    style.add('LINEABOVE', (0, items_count + 2), (-1, items_count + 2), 1.2, colors.black)
    style.add('BOTTOMPADDING', (0, items_count + 2), (-1, -1), 8 )
    style.add('TOPPADDING', (0, items_count + 2), (-1, -1), 8)

    # Merge cells for total-related rows (subtotal, taxes, total)
    for i in range(1, total_rows_count + 1):
        style.add('SPAN', (0, -i), (1, -i))
        style.add('SPAN', (2, -i), (3, -i))

    table.setStyle(style)
    return table
