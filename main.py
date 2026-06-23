import datetime
import json
import logging
import os
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

from DB.main import DBConnection
from DB.billing import BillingManager
from INVOICE.main import InvoiceManager as InvoiceGenerator, build_signature_placeholder, build_logo_placeholder

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, 'utils', 'config.json')
DEFAULT_SIGNATURE_PATH = os.path.join(BASE_DIR, 'INVOICE', 'signature.png')
DEFAULT_LOGO_PATH = os.path.join(BASE_DIR, 'INVOICE', 'logo.png')

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s: %(message)s')


class DatabaseClient:
    def __init__(self):
        self.config = self.load_config()
        self.db = DBConnection(
            host=self.config['host'],
            user=self.config['user'],
            password=self.config['password'],
            database=self.config['database'],
        )

    @staticmethod
    def load_config():
        with open(CONFIG_PATH, 'r', encoding='utf-8') as config_file:
            return json.load(config_file)

    def fetch_clients(self):
        query = 'SELECT CID, Name, Email, MOBILE FROM Clients'
        self.db.cursor.execute(query)
        return self.db.cursor.fetchall()

    def add_client(self, name, email, phone):
        query = 'INSERT INTO Clients (Name, Email, MOBILE) VALUES (%s, %s, %s)'
        self.db.ADDClient(query, (name, email, phone))

    def update_client(self, client_id, name, email, phone):
        query = 'UPDATE Clients SET Name = %s, Email = %s, MOBILE = %s WHERE CID = %s'
        self.db.UPDATEClient(query, (name, email, phone, client_id))

    def delete_client(self, client_id):
        query = 'DELETE FROM Clients WHERE CID = %s'
        self.db.DELETEClient(query, (client_id,))

    def search_client(self, client_id=None, email=None, phone=None):
        query = 'SELECT CID, Name, Email, MOBILE FROM Clients WHERE '
        params = []
        clauses = []
        if client_id:
            clauses.append('CID = %s')
            params.append(client_id)
        if email:
            clauses.append('Email = %s')
            params.append(email)
        if phone:
            clauses.append('MOBILE = %s')
            params.append(phone)
        if not clauses:
            return None
        query += ' OR '.join(clauses)
        self.db.cursor.execute(query, tuple(params))
        return self.db.cursor.fetchone()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Client & Invoice Manager')
        self.geometry('1100x720')
        self.resizable(True, True)

        self.database = DatabaseClient()
        self.invoice_generator = InvoiceGenerator(self.database.config)
        self.billing_manager = BillingManager(self.database.db)
        self.billing_manager.create_billing_table()
        build_signature_placeholder(DEFAULT_SIGNATURE_PATH)
        build_logo_placeholder(DEFAULT_LOGO_PATH)

        self.current_client = None
        self.services = []
        self.logo_path = DEFAULT_LOGO_PATH
        self.signature_path = DEFAULT_SIGNATURE_PATH
        self.preview_image = None

        self.create_widgets()
        self.load_client_table()
        self.load_billing_table()

    def create_widgets(self):
        notebook = ttk.Notebook(self)
        notebook.pack(fill='both', expand=True, padx=8, pady=8)

        self.client_tab = ttk.Frame(notebook)
        self.invoice_tab = ttk.Frame(notebook)
        self.billing_tab = ttk.Frame(notebook)
        self.preview_tab = ttk.Frame(notebook)

        notebook.add(self.client_tab, text='Clients')
        notebook.add(self.invoice_tab, text='Invoices')
        notebook.add(self.billing_tab, text='Billing')
        notebook.add(self.preview_tab, text='Preview')

        self.build_client_tab()
        self.build_invoice_tab()
        self.build_billing_tab()
        self.build_preview_tab()

    def build_client_tab(self):
        form_frame = ttk.LabelFrame(self.client_tab, text='Client Details')
        form_frame.pack(side='left', fill='y', padx=12, pady=12)

        self.client_id_var = tk.StringVar()
        self.client_name_var = tk.StringVar()
        self.client_email_var = tk.StringVar()
        self.client_phone_var = tk.StringVar()

        labels = [
            ('Client ID', self.client_id_var),
            ('Name', self.client_name_var),
            ('Email', self.client_email_var),
            ('Phone', self.client_phone_var),
        ]

        for index, (label_text, variable) in enumerate(labels):
            label = ttk.Label(form_frame, text=label_text)
            label.grid(row=index, column=0, sticky='w', padx=8, pady=6)
            entry = ttk.Entry(form_frame, textvariable=variable, width=32)
            entry.grid(row=index, column=1, padx=8, pady=6)
            if label_text == 'Client ID':
                entry.config(state='readonly')

        button_frame = ttk.Frame(form_frame)
        button_frame.grid(row=5, column=0, columnspan=2, pady=10)

        add_button = ttk.Button(button_frame, text='Add Client', command=self.add_client)
        add_button.grid(row=0, column=0, padx=6)
        update_button = ttk.Button(button_frame, text='Update Client', command=self.update_client)
        update_button.grid(row=0, column=1, padx=6)
        delete_button = ttk.Button(button_frame, text='Delete Client', command=self.delete_client)
        delete_button.grid(row=0, column=2, padx=6)
        clear_button = ttk.Button(button_frame, text='Clear Form', command=self.clear_client_form)
        clear_button.grid(row=0, column=3, padx=6)

        table_frame = ttk.Frame(self.client_tab)
        table_frame.pack(side='right', fill='both', expand=True, padx=12, pady=12)

        columns = ('CID', 'Name', 'Email', 'Phone')
        self.clients_tree = ttk.Treeview(table_frame, columns=columns, show='headings', selectmode='browse')
        for col in columns:
            self.clients_tree.heading(col, text=col)
            self.clients_tree.column(col, minwidth=90, width=220, anchor='center')
        self.clients_tree.pack(fill='both', expand=True, side='left')
        self.clients_tree.bind('<<TreeviewSelect>>', self.on_client_select)

        scrollbar = ttk.Scrollbar(table_frame, orient='vertical', command=self.clients_tree.yview)
        self.clients_tree.configure(yscroll=scrollbar.set)
        scrollbar.pack(side='right', fill='y')

    def build_invoice_tab(self):
        top_frame = ttk.LabelFrame(self.invoice_tab, text='Client Search')
        top_frame.pack(fill='x', padx=12, pady=12)

        self.search_id_var = tk.StringVar()
        self.search_email_var = tk.StringVar()
        self.search_phone_var = tk.StringVar()

        ttk.Label(top_frame, text='Client ID').grid(row=0, column=0, padx=8, pady=6, sticky='w')
        ttk.Entry(top_frame, textvariable=self.search_id_var, width=20).grid(row=0, column=1, padx=8, pady=6)
        ttk.Label(top_frame, text='Email').grid(row=0, column=2, padx=8, pady=6, sticky='w')
        ttk.Entry(top_frame, textvariable=self.search_email_var, width=28).grid(row=0, column=3, padx=8, pady=6)
        ttk.Label(top_frame, text='Phone').grid(row=0, column=4, padx=8, pady=6, sticky='w')
        ttk.Entry(top_frame, textvariable=self.search_phone_var, width=20).grid(row=0, column=5, padx=8, pady=6)
        ttk.Button(top_frame, text='Load Client', command=self.search_invoice_client).grid(row=0, column=6, padx=8, pady=6)

        client_info_frame = ttk.LabelFrame(self.invoice_tab, text='Selected Client')
        client_info_frame.pack(fill='x', padx=12, pady=6)

        self.selected_client_label = ttk.Label(client_info_frame, text='No client selected.', anchor='w')
        self.selected_client_label.pack(fill='x', padx=10, pady=8)

        service_frame = ttk.LabelFrame(self.invoice_tab, text='Invoice Services')
        service_frame.pack(fill='both', expand=True, padx=12, pady=6)

        self.service_description_var = tk.StringVar()
        self.service_cost_var = tk.StringVar()

        ttk.Label(service_frame, text='Service description').grid(row=0, column=0, padx=8, pady=8, sticky='w')
        ttk.Entry(service_frame, textvariable=self.service_description_var, width=50).grid(row=0, column=1, padx=8, pady=8, sticky='w')
        ttk.Label(service_frame, text='Cost').grid(row=0, column=2, padx=8, pady=8, sticky='w')
        ttk.Entry(service_frame, textvariable=self.service_cost_var, width=18).grid(row=0, column=3, padx=8, pady=8, sticky='w')
        ttk.Button(service_frame, text='Add Service', command=self.add_service).grid(row=0, column=4, padx=8, pady=8)

        columns = ('Description', 'Cost')
        self.services_tree = ttk.Treeview(service_frame, columns=columns, show='headings', height=8)
        self.services_tree.heading('Description', text='Description')
        self.services_tree.heading('Cost', text='Cost')
        self.services_tree.column('Description', minwidth=180, width=560)
        self.services_tree.column('Cost', minwidth=100, width=140, anchor='center')
        self.services_tree.grid(row=1, column=0, columnspan=5, padx=8, pady=8, sticky='nsew')

        service_frame.rowconfigure(1, weight=1)
        service_frame.columnconfigure(1, weight=1)

        bottom_frame = ttk.Frame(self.invoice_tab)
        bottom_frame.pack(fill='x', padx=12, pady=10)

        ttk.Button(bottom_frame, text='Remove Service', command=self.remove_selected_service).grid(row=0, column=0, padx=8)
        ttk.Button(bottom_frame, text='Clear Services', command=self.clear_services).grid(row=0, column=1, padx=8)

        ttk.Label(bottom_frame, text='Invoice Number').grid(row=1, column=0, padx=8, pady=8, sticky='w')
        self.invoice_number_var = tk.StringVar(value=datetime.datetime.now().strftime('%Y%m%d%H%M%S'))
        ttk.Entry(bottom_frame, textvariable=self.invoice_number_var, width=30).grid(row=1, column=1, padx=8, pady=8, sticky='w')

        ttk.Label(bottom_frame, text='Logo PNG').grid(row=2, column=0, padx=8, pady=8, sticky='w')
        self.logo_path_var = tk.StringVar(value=DEFAULT_LOGO_PATH)
        ttk.Entry(bottom_frame, textvariable=self.logo_path_var, width=60).grid(row=2, column=1, padx=8, pady=8, sticky='w')
        ttk.Button(bottom_frame, text='Browse', command=self.browse_logo).grid(row=2, column=2, padx=8, pady=8)

        ttk.Label(bottom_frame, text='Signature PNG').grid(row=3, column=0, padx=8, pady=8, sticky='w')
        self.signature_path_var = tk.StringVar(value=DEFAULT_SIGNATURE_PATH)
        ttk.Entry(bottom_frame, textvariable=self.signature_path_var, width=60).grid(row=3, column=1, padx=8, pady=8, sticky='w')
        ttk.Button(bottom_frame, text='Browse', command=self.browse_signature).grid(row=3, column=2, padx=8, pady=8)

        self.total_label = ttk.Label(bottom_frame, text='Total: ₹0.00', font=('Segoe UI', 11, 'bold'))
        self.total_label.grid(row=4, column=0, columnspan=2, padx=8, pady=10, sticky='w')

        ttk.Button(bottom_frame, text='Preview Invoice', command=self.preview_invoice).grid(row=4, column=1, padx=8, pady=10)
        ttk.Button(bottom_frame, text='Generate Invoice', command=self.generate_invoice).grid(row=4, column=2, padx=8, pady=10)

    def add_client(self):
        name = self.client_name_var.get().strip()
        email = self.client_email_var.get().strip()
        phone = self.client_phone_var.get().strip()
        if not name or not email or not phone:
            messagebox.showwarning('Validation error', 'Name, email, and phone are required.')
            return
        try:
            self.database.add_client(name, email, phone)
            messagebox.showinfo('Success', 'Client added successfully.')
            self.load_client_table()
            self.clear_client_form()
        except Exception as exc:
            logging.exception('Failed to add client')
            messagebox.showerror('Error', f'Unable to add client: {exc}')

    def update_client(self):
        client_id = self.client_id_var.get().strip()
        if not client_id:
            messagebox.showwarning('Validation error', 'Select a client from the list first.')
            return
        name = self.client_name_var.get().strip()
        email = self.client_email_var.get().strip()
        phone = self.client_phone_var.get().strip()
        if not name or not email or not phone:
            messagebox.showwarning('Validation error', 'Name, email, and phone are required.')
            return
        try:
            self.database.update_client(client_id, name, email, phone)
            messagebox.showinfo('Success', 'Client updated successfully.')
            self.load_client_table()
        except Exception as exc:
            logging.exception('Failed to update client')
            messagebox.showerror('Error', f'Unable to update client: {exc}')

    def delete_client(self):
        client_id = self.client_id_var.get().strip()
        if not client_id:
            messagebox.showwarning('Validation error', 'Select a client from the list first.')
            return
        if not messagebox.askyesno('Confirm delete', 'Delete selected client?'):
            return
        try:
            self.database.delete_client(client_id)
            messagebox.showinfo('Success', 'Client deleted successfully.')
            self.load_client_table()
            self.clear_client_form()
        except Exception as exc:
            logging.exception('Failed to delete client')
            messagebox.showerror('Error', f'Unable to delete client: {exc}')

    def clear_client_form(self):
        self.client_id_var.set('')
        self.client_name_var.set('')
        self.client_email_var.set('')
        self.client_phone_var.set('')

    def load_client_table(self):
        for item in self.clients_tree.get_children():
            self.clients_tree.delete(item)
        try:
            for row in self.database.fetch_clients():
                self.clients_tree.insert('', 'end', values=row)
        except Exception as exc:
            logging.exception('Failed to load clients')
            messagebox.showerror('Error', f'Unable to load clients: {exc}')

    def on_client_select(self, event):
        selected = self.clients_tree.selection()
        if not selected:
            return
        values = self.clients_tree.item(selected[0], 'values')
        self.client_id_var.set(values[0])
        self.client_name_var.set(values[1])
        self.client_email_var.set(values[2])
        self.client_phone_var.set(values[3])

    def build_preview_tab(self):
        preview_frame = ttk.Frame(self.preview_tab)
        preview_frame.pack(fill='both', expand=True, padx=12, pady=12)

        self.preview_canvas = tk.Canvas(preview_frame, bg='white')
        self.preview_canvas.pack(fill='both', expand=True, side='left')

        scrollbar = ttk.Scrollbar(preview_frame, orient='vertical', command=self.preview_canvas.yview)
        self.preview_canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right', fill='y')

    def build_billing_tab(self):
        top_frame = ttk.LabelFrame(self.billing_tab, text='Billing Records')
        top_frame.pack(fill='x', padx=12, pady=12)

        ttk.Button(top_frame, text='Refresh', command=self.load_billing_table).pack(side='left', padx=8)
        ttk.Button(top_frame, text='Mark as Paid', command=self.mark_invoice_paid).pack(side='left', padx=8)
        ttk.Button(top_frame, text='Mark as Unpaid', command=self.mark_invoice_unpaid).pack(side='left', padx=8)
        ttk.Button(top_frame, text='Delete Invoice', command=self.delete_billing_invoice).pack(side='left', padx=8)

        info_frame = ttk.LabelFrame(self.billing_tab, text='Summary')
        info_frame.pack(fill='x', padx=12, pady=6)

        self.billing_summary_label = ttk.Label(info_frame, text='Total: ₹0 | Paid: ₹0 | Unpaid: ₹0', anchor='w')
        self.billing_summary_label.pack(fill='x', padx=10, pady=8)

        table_frame = ttk.Frame(self.billing_tab)
        table_frame.pack(fill='both', expand=True, padx=12, pady=12)

        columns = ('Invoice #', 'Name', 'Date', 'Amount', 'Paid', 'Payment Date')
        self.billing_tree = ttk.Treeview(table_frame, columns=columns, show='headings', selectmode='browse')
        for col in columns:
            self.billing_tree.heading(col, text=col)
            width = 120 if col in ('Invoice #', 'Name') else 100
            self.billing_tree.column(col, minwidth=80, width=width, anchor='center')
        self.billing_tree.pack(fill='both', expand=True, side='left')
        self.billing_tree.bind('<<TreeviewSelect>>', self.on_billing_select)

        scrollbar = ttk.Scrollbar(table_frame, orient='vertical', command=self.billing_tree.yview)
        self.billing_tree.configure(yscroll=scrollbar.set)
        scrollbar.pack(side='right', fill='y')

    def load_billing_table(self):
        for item in self.billing_tree.get_children():
            self.billing_tree.delete(item)
        try:
            invoices = self.billing_manager.read_all_invoices()
            for invoice in invoices:
                self.billing_tree.insert('', 'end', values=invoice)
            self.update_billing_summary()
        except Exception as exc:
            logging.exception('Failed to load billing records')
            messagebox.showerror('Error', f'Unable to load billing records: {exc}')

    def update_billing_summary(self):
        total = self.billing_manager.get_total_amount()
        paid = self.billing_manager.get_paid_amount()
        unpaid = self.billing_manager.get_unpaid_amount()
        self.billing_summary_label.config(text=f'Total: ₹{total:,.2f} | Paid: ₹{paid:,.2f} | Unpaid: ₹{unpaid:,.2f}')

    def on_billing_select(self, event):
        selected = self.billing_tree.selection()
        if not selected:
            return
        self.selected_invoice = self.billing_tree.item(selected[0], 'values')

    def mark_invoice_paid(self):
        if not hasattr(self, 'selected_invoice') or not self.selected_invoice:
            messagebox.showwarning('Selection error', 'Select an invoice to mark as paid.')
            return
        invoice_no = self.selected_invoice[0]
        if self.billing_manager.mark_as_paid(invoice_no):
            messagebox.showinfo('Success', f'Invoice {invoice_no} marked as paid.')
            self.load_billing_table()
        else:
            messagebox.showerror('Error', f'Failed to mark invoice {invoice_no} as paid.')

    def mark_invoice_unpaid(self):
        if not hasattr(self, 'selected_invoice') or not self.selected_invoice:
            messagebox.showwarning('Selection error', 'Select an invoice to mark as unpaid.')
            return
        invoice_no = self.selected_invoice[0]
        if self.billing_manager.mark_as_unpaid(invoice_no):
            messagebox.showinfo('Success', f'Invoice {invoice_no} marked as unpaid.')
            self.load_billing_table()
        else:
            messagebox.showerror('Error', f'Failed to mark invoice {invoice_no} as unpaid.')

    def delete_billing_invoice(self):
        if not hasattr(self, 'selected_invoice') or not self.selected_invoice:
            messagebox.showwarning('Selection error', 'Select an invoice to delete.')
            return
        invoice_no = self.selected_invoice[0]
        if not messagebox.askyesno('Confirm delete', f'Delete invoice {invoice_no}?'):
            return
        if self.billing_manager.delete_invoice(invoice_no):
            messagebox.showinfo('Success', f'Invoice {invoice_no} deleted.')
            self.load_billing_table()
        else:
            messagebox.showerror('Error', f'Failed to delete invoice {invoice_no}.')

    def search_invoice_client(self):
        client_id = self.search_id_var.get().strip() or None
        email = self.search_email_var.get().strip() or None
        phone = self.search_phone_var.get().strip() or None
        if client_id:
            try:
                client_id = int(client_id)
            except ValueError:
                messagebox.showwarning('Validation error', 'Client ID must be numeric.')
                return
        client = self.database.search_client(client_id, email, phone)
        if not client:
            messagebox.showinfo('Not found', 'No matching client found.')
            self.current_client = None
            self.selected_client_label.config(text='No client selected.')
            return
        self.current_client = {
            'id': client[0],
            'name': client[1],
            'email': client[2],
            'phone': client[3],
            'address': '',
        }
        self.selected_client_label.config(
            text=f"Client: {client[1]} | Email: {client[2]} | Phone: {client[3]}"
        )

    def add_service(self):
        description = self.service_description_var.get().strip()
        cost_text = self.service_cost_var.get().strip()
        if not description or not cost_text:
            messagebox.showwarning('Validation error', 'Service description and cost are required.')
            return
        try:
            cost = float(cost_text)
        except ValueError:
            messagebox.showwarning('Validation error', 'Cost must be a number.')
            return
        self.services.append({'description': description, 'cost': cost})
        self.services_tree.insert('', 'end', values=(description, f'₹{cost:,.2f}'))
        self.service_description_var.set('')
        self.service_cost_var.set('')
        self.update_total()

    def remove_selected_service(self):
        selected = self.services_tree.selection()
        if not selected:
            return
        index = self.services_tree.index(selected[0])
        self.services_tree.delete(selected[0])
        del self.services[index]
        self.update_total()

    def clear_services(self):
        for item in self.services_tree.get_children():
            self.services_tree.delete(item)
        self.services.clear()
        self.update_total()

    def update_total(self):
        total = sum(item['cost'] for item in self.services)
        self.total_label.config(text=f'Total: ₹{total:,.2f}')

    def browse_logo(self):
        path = filedialog.askopenfilename(
            title='Select logo PNG',
            filetypes=[('PNG Images', '*.png'), ('All Files', '*.*')],
            initialdir=BASE_DIR,
        )
        if path:
            self.logo_path_var.set(path)
            self.logo_path = path

    def browse_signature(self):
        path = filedialog.askopenfilename(
            title='Select signature PNG',
            filetypes=[('PNG Images', '*.png'), ('All Files', '*.*')],
            initialdir=BASE_DIR,
        )
        if path:
            self.signature_path_var.set(path)
            self.signature_path = path

    def preview_invoice(self):
        if not self.current_client:
            messagebox.showwarning('Validation error', 'Load a client before previewing an invoice.')
            return
        if not self.services:
            messagebox.showwarning('Validation error', 'Add at least one service to the invoice.')
            return

        invoice_number = self.invoice_number_var.get().strip() or 'preview'
        logo_path = self.logo_path_var.get().strip() or DEFAULT_LOGO_PATH
        if logo_path and not os.path.exists(logo_path):
            messagebox.showwarning('Logo missing', 'Logo file not found. Preview will show invoice without a logo.')
            logo_path = None

        signature_path = self.signature_path_var.get().strip() or DEFAULT_SIGNATURE_PATH
        if signature_path and not os.path.exists(signature_path):
            messagebox.showwarning('Signature missing', 'Signature file not found. Preview will show a placeholder signature.')
            signature_path = DEFAULT_SIGNATURE_PATH

        with tempfile.TemporaryDirectory() as tmp_dir:
            try:
                image_path, _ = self.invoice_generator.create_invoice_image(
                    self.current_client,
                    self.services,
                    invoice_number,
                    logo_path=logo_path,
                    signature_path=signature_path,
                    output_dir=tmp_dir,
                )
                image = Image.open(image_path)
                self.preview_image = ImageTk.PhotoImage(image)
                self.preview_canvas.delete('all')
                self.preview_canvas.create_image(0, 0, anchor='nw', image=self.preview_image)
                self.preview_canvas.config(scrollregion=self.preview_canvas.bbox('all'))
                self.preview_tab.master.select(self.preview_tab)
            except Exception as exc:
                logging.exception('Failed to create preview')
                messagebox.showerror('Error', f'Unable to preview invoice: {exc}')

    def generate_invoice(self):
        if not self.current_client:
            messagebox.showwarning('Validation error', 'Load a client before generating an invoice.')
            return
        if not self.services:
            messagebox.showwarning('Validation error', 'Add at least one service to the invoice.')
            return

        invoice_number = self.invoice_number_var.get().strip()
        if not invoice_number:
            messagebox.showwarning('Validation error', 'Invoice number is required.')
            return

        logo_path = self.logo_path_var.get().strip() or DEFAULT_LOGO_PATH
        if logo_path and not os.path.exists(logo_path):
            messagebox.showwarning('Logo missing', 'Logo file not found. Invoice will be generated without a logo.')
            logo_path = None

        signature_path = self.signature_path_var.get().strip() or DEFAULT_SIGNATURE_PATH
        if signature_path and not os.path.exists(signature_path):
            messagebox.showwarning('Signature missing', 'Signature file not found. A placeholder will be used.')
            signature_path = DEFAULT_SIGNATURE_PATH

        output_dir = os.path.join(BASE_DIR, 'INVOICE', 'output')
        try:
            image_path, pdf_path = self.invoice_generator.create_invoice_image(
                self.current_client,
                self.services,
                invoice_number,
                logo_path=logo_path,
                signature_path=signature_path,
                output_dir=output_dir,
            )
            messagebox.showinfo('Invoice generated', f'Invoice image and PDF created:\n{image_path}\n{pdf_path}')
            total_cost = sum(service['cost'] for service in self.services)
            self.billing_manager.create_invoice(
                invoice_number,
                self.current_client['name'],
                total_cost
            )
            messagebox.showinfo('Success', 'Invoice saved to database.')
        except Exception as exc:
            logging.exception('Failed to generate invoice')
            messagebox.showerror('Error', f'Unable to generate invoice: {exc}')


if __name__ == '__main__':
    app = App()
    app.mainloop()
