#!/usr/bin/env python3
import argparse
import datetime
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

try:
    from DB.main import DBConnection
except ImportError:
    raise ImportError('Unable to import DB.main. Run this script from the project root or add the workspace root to PYTHONPATH.')

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
CONFIG_PATH = os.path.join(BASE_DIR, 'utils', 'config.json')
DEFAULT_FONT_PATHS = [
    '/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf',
    '/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
    '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf',
    '/usr/share/fonts/truetype/freefont/FreeSans.ttf',
]
DEFAULT_FONT_BOLD_PATHS = [
    '/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
    '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf',
    '/usr/share/fonts/truetype/freefont/FreeSansBold.ttf',
]
DEFAULT_SIGNATURE_PATH = os.path.join(os.path.dirname(__file__), 'signature.png')
DEFAULT_LOGO_PATH = os.path.join(os.path.dirname(__file__), 'logo.png')


def load_config(path=CONFIG_PATH):
    if not os.path.exists(path):
        raise FileNotFoundError(f'Config file not found: {path}')
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def find_font(bold=False):
    paths = DEFAULT_FONT_BOLD_PATHS if bold else DEFAULT_FONT_PATHS
    for path in paths:
        if os.path.exists(path):
            return path
    return None


def format_money(value):
    return f'\u20b9{value:,.2f}' if isinstance(value, (int, float)) else str(value)


def draw_corner_bands(draw, width, height):
    """Two layered diagonal dark bands — top-right and bottom-left."""
    dark = (28, 28, 28)
    mid  = (65, 65, 65)

    # Top-right outer triangle
    draw.polygon([
        (int(width * 0.52), 0),
        (width, 0),
        (width, int(height * 0.185)),
    ], fill=dark)
    # Top-right inner stripe
    draw.polygon([
        (int(width * 0.44), 0),
        (int(width * 0.52), 0),
        (width, int(height * 0.185)),
        (width, int(height * 0.135)),
    ], fill=mid)

    # Bottom-left outer triangle
    draw.polygon([
        (0, int(height * 0.815)),
        (0, height),
        (int(width * 0.48), height),
    ], fill=dark)
    # Bottom-left inner stripe
    draw.polygon([
        (0, int(height * 0.815)),
        (int(width * 0.48), height),
        (int(width * 0.40), height),
        (0, int(height * 0.862)),
    ], fill=mid)


class InvoiceManager:
    def __init__(self, db_config):
        self.db = DBConnection(
            host=db_config.get('host'),
            user=db_config.get('user'),
            password=db_config.get('password'),
            database=db_config.get('database'),
        )

    def get_client(self, client_id=None, client_email=None, client_phone=None):
        candidate_tables = ['clients', 'client', 'customers', 'customer']
        for table in candidate_tables:
            if client_id is not None:
                query  = f'SELECT id, name, address, email, phone FROM {table} WHERE id = %s'
                params = (client_id,)
            elif client_email is not None:
                query  = f'SELECT id, name, address, email, phone FROM {table} WHERE email = %s'
                params = (client_email,)
            elif client_phone is not None:
                query  = f'SELECT id, name, address, email, phone FROM {table} WHERE phone = %s'
                params = (client_phone,)
            else:
                raise ValueError('Please provide client_id, client_email, or client_phone.')
            try:
                self.db.cursor.execute(query, params)
                row = self.db.cursor.fetchone()
                if row:
                    return {'id': row[0], 'name': row[1], 'address': row[2],
                            'email': row[3], 'phone': row[4]}
            except Exception:
                continue

        raise RuntimeError(
            'Client lookup failed. Confirm your database has a client table '
            'and the requested identifier exists.'
        )

    def create_invoice_image(
        self, client, services, invoice_number,
        logo_path=None, signature_path=None, output_dir=None,
        payment_method='Cash', note='Thank you for choosing us!',
    ):
        output_dir = output_dir or os.path.join(BASE_DIR, 'INVOICE', 'output')
        os.makedirs(output_dir, exist_ok=True)

        W, H = 1240, 1754
        img  = Image.new('RGB', (W, H), 'white')
        draw = ImageDraw.Draw(img)

        # ── fonts ──────────────────────────────────────────────────────
        fp      = find_font(bold=False)
        fp_bold = find_font(bold=True)

        def tf(size, bold=False):
            p = fp_bold if bold else fp
            if not p and bold:
                p = fp
            return ImageFont.truetype(p, size) if p else ImageFont.load_default()

        # MASSIVE GIANT FONTS TO FILL CANVAS ELIMINATING WHITE SPACE
        font_no    = tf(80, bold=True)   
        font_inv   = tf(380, bold=True)  
        font_label = tf(120, bold=True)  
        font_body  = tf(70, bold=True)   
        font_small = tf(52, bold=True)   
        font_th    = tf(76, bold=True)   
        font_td    = tf(66, bold=True)   
        font_total = tf(110, bold=True)  

        LEFT  = 90
        RIGHT = W - LEFT

        # ── corner bands ───────────────────────────────────────────────
        draw_corner_bands(draw, W, H)

        # ── logo top-right ─────────────────────────────────────────────
        LOGO_BOX_W, LOGO_BOX_H = 245, 155
        logo_bx = W - LOGO_BOX_W - 18
        logo_by = 12
        if logo_path and os.path.exists(logo_path):
            try:
                logo_img = Image.open(logo_path).convert('RGBA')
                logo_img.thumbnail((LOGO_BOX_W, LOGO_BOX_H), Image.LANCZOS)
                lx = logo_bx + (LOGO_BOX_W - logo_img.width) // 2
                ly = logo_by + (LOGO_BOX_H - logo_img.height) // 2
                img.paste(logo_img, (lx, ly), logo_img)
            except Exception:
                draw.text((logo_bx, logo_by + 60), '[logo]', fill='white', font=font_small)

        # ── centre watermark (very faint) ──────────────────────────────
        if logo_path and os.path.exists(logo_path):
            try:
                wm = Image.open(logo_path).convert('RGBA')
                wm.thumbnail((int(W * 0.48), int(W * 0.48)), Image.LANCZOS)
                r, g, b, a = wm.split()
                a = a.point(lambda p: int(p * 0.055))
                wm.putalpha(a)
                img.paste(wm, ((W - wm.width) // 2, int(H * 0.28)), wm)
            except Exception:
                pass

        # ── flowing Y cursor ───────────────────────────────────────────
        y = 120

        # Invoice number + massive headline
        draw.text((LEFT, y), f'NO. {invoice_number}', fill='black', font=font_no)
        y += 75 
        draw.text((LEFT, y), 'INVOICE', fill='black', font=font_inv)
        y += 330 

        # Date
        date_str = datetime.datetime.now().strftime('%d %B, %Y')
        lw = int(draw.textlength('Date:  ', font=font_body))
        draw.text((LEFT, y), 'Date: ', fill='black', font=font_body)
        draw.text((LEFT + lw, y), date_str, fill='black', font=font_body)
        y += 110 

        # ── Billed to / From ───────────────────────────────────────────
        FROM_X    = W // 2 - 30
        parties_y = y

        draw.text((LEFT, parties_y), 'Billed to:', fill='black', font=font_label)
        client_lines = [l for l in [
            client.get('name', ''),
            client.get('address', ''),
            client.get('email', ''),
            client.get('phone', ''),
        ] if l and l.lower() not in ('none', 'null', '')]
        
        cy = parties_y + 130 
        for line in client_lines:
            draw.text((LEFT, cy), line, fill='black', font=font_body)
            cy += 78 

        fy = parties_y
        draw.text((FROM_X, fy), 'From:',          fill='black', font=font_label);  fy += 130
        draw.text((FROM_X, fy), 'OMNITENSORS',    fill='black', font=font_body);  fy += 78
        draw.text((FROM_X, fy), 'Odisha, India',  fill='black', font=font_small);  fy += 58
        draw.text((FROM_X, fy), 'omnitensors.in',  fill=(30, 100, 200), font=font_small); fy += 58
        draw.text((FROM_X, fy), 'support@omnitensors.in', fill='black', font=font_small); fy += 58
        draw.text((FROM_X, fy), '+91-8763639259', fill='black', font=font_small)

        y = max(cy, fy + 40) + 70

        # ── table ──────────────────────────────────────────────────────
        TABLE_L = LEFT
        TABLE_R = RIGHT
        TABLE_W = TABLE_R - TABLE_L
        ROW_H   = 160  # Deep padding to prevent overlaps

        col_price  = TABLE_L + int(TABLE_W * 0.52)
        col_amount = TABLE_L + int(TABLE_W * 0.78)

        # Header
        draw.rectangle([(TABLE_L, y), (TABLE_R, y + ROW_H)], fill=(213, 213, 213))
        draw.text((TABLE_L + 25, y + 40), 'Item',   fill='black', font=font_th)
        draw.text((col_price,    y + 40), 'Price',  fill='black', font=font_th)
        draw.text((col_amount,   y + 40), 'Amount', fill='black', font=font_th)
        y += ROW_H

        # Rows
        total = 0.0
        for i, svc in enumerate(services):
            bg = (248, 248, 248) if i % 2 == 0 else (255, 255, 255)
            draw.rectangle([(TABLE_L, y), (TABLE_R, y + ROW_H)], fill=bg)

            desc   = svc.get('description', '')
            cost   = float(svc.get('cost', 0))
            qty    = float(svc.get('quantity', 1))
            amount = cost * qty
            total += amount

            draw.text((TABLE_L + 25, y + 42), desc,               fill='black', font=font_td)
            draw.text((col_price,    y + 42), format_money(cost),  fill='black', font=font_td)
            amt_str = format_money(amount)
            amt_w   = int(draw.textlength(amt_str, font=font_td))
            draw.text((TABLE_R - amt_w - 25, y + 42), amt_str,    fill='black', font=font_td)
            y += ROW_H

        # Divider above total area
        y += 15
        draw.line([(TABLE_L, y), (TABLE_R, y)], fill='black', width=5)
        y += 40

        # ── Bottom Section Layout (Split into left/right blocks to fill space) ──
        bottom_start_y = y
        
        # Left Side Block: payment credentials + notes
        draw.text((LEFT, y), 'Payment method: ', fill='black', font=font_body)
        pm_w = int(draw.textlength('Payment method: ', font=font_body))
        draw.text((LEFT + pm_w, y), payment_method, fill='black', font=font_body)
        y += 85

        draw.text((LEFT, y), 'Note: ', fill='black', font=font_body)
        note_w = int(draw.textlength('Note: ', font=font_body))
        draw.text((LEFT + note_w, y), note, fill='black', font=font_body)
        
        # Right Side Block: Grand Total
        y_total = bottom_start_y
        total_str = format_money(total)
        tw = int(draw.textlength(total_str, font=font_total))
        
        draw.text((col_price - 40, y_total), 'Total:', fill='black', font=font_total)
        draw.text((TABLE_R - tw - 25, y_total), total_str, fill='black', font=font_total)
        
        y = max(y + 110, y_total + 180)

        # ── signature — right-aligned, dynamic positioning ─────────────
        SIG_W = 420
        SIG_H = 150
        sig_x = TABLE_R - SIG_W - 10

        draw.text((sig_x, y), 'Authorized Signature', fill='black', font=font_small)
        y += 50

        if signature_path and os.path.exists(signature_path):
            try:
                sig_img = Image.open(signature_path).convert('RGBA')
                sig_img.thumbnail((SIG_W, SIG_H), Image.LANCZOS)
                img.paste(sig_img, (sig_x, y), sig_img)
            except Exception:
                draw.line([(sig_x, y + SIG_H - 10), (sig_x + SIG_W, y + SIG_H - 10)], fill='black', width=3)
        else:
            draw.line([(sig_x, y + SIG_H - 10), (sig_x + SIG_W, y + SIG_H - 10)], fill='black', width=3)

        # ── save ───────────────────────────────────────────────────────
        png_path = os.path.join(output_dir, f'invoice-{invoice_number}.png')
        img.save(png_path, format='PNG', dpi=(300, 300), optimize=True)

        pdf_path = os.path.join(output_dir, f'invoice-{invoice_number}.pdf')
        img.convert('RGB').save(pdf_path, 'PDF', resolution=300.0)

        return png_path, pdf_path


# ── CLI helpers ─────────────────────────────────────────────────────────────────

def ask_services():
    services = []
    print('Enter services. Leave description empty to finish.')
    while True:
        desc = input('Service description: ').strip()
        if not desc:
            break
        try:
            cost = float(input('Unit cost (numeric): ').strip())
        except ValueError:
            print('Invalid cost — please enter a number.')
            continue
        try:
            qty = float(input('Quantity [1]: ').strip() or '1')
        except ValueError:
            qty = 1.0
        services.append({'description': desc, 'cost': cost, 'quantity': qty})
    if not services:
        raise ValueError('At least one service must be provided.')
    return services


def build_signature_placeholder(path):
    if os.path.exists(path):
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img  = Image.new('RGBA', (520, 180), (255, 255, 255, 0))
    draw = ImageDraw.Draw(img)
    fp   = find_font()
    font = ImageFont.truetype(fp, 24) if fp else ImageFont.load_default()
    draw.text((10, 60), 'SIGNATURE PLACEHOLDER', fill='black', font=font)
    img.save(path)


def build_logo_placeholder(path):
    if os.path.exists(path):
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img  = Image.new('RGBA', (520, 140), (255, 255, 255, 0))
    draw = ImageDraw.Draw(img)
    fp   = find_font()
    font = ImageFont.truetype(fp, 28) if fp else ImageFont.load_default()
    draw.text((10, 50), 'LOGO PLACEHOLDER', fill='black', font=font)
    img.save(path)


def parse_arguments():
    parser = argparse.ArgumentParser(
        description='Generate an OMNITENSORS invoice (PNG + PDF).'
    )
    parser.add_argument('--client-id',      type=int)
    parser.add_argument('--client-email',   type=str)
    parser.add_argument('--client-phone',   type=str)
    parser.add_argument('--invoice-number', type=str,
                        default=datetime.datetime.now().strftime('%Y%m%d%H%M%S'))
    parser.add_argument('--logo-path',      type=str, default=DEFAULT_LOGO_PATH)
    parser.add_argument('--signature-path', type=str, default=DEFAULT_SIGNATURE_PATH)
    parser.add_argument('--output-dir',     type=str,
                        default=os.path.join(BASE_DIR, 'INVOICE', 'output'))
    parser.add_argument('--payment-method', type=str, default='Cash')
    parser.add_argument('--note',           type=str,
                        default='Thank you for choosing us!')
    return parser.parse_args()


def main():
    args = parse_arguments()
    if not any([args.client_id, args.client_email, args.client_phone]):
        print('Provide at least one: --client-id, --client-email, or --client-phone')
        sys.exit(1)

    db_config = load_config()
    manager   = InvoiceManager(db_config)
    client    = manager.get_client(
        client_id=args.client_id,
        client_email=args.client_email,
        client_phone=args.client_phone,
    )

    print(f"Found client: {client['name']} ({client['email']} / {client['phone']})")
    services = ask_services()
    build_signature_placeholder(args.signature_path)
    build_logo_placeholder(args.logo_path)

    png_path, pdf_path = manager.create_invoice_image(
        client, services, args.invoice_number,
        logo_path=args.logo_path,
        signature_path=args.signature_path,
        output_dir=args.output_dir,
        payment_method=args.payment_method,
        note=args.note,
    )

    print('Invoice generated:')
    print(f'  PNG : {png_path}')
    print(f'  PDF : {pdf_path}')


if __name__ == '__main__':
    main()