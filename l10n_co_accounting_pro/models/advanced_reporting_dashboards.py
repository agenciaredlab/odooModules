# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
import json


class FinancialDashboard(models.Model):
    """Dashboard Financiero Interactivo"""
    _name = 'l10n_co.financial.dashboard'
    _description = 'Dashboard Financiero'
    _order = 'create_date desc'
    
    name = fields.Char('Nombre del Dashboard', required=True)
    user_id = fields.Many2one('res.users', 'Usuario', default=lambda self: self.env.user)
    is_default = fields.Boolean('Dashboard por Defecto')
    
    # Configuración de período
    date_from = fields.Date('Desde', required=True, default=lambda self: fields.Date.today().replace(day=1))
    date_to = fields.Date('Hasta', required=True, default=fields.Date.today)
    
    # KPIs principales
    total_revenue = fields.Monetary('Ingresos Totales', currency_field='currency_id',
                                     compute='_compute_kpis', store=True)
    total_expenses = fields.Monetary('Gastos Totales', currency_field='currency_id',
                                      compute='_compute_kpis', store=True)
    net_profit = fields.Monetary('Utilidad Neta', currency_field='currency_id',
                                  compute='_compute_kpis', store=True)
    profit_margin = fields.Float('Margen de Utilidad %', compute='_compute_kpis', store=True)
    
    # Cartera
    accounts_receivable = fields.Monetary('Cuentas por Cobrar', currency_field='currency_id',
                                           compute='_compute_kpis', store=True)
    accounts_payable = fields.Monetary('Cuentas por Pagar', currency_field='currency_id',
                                        compute='_compute_kpis', store=True)
    overdue_invoices = fields.Monetary('Facturas Vencidas', currency_field='currency_id',
                                        compute='_compute_kpis', store=True)
    
    # Comparación con período anterior
    revenue_growth = fields.Float('Crecimiento Ingresos %', compute='_compute_growth')
    expense_growth = fields.Float('Crecimiento Gastos %', compute='_compute_growth')
    
    # Gráficos (datos JSON)
    revenue_chart_data = fields.Text('Datos Gráfico Ingresos', compute='_compute_charts')
    expense_chart_data = fields.Text('Datos Gráfico Gastos', compute='_compute_charts')
    cash_flow_chart_data = fields.Text('Datos Flujo de Caja', compute='_compute_charts')
    
    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)
    
    @api.depends('date_from', 'date_to')
    def _compute_kpis(self):
        for dashboard in self:
            # Ingresos
            revenue_invoices = self.env['account.move'].search([
                ('move_type', '=', 'out_invoice'),
                ('state', '=', 'posted'),
                ('invoice_date', '>=', dashboard.date_from),
                ('invoice_date', '<=', dashboard.date_to),
            ])
            dashboard.total_revenue = sum(revenue_invoices.mapped('amount_total'))
            
            # Gastos
            expense_invoices = self.env['account.move'].search([
                ('move_type', '=', 'in_invoice'),
                ('state', '=', 'posted'),
                ('invoice_date', '>=', dashboard.date_from),
                ('invoice_date', '<=', dashboard.date_to),
            ])
            dashboard.total_expenses = sum(expense_invoices.mapped('amount_total'))
            
            # Utilidad
            dashboard.net_profit = dashboard.total_revenue - dashboard.total_expenses
            dashboard.profit_margin = (dashboard.net_profit / dashboard.total_revenue * 100) if dashboard.total_revenue > 0 else 0
            
            # Cuentas por cobrar
            receivable_invoices = self.env['account.move'].search([
                ('move_type', '=', 'out_invoice'),
                ('state', '=', 'posted'),
                ('payment_state', 'in', ['not_paid', 'partial']),
            ])
            dashboard.accounts_receivable = sum(receivable_invoices.mapped('amount_residual'))
            
            # Cuentas por pagar
            payable_invoices = self.env['account.move'].search([
                ('move_type', '=', 'in_invoice'),
                ('state', '=', 'posted'),
                ('payment_state', 'in', ['not_paid', 'partial']),
            ])
            dashboard.accounts_payable = sum(payable_invoices.mapped('amount_residual'))
            
            # Facturas vencidas
            today = fields.Date.today()
            overdue = receivable_invoices.filtered(lambda inv: inv.invoice_date_due and inv.invoice_date_due < today)
            dashboard.overdue_invoices = sum(overdue.mapped('amount_residual'))
    
    @api.depends('date_from', 'date_to', 'total_revenue', 'total_expenses')
    def _compute_growth(self):
        for dashboard in self:
            # Calcular período anterior
            delta = dashboard.date_to - dashboard.date_from
            prev_from = dashboard.date_from - delta - timedelta(days=1)
            prev_to = dashboard.date_from - timedelta(days=1)
            
            # Ingresos período anterior
            prev_revenue_invoices = self.env['account.move'].search([
                ('move_type', '=', 'out_invoice'),
                ('state', '=', 'posted'),
                ('invoice_date', '>=', prev_from),
                ('invoice_date', '<=', prev_to),
            ])
            prev_revenue = sum(prev_revenue_invoices.mapped('amount_total'))
            
            # Gastos período anterior
            prev_expense_invoices = self.env['account.move'].search([
                ('move_type', '=', 'in_invoice'),
                ('state', '=', 'posted'),
                ('invoice_date', '>=', prev_from),
                ('invoice_date', '<=', prev_to),
            ])
            prev_expenses = sum(prev_expense_invoices.mapped('amount_total'))
            
            # Calcular crecimiento
            dashboard.revenue_growth = ((dashboard.total_revenue - prev_revenue) / prev_revenue * 100) if prev_revenue > 0 else 0
            dashboard.expense_growth = ((dashboard.total_expenses - prev_expenses) / prev_expenses * 100) if prev_expenses > 0 else 0
    
    @api.depends('date_from', 'date_to')
    def _compute_charts(self):
        for dashboard in self:
            # Datos para gráfico de ingresos mensuales
            revenue_data = []
            current_date = dashboard.date_from
            while current_date <= dashboard.date_to:
                month_end = current_date + relativedelta(day=31)
                if month_end > dashboard.date_to:
                    month_end = dashboard.date_to
                
                invoices = self.env['account.move'].search([
                    ('move_type', '=', 'out_invoice'),
                    ('state', '=', 'posted'),
                    ('invoice_date', '>=', current_date),
                    ('invoice_date', '<=', month_end),
                ])
                
                revenue_data.append({
                    'month': current_date.strftime('%B %Y'),
                    'value': sum(invoices.mapped('amount_total'))
                })
                
                current_date = month_end + timedelta(days=1)
            
            dashboard.revenue_chart_data = json.dumps(revenue_data)
            dashboard.expense_chart_data = json.dumps([])  # Similar para gastos
            dashboard.cash_flow_chart_data = json.dumps([])  # Similar para flujo de caja


class CustomReport(models.Model):
    """Reportes Personalizados"""
    _name = 'l10n_co.custom.report'
    _description = 'Reporte Personalizado'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name'
    
    name = fields.Char('Nombre del Reporte', required=True, tracking=True)
    description = fields.Text('Descripción')
    
    report_type = fields.Selection([
        ('balance_sheet', 'Balance General'),
        ('income_statement', 'Estado de Resultados'),
        ('cash_flow', 'Flujo de Caja'),
        ('aged_receivable', 'Antigüedad de Cartera'),
        ('aged_payable', 'Antigüedad de Proveedores'),
        ('sales_by_product', 'Ventas por Producto'),
        ('sales_by_customer', 'Ventas por Cliente'),
        ('expense_analysis', 'Análisis de Gastos'),
        ('custom', 'Personalizado'),
    ], string='Tipo de Reporte', required=True, default='custom')
    
    # Filtros
    date_from = fields.Date('Fecha Inicio')
    date_to = fields.Date('Fecha Fin')
    partner_ids = fields.Many2many('res.partner', string='Clientes/Proveedores')
    product_ids = fields.Many2many('product.product', string='Productos')
    cost_center_ids = fields.Many2many('l10n_co.cost.center', string='Centros de Costos')
    
    # Configuración
    group_by = fields.Selection([
        ('partner', 'Cliente/Proveedor'),
        ('product', 'Producto'),
        ('category', 'Categoría'),
        ('month', 'Mes'),
        ('cost_center', 'Centro de Costos'),
    ], string='Agrupar por')
    
    sort_by = fields.Selection([
        ('date', 'Fecha'),
        ('amount', 'Monto'),
        ('name', 'Nombre'),
    ], string='Ordenar por', default='date')
    
    # Campos a mostrar
    show_details = fields.Boolean('Mostrar Detalles', default=True)
    show_totals = fields.Boolean('Mostrar Totales', default=True)
    show_percentages = fields.Boolean('Mostrar Porcentajes', default=False)
    
    # Formato de salida
    output_format = fields.Selection([
        ('pdf', 'PDF'),
        ('xlsx', 'Excel'),
        ('csv', 'CSV'),
    ], string='Formato de Salida', default='pdf')
    
    # Usuario y permisos
    user_id = fields.Many2one('res.users', 'Creado por', default=lambda self: self.env.user, readonly=True)
    is_public = fields.Boolean('Reporte Público', default=False,
                                 help='Si es público, todos los usuarios pueden verlo')
    
    # Ejecuciones programadas
    is_scheduled = fields.Boolean('Programar Ejecución')
    schedule_frequency = fields.Selection([
        ('daily', 'Diario'),
        ('weekly', 'Semanal'),
        ('monthly', 'Mensual'),
    ], string='Frecuencia')
    
    send_email = fields.Boolean('Enviar por Email')
    email_recipients = fields.Char('Destinatarios Email')
    
    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company)
    
    def action_generate_report(self):
        """Generar el reporte"""
        self.ensure_one()
        
        if self.report_type == 'balance_sheet':
            return self._generate_balance_sheet()
        elif self.report_type == 'income_statement':
            return self._generate_income_statement()
        elif self.report_type == 'cash_flow':
            return self._generate_cash_flow()
        elif self.report_type == 'aged_receivable':
            return self._generate_aged_receivable()
        elif self.report_type == 'sales_by_product':
            return self._generate_sales_by_product()
        elif self.report_type == 'sales_by_customer':
            return self._generate_sales_by_customer()
        
        return True
    
    def _generate_balance_sheet(self):
        """Generar Balance General"""
        self.ensure_one()

        # Obtener cuentas del balance
        asset_accounts = self.env['account.account'].search([('account_type', 'in', ['asset_receivable', 'asset_cash', 'asset_current', 'asset_non_current', 'asset_prepayments', 'asset_fixed'])])
        liability_accounts = self.env['account.account'].search([('account_type', 'in', ['liability_payable', 'liability_credit_card', 'liability_current', 'liability_non_current'])])
        equity_accounts = self.env['account.account'].search([('account_type', '=', 'equity')])

        data = {
            'report_name': 'Balance General',
            'date_to': self.date_to,
            'assets': [],
            'liabilities': [],
            'equity': [],
        }

        # Calcular balances
        for account in asset_accounts:
            balance = self._get_account_balance(account, self.date_to)
            if balance != 0:
                data['assets'].append({'name': account.name, 'code': account.code, 'balance': balance})

        for account in liability_accounts:
            balance = self._get_account_balance(account, self.date_to)
            if balance != 0:
                data['liabilities'].append({'name': account.name, 'code': account.code, 'balance': balance})

        for account in equity_accounts:
            balance = self._get_account_balance(account, self.date_to)
            if balance != 0:
                data['equity'].append({'name': account.name, 'code': account.code, 'balance': balance})

        return self._render_report_pdf(data)

    def _generate_income_statement(self):
        """Generar Estado de Resultados"""
        self.ensure_one()

        # Obtener cuentas de ingresos y gastos
        income_accounts = self.env['account.account'].search([('account_type', 'in', ['income', 'income_other'])])
        expense_accounts = self.env['account.account'].search([('account_type', 'in', ['expense', 'expense_depreciation', 'expense_direct_cost'])])

        data = {
            'report_name': 'Estado de Resultados',
            'date_from': self.date_from,
            'date_to': self.date_to,
            'income': [],
            'expenses': [],
        }

        total_income = 0
        for account in income_accounts:
            balance = self._get_account_balance(account, self.date_to, self.date_from)
            if balance != 0:
                data['income'].append({'name': account.name, 'code': account.code, 'balance': balance})
                total_income += balance

        total_expenses = 0
        for account in expense_accounts:
            balance = self._get_account_balance(account, self.date_to, self.date_from)
            if balance != 0:
                data['expenses'].append({'name': account.name, 'code': account.code, 'balance': balance})
                total_expenses += balance

        data['total_income'] = total_income
        data['total_expenses'] = total_expenses
        data['net_profit'] = total_income - total_expenses

        return self._render_report_pdf(data)

    def _generate_cash_flow(self):
        """Generar Flujo de Caja"""
        self.ensure_one()

        # Obtener movimientos de efectivo
        cash_accounts = self.env['account.account'].search([('account_type', '=', 'asset_cash')])

        data = {
            'report_name': 'Flujo de Caja',
            'date_from': self.date_from,
            'date_to': self.date_to,
            'operations': [],
            'investments': [],
            'financing': [],
        }

        # Calcular flujos por categoría
        for account in cash_accounts:
            moves = self.env['account.move.line'].search([
                ('account_id', '=', account.id),
                ('date', '>=', self.date_from),
                ('date', '<=', self.date_to),
                ('parent_state', '=', 'posted'),
            ])

            for move in moves:
                category = self._classify_cash_flow(move)
                data[category].append({
                    'date': move.date,
                    'name': move.name,
                    'debit': move.debit,
                    'credit': move.credit,
                    'balance': move.debit - move.credit,
                })

        return self._render_report_pdf(data)

    def _generate_aged_receivable(self):
        """Generar Antigüedad de Cartera"""
        self.ensure_one()

        # Obtener facturas pendientes
        invoices = self.env['account.move'].search([
            ('move_type', '=', 'out_invoice'),
            ('state', '=', 'posted'),
            ('payment_state', 'in', ['not_paid', 'partial']),
        ])

        data = {
            'report_name': 'Antigüedad de Cartera',
            'date': self.date_to or fields.Date.today(),
            'periods': {
                'current': [],
                '1-30': [],
                '31-60': [],
                '61-90': [],
                '90+': [],
            }
        }

        today = self.date_to or fields.Date.today()

        for invoice in invoices:
            if not invoice.invoice_date_due:
                continue

            days_overdue = (today - invoice.invoice_date_due).days
            invoice_data = {
                'partner': invoice.partner_id.name,
                'invoice': invoice.name,
                'date': invoice.invoice_date,
                'due_date': invoice.invoice_date_due,
                'amount': invoice.amount_residual,
                'days': days_overdue,
            }

            if days_overdue <= 0:
                data['periods']['current'].append(invoice_data)
            elif days_overdue <= 30:
                data['periods']['1-30'].append(invoice_data)
            elif days_overdue <= 60:
                data['periods']['31-60'].append(invoice_data)
            elif days_overdue <= 90:
                data['periods']['61-90'].append(invoice_data)
            else:
                data['periods']['90+'].append(invoice_data)

        return self._render_report_pdf(data)

    def _generate_sales_by_product(self):
        """Generar Ventas por Producto"""
        self.ensure_one()

        # Obtener líneas de factura
        invoice_lines = self.env['account.move.line'].search([
            ('move_id.move_type', '=', 'out_invoice'),
            ('move_id.state', '=', 'posted'),
            ('move_id.invoice_date', '>=', self.date_from),
            ('move_id.invoice_date', '<=', self.date_to),
            ('product_id', '!=', False),
        ])

        # Agrupar por producto
        products_data = {}
        for line in invoice_lines:
            product = line.product_id
            if product.id not in products_data:
                products_data[product.id] = {
                    'name': product.name,
                    'code': product.default_code or '',
                    'quantity': 0,
                    'amount': 0,
                }

            products_data[product.id]['quantity'] += line.quantity
            products_data[product.id]['amount'] += line.price_subtotal

        # Ordenar por monto
        sorted_products = sorted(products_data.values(), key=lambda x: x['amount'], reverse=True)

        data = {
            'report_name': 'Ventas por Producto',
            'date_from': self.date_from,
            'date_to': self.date_to,
            'products': sorted_products,
            'total': sum(p['amount'] for p in sorted_products),
        }

        return self._render_report_pdf(data)

    def _generate_sales_by_customer(self):
        """Generar Ventas por Cliente"""
        self.ensure_one()

        # Obtener facturas
        invoices = self.env['account.move'].search([
            ('move_type', '=', 'out_invoice'),
            ('state', '=', 'posted'),
            ('invoice_date', '>=', self.date_from),
            ('invoice_date', '<=', self.date_to),
        ])

        # Agrupar por cliente
        customers_data = {}
        for invoice in invoices:
            partner = invoice.partner_id
            if partner.id not in customers_data:
                customers_data[partner.id] = {
                    'name': partner.name,
                    'vat': partner.vat or '',
                    'invoices': 0,
                    'amount': 0,
                }

            customers_data[partner.id]['invoices'] += 1
            customers_data[partner.id]['amount'] += invoice.amount_total

        # Ordenar por monto
        sorted_customers = sorted(customers_data.values(), key=lambda x: x['amount'], reverse=True)

        data = {
            'report_name': 'Ventas por Cliente',
            'date_from': self.date_from,
            'date_to': self.date_to,
            'customers': sorted_customers,
            'total': sum(c['amount'] for c in sorted_customers),
        }

        return self._render_report_pdf(data)

    def _get_account_balance(self, account, date_to, date_from=None):
        """Obtener balance de una cuenta"""
        domain = [
            ('account_id', '=', account.id),
            ('date', '<=', date_to),
            ('parent_state', '=', 'posted'),
        ]

        if date_from:
            domain.append(('date', '>=', date_from))

        lines = self.env['account.move.line'].search(domain)
        balance = sum(lines.mapped('debit')) - sum(lines.mapped('credit'))

        return balance

    def _classify_cash_flow(self, move_line):
        """Clasificar movimiento en categoría de flujo de caja"""
        # Operación: ventas, compras, nómina
        # Inversión: compra de activos
        # Financiación: préstamos, aportes de capital

        # Lógica simplificada
        if move_line.account_id.account_type in ['income', 'expense']:
            return 'operations'
        elif 'asset_fixed' in move_line.account_id.account_type:
            return 'investments'
        else:
            return 'financing'

    def _render_report_pdf(self, data):
        """Renderizar reporte en PDF"""
        # Aquí se integraría con el sistema de reportes Qweb de Odoo
        # Por ahora retornamos una acción de ventana
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'l10n_co.custom.report',
            'view_mode': 'form',
            'res_id': self.id,
            'target': 'current',
        }


class ReportSchedule(models.Model):
    """Programación de Reportes Automáticos"""
    _name = 'l10n_co.report.schedule'
    _description = 'Programación de Reportes'
    _order = 'next_execution_date'
    
    name = fields.Char('Nombre', required=True)
    report_id = fields.Many2one('l10n_co.custom.report', 'Reporte', required=True)
    
    active = fields.Boolean('Activo', default=True)
    
    frequency = fields.Selection([
        ('daily', 'Diario'),
        ('weekly', 'Semanal'),
        ('monthly', 'Mensual'),
        ('quarterly', 'Trimestral'),
    ], string='Frecuencia', required=True, default='monthly')
    
    day_of_week = fields.Selection([
        ('0', 'Lunes'),
        ('1', 'Martes'),
        ('2', 'Miércoles'),
        ('3', 'Jueves'),
        ('4', 'Viernes'),
        ('5', 'Sábado'),
        ('6', 'Domingo'),
    ], string='Día de la Semana')
    
    day_of_month = fields.Integer('Día del Mes', default=1)
    
    next_execution_date = fields.Datetime('Próxima Ejecución', 
                                           compute='_compute_next_execution', store=True)
    last_execution_date = fields.Datetime('Última Ejecución', readonly=True)
    
    # Destinatarios
    recipient_ids = fields.Many2many('res.users', string='Destinatarios')
    recipient_emails = fields.Char('Emails Adicionales', 
                                    help='Emails separados por coma')
    
    company_id = fields.Many2one('res.company', related='report_id.company_id', store=True)
    
    @api.depends('frequency', 'day_of_week', 'day_of_month', 'last_execution_date')
    def _compute_next_execution(self):
        for schedule in self:
            if not schedule.last_execution_date:
                base_date = fields.Datetime.now()
            else:
                base_date = schedule.last_execution_date
            
            if schedule.frequency == 'daily':
                next_date = base_date + timedelta(days=1)
            elif schedule.frequency == 'weekly':
                next_date = base_date + timedelta(weeks=1)
            elif schedule.frequency == 'monthly':
                next_date = base_date + relativedelta(months=1)
            elif schedule.frequency == 'quarterly':
                next_date = base_date + relativedelta(months=3)
            else:
                next_date = base_date
            
            schedule.next_execution_date = next_date
    
    @api.model
    def _cron_execute_scheduled_reports(self):
        """CRON para ejecutar reportes programados"""
        now = fields.Datetime.now()
        
        schedules = self.search([
            ('active', '=', True),
            ('next_execution_date', '<=', now),
        ])
        
        for schedule in schedules:
            # Generar reporte
            schedule.report_id.action_generate_report()
            
            # Enviar por email
            if schedule.report_id.send_email:
                schedule._send_report_email()
            
            # Actualizar última ejecución
            schedule.last_execution_date = now
        
        return True
    
    def _send_report_email(self):
        """Enviar reporte por email"""
        # Lógica para enviar email
        pass


class DataExport(models.Model):
    """Exportación de Datos"""
    _name = 'l10n_co.data.export'
    _description = 'Exportación de Datos'
    _order = 'create_date desc'
    
    name = fields.Char('Nombre de Exportación', required=True)
    
    export_type = fields.Selection([
        ('invoices', 'Facturas'),
        ('payments', 'Pagos'),
        ('journal_entries', 'Asientos Contables'),
        ('products', 'Productos'),
        ('customers', 'Clientes'),
        ('suppliers', 'Proveedores'),
        ('custom', 'Personalizado'),
    ], string='Tipo de Exportación', required=True, default='invoices')
    
    date_from = fields.Date('Desde')
    date_to = fields.Date('Hasta')
    
    format = fields.Selection([
        ('csv', 'CSV'),
        ('xlsx', 'Excel'),
        ('json', 'JSON'),
        ('xml', 'XML'),
    ], string='Formato', required=True, default='xlsx')
    
    # Archivo generado
    file_name = fields.Char('Nombre del Archivo', readonly=True)
    file_data = fields.Binary('Archivo', readonly=True)
    
    state = fields.Selection([
        ('draft', 'Borrador'),
        ('generating', 'Generando'),
        ('done', 'Completado'),
        ('error', 'Error'),
    ], string='Estado', default='draft')
    
    error_message = fields.Text('Mensaje de Error', readonly=True)
    
    user_id = fields.Many2one('res.users', 'Usuario', default=lambda self: self.env.user, readonly=True)
    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company)
    
    def action_generate_export(self):
        """Generar archivo de exportación"""
        self.ensure_one()
        
        try:
            self.state = 'generating'
            
            if self.export_type == 'invoices':
                self._export_invoices()
            elif self.export_type == 'payments':
                self._export_payments()
            elif self.export_type == 'journal_entries':
                self._export_journal_entries()
            elif self.export_type == 'products':
                self._export_products()
            elif self.export_type == 'customers':
                self._export_customers()
            elif self.export_type == 'suppliers':
                self._export_suppliers()
            
            self.state = 'done'
            
            return {
                'type': 'ir.actions.act_url',
                'url': f'/web/content/l10n_co.data.export/{self.id}/file_data/{self.file_name}?download=true',
                'target': 'new',
            }
            
        except Exception as e:
            self.state = 'error'
            self.error_message = str(e)
            raise UserError(_('Error al generar exportación: %s') % str(e))
    
    def _export_invoices(self):
        """Exportar facturas"""
        import base64
        import io

        # Buscar facturas
        domain = [('move_type', 'in', ['out_invoice', 'in_invoice']), ('state', '=', 'posted')]
        if self.date_from:
            domain.append(('invoice_date', '>=', self.date_from))
        if self.date_to:
            domain.append(('invoice_date', '<=', self.date_to))

        invoices = self.env['account.move'].search(domain)

        # Preparar datos
        headers = ['Número', 'Fecha', 'Cliente/Proveedor', 'NIT', 'Tipo', 'Subtotal', 'IVA', 'Total', 'Estado Pago']
        rows = []

        for inv in invoices:
            rows.append([
                inv.name,
                str(inv.invoice_date),
                inv.partner_id.name,
                inv.partner_id.vat or '',
                'Venta' if inv.move_type == 'out_invoice' else 'Compra',
                inv.amount_untaxed,
                inv.amount_tax,
                inv.amount_total,
                dict(inv._fields['payment_state'].selection).get(inv.payment_state),
            ])

        # Generar archivo según formato
        if self.format == 'csv':
            file_data, file_name = self._generate_csv(headers, rows, 'facturas')
        elif self.format == 'xlsx':
            file_data, file_name = self._generate_xlsx(headers, rows, 'facturas')
        elif self.format == 'json':
            file_data, file_name = self._generate_json(headers, rows, 'facturas')
        elif self.format == 'xml':
            file_data, file_name = self._generate_xml(headers, rows, 'facturas')

        self.file_data = file_data
        self.file_name = file_name

    def _export_payments(self):
        """Exportar pagos"""
        import base64

        # Buscar pagos
        domain = [('payment_type', 'in', ['inbound', 'outbound'])]
        if self.date_from:
            domain.append(('date', '>=', self.date_from))
        if self.date_to:
            domain.append(('date', '<=', self.date_to))

        payments = self.env['account.payment'].search(domain)

        headers = ['Número', 'Fecha', 'Cliente/Proveedor', 'Tipo', 'Método', 'Monto', 'Estado']
        rows = []

        for payment in payments:
            rows.append([
                payment.name,
                str(payment.date),
                payment.partner_id.name,
                'Recibido' if payment.payment_type == 'inbound' else 'Enviado',
                payment.journal_id.name,
                payment.amount,
                dict(payment._fields['state'].selection).get(payment.state),
            ])

        if self.format == 'csv':
            file_data, file_name = self._generate_csv(headers, rows, 'pagos')
        elif self.format == 'xlsx':
            file_data, file_name = self._generate_xlsx(headers, rows, 'pagos')
        elif self.format == 'json':
            file_data, file_name = self._generate_json(headers, rows, 'pagos')
        elif self.format == 'xml':
            file_data, file_name = self._generate_xml(headers, rows, 'pagos')

        self.file_data = file_data
        self.file_name = file_name

    def _export_journal_entries(self):
        """Exportar asientos contables"""
        domain = [('state', '=', 'posted')]
        if self.date_from:
            domain.append(('date', '>=', self.date_from))
        if self.date_to:
            domain.append(('date', '<=', self.date_to))

        moves = self.env['account.move'].search(domain)

        headers = ['Asiento', 'Fecha', 'Diario', 'Cuenta', 'Nombre', 'Debe', 'Haber', 'Tercero']
        rows = []

        for move in moves:
            for line in move.line_ids:
                rows.append([
                    move.name,
                    str(move.date),
                    move.journal_id.name,
                    line.account_id.code,
                    line.name or '',
                    line.debit,
                    line.credit,
                    line.partner_id.name if line.partner_id else '',
                ])

        if self.format == 'csv':
            file_data, file_name = self._generate_csv(headers, rows, 'asientos')
        elif self.format == 'xlsx':
            file_data, file_name = self._generate_xlsx(headers, rows, 'asientos')
        elif self.format == 'json':
            file_data, file_name = self._generate_json(headers, rows, 'asientos')
        elif self.format == 'xml':
            file_data, file_name = self._generate_xml(headers, rows, 'asientos')

        self.file_data = file_data
        self.file_name = file_name

    def _export_products(self):
        """Exportar productos"""
        products = self.env['product.product'].search([])

        headers = ['Código', 'Nombre', 'Categoría', 'Precio Venta', 'Precio Costo', 'Cantidad', 'Tipo']
        rows = []

        for product in products:
            rows.append([
                product.default_code or '',
                product.name,
                product.categ_id.name,
                product.list_price,
                product.standard_price,
                product.qty_available,
                dict(product._fields['type'].selection).get(product.type),
            ])

        if self.format == 'csv':
            file_data, file_name = self._generate_csv(headers, rows, 'productos')
        elif self.format == 'xlsx':
            file_data, file_name = self._generate_xlsx(headers, rows, 'productos')
        elif self.format == 'json':
            file_data, file_name = self._generate_json(headers, rows, 'productos')
        elif self.format == 'xml':
            file_data, file_name = self._generate_xml(headers, rows, 'productos')

        self.file_data = file_data
        self.file_name = file_name

    def _export_customers(self):
        """Exportar clientes"""
        customers = self.env['res.partner'].search([('customer_rank', '>', 0)])

        headers = ['Nombre', 'NIT', 'Email', 'Teléfono', 'Ciudad', 'Dirección', 'Tipo']
        rows = []

        for customer in customers:
            rows.append([
                customer.name,
                customer.vat or '',
                customer.email or '',
                customer.phone or '',
                customer.city or '',
                customer.street or '',
                'Empresa' if customer.company_type == 'company' else 'Persona',
            ])

        if self.format == 'csv':
            file_data, file_name = self._generate_csv(headers, rows, 'clientes')
        elif self.format == 'xlsx':
            file_data, file_name = self._generate_xlsx(headers, rows, 'clientes')
        elif self.format == 'json':
            file_data, file_name = self._generate_json(headers, rows, 'clientes')
        elif self.format == 'xml':
            file_data, file_name = self._generate_xml(headers, rows, 'clientes')

        self.file_data = file_data
        self.file_name = file_name

    def _export_suppliers(self):
        """Exportar proveedores"""
        suppliers = self.env['res.partner'].search([('supplier_rank', '>', 0)])

        headers = ['Nombre', 'NIT', 'Email', 'Teléfono', 'Ciudad', 'Dirección', 'Tipo']
        rows = []

        for supplier in suppliers:
            rows.append([
                supplier.name,
                supplier.vat or '',
                supplier.email or '',
                supplier.phone or '',
                supplier.city or '',
                supplier.street or '',
                'Empresa' if supplier.company_type == 'company' else 'Persona',
            ])

        if self.format == 'csv':
            file_data, file_name = self._generate_csv(headers, rows, 'proveedores')
        elif self.format == 'xlsx':
            file_data, file_name = self._generate_xlsx(headers, rows, 'proveedores')
        elif self.format == 'json':
            file_data, file_name = self._generate_json(headers, rows, 'proveedores')
        elif self.format == 'xml':
            file_data, file_name = self._generate_xml(headers, rows, 'proveedores')

        self.file_data = file_data
        self.file_name = file_name

    def _generate_csv(self, headers, rows, filename):
        """Generar archivo CSV"""
        import csv
        import io
        import base64

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(headers)
        writer.writerows(rows)

        file_data = base64.b64encode(output.getvalue().encode('utf-8'))
        file_name = f'{filename}_{fields.Date.today()}.csv'

        return file_data, file_name

    def _generate_xlsx(self, headers, rows, filename):
        """Generar archivo Excel"""
        import base64
        try:
            from xlsxwriter import Workbook
            import io

            output = io.BytesIO()
            workbook = Workbook(output)
            worksheet = workbook.add_worksheet()

            # Escribir encabezados
            header_format = workbook.add_format({'bold': True, 'bg_color': '#D3D3D3'})
            for col, header in enumerate(headers):
                worksheet.write(0, col, header, header_format)

            # Escribir datos
            for row_idx, row in enumerate(rows, start=1):
                for col_idx, value in enumerate(row):
                    worksheet.write(row_idx, col_idx, value)

            workbook.close()
            file_data = base64.b64encode(output.getvalue())
            file_name = f'{filename}_{fields.Date.today()}.xlsx'

            return file_data, file_name
        except ImportError:
            # Si xlsxwriter no está disponible, usar CSV
            return self._generate_csv(headers, rows, filename)

    def _generate_json(self, headers, rows, filename):
        """Generar archivo JSON"""
        import json
        import base64

        data = []
        for row in rows:
            data.append(dict(zip(headers, row)))

        json_data = json.dumps(data, indent=2, ensure_ascii=False, default=str)
        file_data = base64.b64encode(json_data.encode('utf-8'))
        file_name = f'{filename}_{fields.Date.today()}.json'

        return file_data, file_name

    def _generate_xml(self, headers, rows, filename):
        """Generar archivo XML"""
        import base64
        from xml.etree.ElementTree import Element, SubElement, tostring
        from xml.dom import minidom

        root = Element('data')
        for row in rows:
            item = SubElement(root, 'item')
            for header, value in zip(headers, row):
                field = SubElement(item, header.lower().replace(' ', '_').replace('/', '_'))
                field.text = str(value)

        xml_str = minidom.parseString(tostring(root)).toprettyxml(indent="  ")
        file_data = base64.b64encode(xml_str.encode('utf-8'))
        file_name = f'{filename}_{fields.Date.today()}.xml'

        return file_data, file_name


class QuickAnalysis(models.TransientModel):
    """Análisis Rápido - Asistente"""
    _name = 'l10n_co.quick.analysis.wizard'
    _description = 'Asistente de Análisis Rápido'
    
    analysis_type = fields.Selection([
        ('sales_summary', 'Resumen de Ventas'),
        ('expense_summary', 'Resumen de Gastos'),
        ('profitability', 'Análisis de Rentabilidad'),
        ('cash_position', 'Posición de Efectivo'),
        ('customer_ranking', 'Ranking de Clientes'),
        ('product_ranking', 'Ranking de Productos'),
    ], string='Tipo de Análisis', required=True, default='sales_summary')
    
    period_type = fields.Selection([
        ('this_month', 'Este Mes'),
        ('last_month', 'Mes Anterior'),
        ('this_quarter', 'Este Trimestre'),
        ('this_year', 'Este Año'),
        ('custom', 'Personalizado'),
    ], string='Período', required=True, default='this_month')
    
    date_from = fields.Date('Desde')
    date_to = fields.Date('Hasta')
    
    # Resultados
    result_html = fields.Html('Resultados', readonly=True)
    
    def action_analyze(self):
        """Ejecutar análisis"""
        self.ensure_one()
        
        # Calcular fechas según período
        if self.period_type == 'this_month':
            self.date_from = fields.Date.today().replace(day=1)
            self.date_to = fields.Date.today()
        elif self.period_type == 'last_month':
            today = fields.Date.today()
            self.date_from = (today - relativedelta(months=1)).replace(day=1)
            self.date_to = today.replace(day=1) - timedelta(days=1)
        elif self.period_type == 'this_quarter':
            today = fields.Date.today()
            quarter = (today.month - 1) // 3
            self.date_from = today.replace(month=quarter * 3 + 1, day=1)
            self.date_to = today
        elif self.period_type == 'this_year':
            self.date_from = fields.Date.today().replace(month=1, day=1)
            self.date_to = fields.Date.today()
        
        # Generar análisis
        if self.analysis_type == 'sales_summary':
            result = self._analyze_sales()
        elif self.analysis_type == 'expense_summary':
            result = self._analyze_expenses()
        elif self.analysis_type == 'profitability':
            result = self._analyze_profitability()
        elif self.analysis_type == 'cash_position':
            result = self._analyze_cash()
        elif self.analysis_type == 'customer_ranking':
            result = self._analyze_customers()
        elif self.analysis_type == 'product_ranking':
            result = self._analyze_products()
        
        self.result_html = result
        
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'l10n_co.quick.analysis.wizard',
            'view_mode': 'form',
            'res_id': self.id,
            'target': 'new',
        }
    
    def _analyze_sales(self):
        """Análisis de ventas"""
        invoices = self.env['account.move'].search([
            ('move_type', '=', 'out_invoice'),
            ('state', '=', 'posted'),
            ('invoice_date', '>=', self.date_from),
            ('invoice_date', '<=', self.date_to),
        ])
        
        total = sum(invoices.mapped('amount_total'))
        count = len(invoices)
        average = total / count if count > 0 else 0
        
        html = f"""
        <h3>Resumen de Ventas</h3>
        <p><strong>Período:</strong> {self.date_from} a {self.date_to}</p>
        <ul>
            <li><strong>Total Ventas:</strong> ${total:,.2f}</li>
            <li><strong>Número de Facturas:</strong> {count}</li>
            <li><strong>Ticket Promedio:</strong> ${average:,.2f}</li>
        </ul>
        """
        return html
    
    def _analyze_expenses(self):
        """Análisis de gastos"""
        invoices = self.env['account.move'].search([
            ('move_type', '=', 'in_invoice'),
            ('state', '=', 'posted'),
            ('invoice_date', '>=', self.date_from),
            ('invoice_date', '<=', self.date_to),
        ])

        total = sum(invoices.mapped('amount_total'))
        count = len(invoices)
        average = total / count if count > 0 else 0

        # Agrupar por categoría
        categories = {}
        for invoice in invoices:
            for line in invoice.invoice_line_ids:
                category = line.product_id.categ_id.name if line.product_id else 'Sin Categoría'
                if category not in categories:
                    categories[category] = 0
                categories[category] += line.price_subtotal

        # Top 5 categorías
        top_categories = sorted(categories.items(), key=lambda x: x[1], reverse=True)[:5]

        html = f"""
        <h3>Análisis de Gastos</h3>
        <p><strong>Período:</strong> {self.date_from} a {self.date_to}</p>
        <ul>
            <li><strong>Total Gastos:</strong> ${total:,.2f}</li>
            <li><strong>Número de Facturas:</strong> {count}</li>
            <li><strong>Gasto Promedio:</strong> ${average:,.2f}</li>
        </ul>
        <h4>Top 5 Categorías:</h4>
        <table style="width:100%; border-collapse: collapse;">
            <tr style="background-color: #f0f0f0;">
                <th style="padding: 8px; border: 1px solid #ddd;">Categoría</th>
                <th style="padding: 8px; border: 1px solid #ddd;">Monto</th>
            </tr>
        """

        for category, amount in top_categories:
            html += f"""
            <tr>
                <td style="padding: 8px; border: 1px solid #ddd;">{category}</td>
                <td style="padding: 8px; border: 1px solid #ddd;">${amount:,.2f}</td>
            </tr>
            """

        html += "</table>"
        return html

    def _analyze_profitability(self):
        """Análisis de rentabilidad"""
        # Ventas
        sales = self.env['account.move'].search([
            ('move_type', '=', 'out_invoice'),
            ('state', '=', 'posted'),
            ('invoice_date', '>=', self.date_from),
            ('invoice_date', '<=', self.date_to),
        ])
        total_sales = sum(sales.mapped('amount_total'))

        # Costos
        purchases = self.env['account.move'].search([
            ('move_type', '=', 'in_invoice'),
            ('state', '=', 'posted'),
            ('invoice_date', '>=', self.date_from),
            ('invoice_date', '<=', self.date_to),
        ])
        total_costs = sum(purchases.mapped('amount_total'))

        # Utilidad
        gross_profit = total_sales - total_costs
        margin = (gross_profit / total_sales * 100) if total_sales > 0 else 0

        html = f"""
        <h3>Análisis de Rentabilidad</h3>
        <p><strong>Período:</strong> {self.date_from} a {self.date_to}</p>
        <table style="width:100%; border-collapse: collapse;">
            <tr>
                <td style="padding: 8px; border: 1px solid #ddd;"><strong>Ingresos Totales:</strong></td>
                <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">${total_sales:,.2f}</td>
            </tr>
            <tr>
                <td style="padding: 8px; border: 1px solid #ddd;"><strong>Costos Totales:</strong></td>
                <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">${total_costs:,.2f}</td>
            </tr>
            <tr style="background-color: #e8f5e9;">
                <td style="padding: 8px; border: 1px solid #ddd;"><strong>Utilidad Bruta:</strong></td>
                <td style="padding: 8px; border: 1px solid #ddd; text-align: right;"><strong>${gross_profit:,.2f}</strong></td>
            </tr>
            <tr style="background-color: #fff3e0;">
                <td style="padding: 8px; border: 1px solid #ddd;"><strong>Margen de Utilidad:</strong></td>
                <td style="padding: 8px; border: 1px solid #ddd; text-align: right;"><strong>{margin:.2f}%</strong></td>
            </tr>
        </table>
        """

        return html

    def _analyze_cash(self):
        """Análisis de efectivo"""
        # Cuentas de efectivo
        cash_accounts = self.env['account.account'].search([('account_type', '=', 'asset_cash')])

        total_cash = 0
        cash_by_account = []

        for account in cash_accounts:
            lines = self.env['account.move.line'].search([
                ('account_id', '=', account.id),
                ('parent_state', '=', 'posted'),
            ])
            balance = sum(lines.mapped('debit')) - sum(lines.mapped('credit'))
            total_cash += balance

            if balance != 0:
                cash_by_account.append({
                    'name': account.name,
                    'code': account.code,
                    'balance': balance,
                })

        # Cuentas por cobrar
        receivable = self.env['account.move'].search([
            ('move_type', '=', 'out_invoice'),
            ('state', '=', 'posted'),
            ('payment_state', 'in', ['not_paid', 'partial']),
        ])
        total_receivable = sum(receivable.mapped('amount_residual'))

        # Cuentas por pagar
        payable = self.env['account.move'].search([
            ('move_type', '=', 'in_invoice'),
            ('state', '=', 'posted'),
            ('payment_state', 'in', ['not_paid', 'partial']),
        ])
        total_payable = sum(payable.mapped('amount_residual'))

        html = f"""
        <h3>Posición de Efectivo</h3>
        <p><strong>Fecha:</strong> {fields.Date.today()}</p>
        <table style="width:100%; border-collapse: collapse; margin-bottom: 20px;">
            <tr style="background-color: #e3f2fd;">
                <td style="padding: 8px; border: 1px solid #ddd;"><strong>Efectivo Disponible:</strong></td>
                <td style="padding: 8px; border: 1px solid #ddd; text-align: right;"><strong>${total_cash:,.2f}</strong></td>
            </tr>
            <tr>
                <td style="padding: 8px; border: 1px solid #ddd;">Cuentas por Cobrar:</td>
                <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">${total_receivable:,.2f}</td>
            </tr>
            <tr>
                <td style="padding: 8px; border: 1px solid #ddd;">Cuentas por Pagar:</td>
                <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">${total_payable:,.2f}</td>
            </tr>
            <tr style="background-color: #fff3e0;">
                <td style="padding: 8px; border: 1px solid #ddd;"><strong>Posición Neta:</strong></td>
                <td style="padding: 8px; border: 1px solid #ddd; text-align: right;"><strong>${total_cash + total_receivable - total_payable:,.2f}</strong></td>
            </tr>
        </table>
        """

        if cash_by_account:
            html += """
            <h4>Detalle por Cuenta:</h4>
            <table style="width:100%; border-collapse: collapse;">
                <tr style="background-color: #f0f0f0;">
                    <th style="padding: 8px; border: 1px solid #ddd;">Cuenta</th>
                    <th style="padding: 8px; border: 1px solid #ddd;">Saldo</th>
                </tr>
            """

            for account in cash_by_account:
                html += f"""
                <tr>
                    <td style="padding: 8px; border: 1px solid #ddd;">{account['code']} - {account['name']}</td>
                    <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">${account['balance']:,.2f}</td>
                </tr>
                """

            html += "</table>"

        return html

    def _analyze_customers(self):
        """Ranking de clientes"""
        invoices = self.env['account.move'].search([
            ('move_type', '=', 'out_invoice'),
            ('state', '=', 'posted'),
            ('invoice_date', '>=', self.date_from),
            ('invoice_date', '<=', self.date_to),
        ])

        # Agrupar por cliente
        customers = {}
        for invoice in invoices:
            partner = invoice.partner_id
            if partner.id not in customers:
                customers[partner.id] = {
                    'name': partner.name,
                    'invoices': 0,
                    'amount': 0,
                }

            customers[partner.id]['invoices'] += 1
            customers[partner.id]['amount'] += invoice.amount_total

        # Ordenar por monto
        sorted_customers = sorted(customers.values(), key=lambda x: x['amount'], reverse=True)[:10]

        total = sum(c['amount'] for c in sorted_customers)

        html = f"""
        <h3>Ranking de Clientes - Top 10</h3>
        <p><strong>Período:</strong> {self.date_from} a {self.date_to}</p>
        <table style="width:100%; border-collapse: collapse;">
            <tr style="background-color: #f0f0f0;">
                <th style="padding: 8px; border: 1px solid #ddd;">#</th>
                <th style="padding: 8px; border: 1px solid #ddd;">Cliente</th>
                <th style="padding: 8px; border: 1px solid #ddd;">Facturas</th>
                <th style="padding: 8px; border: 1px solid #ddd;">Ventas</th>
                <th style="padding: 8px; border: 1px solid #ddd;">% Total</th>
            </tr>
        """

        for idx, customer in enumerate(sorted_customers, 1):
            percentage = (customer['amount'] / total * 100) if total > 0 else 0
            html += f"""
            <tr>
                <td style="padding: 8px; border: 1px solid #ddd; text-align: center;">{idx}</td>
                <td style="padding: 8px; border: 1px solid #ddd;">{customer['name']}</td>
                <td style="padding: 8px; border: 1px solid #ddd; text-align: center;">{customer['invoices']}</td>
                <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">${customer['amount']:,.2f}</td>
                <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">{percentage:.1f}%</td>
            </tr>
            """

        html += f"""
            <tr style="background-color: #e8f5e9; font-weight: bold;">
                <td colspan="3" style="padding: 8px; border: 1px solid #ddd; text-align: right;">TOTAL:</td>
                <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">${total:,.2f}</td>
                <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">100%</td>
            </tr>
        </table>
        """

        return html

    def _analyze_products(self):
        """Ranking de productos"""
        invoice_lines = self.env['account.move.line'].search([
            ('move_id.move_type', '=', 'out_invoice'),
            ('move_id.state', '=', 'posted'),
            ('move_id.invoice_date', '>=', self.date_from),
            ('move_id.invoice_date', '<=', self.date_to),
            ('product_id', '!=', False),
        ])

        # Agrupar por producto
        products = {}
        for line in invoice_lines:
            product = line.product_id
            if product.id not in products:
                products[product.id] = {
                    'name': product.name,
                    'code': product.default_code or '',
                    'quantity': 0,
                    'amount': 0,
                }

            products[product.id]['quantity'] += line.quantity
            products[product.id]['amount'] += line.price_subtotal

        # Ordenar por monto
        sorted_products = sorted(products.values(), key=lambda x: x['amount'], reverse=True)[:10]

        total = sum(p['amount'] for p in sorted_products)

        html = f"""
        <h3>Ranking de Productos - Top 10</h3>
        <p><strong>Período:</strong> {self.date_from} a {self.date_to}</p>
        <table style="width:100%; border-collapse: collapse;">
            <tr style="background-color: #f0f0f0;">
                <th style="padding: 8px; border: 1px solid #ddd;">#</th>
                <th style="padding: 8px; border: 1px solid #ddd;">Producto</th>
                <th style="padding: 8px; border: 1px solid #ddd;">Código</th>
                <th style="padding: 8px; border: 1px solid #ddd;">Cantidad</th>
                <th style="padding: 8px; border: 1px solid #ddd;">Ventas</th>
                <th style="padding: 8px; border: 1px solid #ddd;">% Total</th>
            </tr>
        """

        for idx, product in enumerate(sorted_products, 1):
            percentage = (product['amount'] / total * 100) if total > 0 else 0
            html += f"""
            <tr>
                <td style="padding: 8px; border: 1px solid #ddd; text-align: center;">{idx}</td>
                <td style="padding: 8px; border: 1px solid #ddd;">{product['name']}</td>
                <td style="padding: 8px; border: 1px solid #ddd; text-align: center;">{product['code']}</td>
                <td style="padding: 8px; border: 1px solid #ddd; text-align: center;">{product['quantity']:.0f}</td>
                <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">${product['amount']:,.2f}</td>
                <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">{percentage:.1f}%</td>
            </tr>
            """

        html += f"""
            <tr style="background-color: #e8f5e9; font-weight: bold;">
                <td colspan="4" style="padding: 8px; border: 1px solid #ddd; text-align: right;">TOTAL:</td>
                <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">${total:,.2f}</td>
                <td style="padding: 8px; border: 1px solid #ddd; text-align: right;">100%</td>
            </tr>
        </table>
        """

        return html
