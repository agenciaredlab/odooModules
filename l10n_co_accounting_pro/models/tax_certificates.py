# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError


class TaxCertificate(models.Model):
    """
    Certificados Tributarios
    Certificados de retención, ICA, ingresos, etc.
    """
    _name = 'l10n_co.tax.certificate'
    _description = 'Certificados Tributarios'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Número', required=True, copy=False, default='Nuevo')
    certificate_type = fields.Selection([
        ('retention', 'Retención en la Fuente'),
        ('iva', 'Retención de IVA'),
        ('ica', 'Impuesto de Industria y Comercio'),
        ('income', 'Ingresos y Retenciones'),
    ], string='Tipo de Certificado', required=True, tracking=True)

    partner_id = fields.Many2one('res.partner', string='Tercero', required=True, tracking=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)

    # Periodo
    year = fields.Integer(string='Año', required=True, default=lambda self: fields.Date.today().year)
    date_from = fields.Date(string='Desde', required=True)
    date_to = fields.Date(string='Hasta', required=True)
    issue_date = fields.Date(string='Fecha Emisión', default=fields.Date.today, required=True)

    # Valores
    base_amount = fields.Monetary(string='Base de Retención')
    retention_amount = fields.Monetary(string='Valor Retenido')
    iva_amount = fields.Monetary(string='IVA')
    ica_amount = fields.Monetary(string='ICA')

    currency_id = fields.Many2one('res.currency', default=lambda self: self.env.company.currency_id)

    # Archivo PDF
    pdf_file = fields.Binary(string='Certificado PDF', attachment=True)
    pdf_filename = fields.Char(string='Nombre PDF')

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('issued', 'Emitido'),
        ('sent', 'Enviado'),
        ('cancelled', 'Anulado'),
    ], string='Estado', default='draft', tracking=True)

    def action_generate_certificate(self):
        """Generar certificado"""
        self.ensure_one()

        # Calcular valores según tipo
        if self.certificate_type == 'retention':
            self._calculate_retention()
        elif self.certificate_type == 'iva':
            self._calculate_iva_retention()
        elif self.certificate_type == 'ica':
            self._calculate_ica()
        elif self.certificate_type == 'income':
            self._calculate_income()

        # Generar PDF
        self._generate_pdf()

        self.state = 'issued'
        self.message_post(body=_('Certificado generado exitosamente'))

    def _calculate_retention(self):
        """Calcular retenciones en la fuente"""
        retention_lines = self.env['l10n_co.retention.line'].search([
            ('move_id.partner_id', '=', self.partner_id.id),
            ('move_id.invoice_date', '>=', self.date_from),
            ('move_id.invoice_date', '<=', self.date_to),
            ('retention_type_id.retention_category', '=', 'renta'),
        ])

        self.base_amount = sum(retention_lines.mapped('base_amount'))
        self.retention_amount = sum(retention_lines.mapped('amount'))

    def _calculate_iva_retention(self):
        """Calcular retenciones de IVA"""
        retention_lines = self.env['l10n_co.retention.line'].search([
            ('move_id.partner_id', '=', self.partner_id.id),
            ('move_id.invoice_date', '>=', self.date_from),
            ('move_id.invoice_date', '<=', self.date_to),
            ('retention_type_id.retention_category', '=', 'iva'),
        ])

        self.base_amount = sum(retention_lines.mapped('base_amount'))
        self.retention_amount = sum(retention_lines.mapped('amount'))

    def _calculate_ica(self):
        """Calcular ICA"""
        # Buscar movimientos de ICA
        ica_lines = self.env['account.move.line'].search([
            ('partner_id', '=', self.partner_id.id),
            ('date', '>=', self.date_from),
            ('date', '<=', self.date_to),
            ('tax_line_id.l10n_co_tax_type', '=', 'ica'),
        ])

        self.base_amount = sum(ica_lines.mapped('tax_base_amount'))
        self.ica_amount = abs(sum(ica_lines.mapped('balance')))

    def _calculate_income(self):
        """Calcular ingresos y retenciones"""
        # Ingresos
        invoices = self.env['account.move'].search([
            ('partner_id', '=', self.partner_id.id),
            ('invoice_date', '>=', self.date_from),
            ('invoice_date', '<=', self.date_to),
            ('move_type', 'in', ['out_invoice', 'out_refund']),
            ('state', '=', 'posted'),
        ])

        self.base_amount = sum(invoices.mapped('amount_untaxed'))

        # Retenciones
        retention_lines = self.env['l10n_co.retention.line'].search([
            ('move_id.partner_id', '=', self.partner_id.id),
            ('move_id.invoice_date', '>=', self.date_from),
            ('move_id.invoice_date', '<=', self.date_to),
        ])

        self.retention_amount = sum(retention_lines.mapped('amount'))

    def _generate_pdf(self):
        """Generar PDF del certificado"""
        # Aquí iría la generación del PDF
        # Por ahora solo guardamos el nombre
        self.pdf_filename = f"certificado_{self.name}.pdf"

    def action_send_email(self):
        """Enviar certificado por email"""
        self.ensure_one()

        if self.state != 'issued':
            raise UserError(_('Solo se pueden enviar certificados emitidos'))

        # Enviar email con el certificado adjunto
        template = self.env.ref('l10n_co_accounting_pro.email_template_tax_certificate', raise_if_not_found=False)
        if template:
            template.send_mail(self.id, force_send=True)

        self.state = 'sent'
        self.message_post(body=_('Certificado enviado por email'))


class FinancialAnalysis(models.Model):
    """
    Análisis Financiero
    Indicadores y ratios financieros
    """
    _name = 'l10n_co.financial.analysis'
    _description = 'Análisis Financiero'

    name = fields.Char(string='Nombre', required=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)

    # Periodo
    date_from = fields.Date(string='Desde', required=True)
    date_to = fields.Date(string='Hasta', required=True)

    # Indicadores de Liquidez
    current_ratio = fields.Float(string='Razón Corriente', compute='_compute_liquidity_ratios', store=True,
                                 help='Activo Corriente / Pasivo Corriente')
    acid_test = fields.Float(string='Prueba Ácida', compute='_compute_liquidity_ratios', store=True,
                             help='(Activo Corriente - Inventarios) / Pasivo Corriente')
    working_capital = fields.Monetary(string='Capital de Trabajo', compute='_compute_liquidity_ratios', store=True,
                                     help='Activo Corriente - Pasivo Corriente')

    # Indicadores de Endeudamiento
    debt_ratio = fields.Float(string='Nivel de Endeudamiento', compute='_compute_debt_ratios', store=True,
                              help='Pasivo Total / Activo Total')
    debt_to_equity = fields.Float(string='Endeudamiento Patrimonial', compute='_compute_debt_ratios', store=True,
                                  help='Pasivo Total / Patrimonio')
    financial_leverage = fields.Float(string='Apalancamiento Financiero', compute='_compute_debt_ratios', store=True,
                                      help='Activo Total / Patrimonio')

    # Indicadores de Rentabilidad
    gross_margin = fields.Float(string='Margen Bruto %', compute='_compute_profitability_ratios', store=True,
                                help='(Ingresos - Costo Ventas) / Ingresos')
    operating_margin = fields.Float(string='Margen Operacional %', compute='_compute_profitability_ratios', store=True,
                                    help='Utilidad Operacional / Ingresos')
    net_margin = fields.Float(string='Margen Neto %', compute='_compute_profitability_ratios', store=True,
                              help='Utilidad Neta / Ingresos')
    roa = fields.Float(string='ROA %', compute='_compute_profitability_ratios', store=True,
                       help='Utilidad Neta / Activo Total')
    roe = fields.Float(string='ROE %', compute='_compute_profitability_ratios', store=True,
                       help='Utilidad Neta / Patrimonio')

    # Indicadores de Actividad
    inventory_turnover = fields.Float(string='Rotación de Inventarios', compute='_compute_activity_ratios', store=True,
                                      help='Costo de Ventas / Inventario Promedio')
    receivables_turnover = fields.Float(string='Rotación de Cartera', compute='_compute_activity_ratios', store=True,
                                        help='Ventas / Cuentas por Cobrar Promedio')
    days_sales_outstanding = fields.Float(string='Días de Cartera', compute='_compute_activity_ratios', store=True,
                                          help='365 / Rotación de Cartera')

    currency_id = fields.Many2one('res.currency', default=lambda self: self.env.company.currency_id)

    # Valores base para cálculos
    total_assets = fields.Monetary(string='Total Activos', compute='_compute_base_values', store=True)
    current_assets = fields.Monetary(string='Activo Corriente', compute='_compute_base_values', store=True)
    total_liabilities = fields.Monetary(string='Total Pasivos', compute='_compute_base_values', store=True)
    current_liabilities = fields.Monetary(string='Pasivo Corriente', compute='_compute_base_values', store=True)
    equity = fields.Monetary(string='Patrimonio', compute='_compute_base_values', store=True)
    total_revenue = fields.Monetary(string='Ingresos Totales', compute='_compute_base_values', store=True)
    cost_of_sales = fields.Monetary(string='Costo de Ventas', compute='_compute_base_values', store=True)
    operating_profit = fields.Monetary(string='Utilidad Operacional', compute='_compute_base_values', store=True)
    net_profit = fields.Monetary(string='Utilidad Neta', compute='_compute_base_values', store=True)

    @api.depends('date_from', 'date_to')
    def _compute_base_values(self):
        """Calcular valores base del balance y estado de resultados"""
        for analysis in self:
            # Activos
            asset_accounts = self.env['account.account'].search([
                ('account_type', '=', 'asset'),
                ('company_id', '=', analysis.company_id.id)
            ])
            analysis.total_assets = sum(analysis._get_account_balance(acc) for acc in asset_accounts)

            # Activo Corriente (cuentas que inician con 11, 12, 13, 14)
            current_asset_accounts = asset_accounts.filtered(lambda a: a.code and a.code[:2] in ['11', '12', '13', '14'])
            analysis.current_assets = sum(analysis._get_account_balance(acc) for acc in current_asset_accounts)

            # Pasivos
            liability_accounts = self.env['account.account'].search([
                ('account_type', '=', 'liability'),
                ('company_id', '=', analysis.company_id.id)
            ])
            analysis.total_liabilities = sum(analysis._get_account_balance(acc) for acc in liability_accounts)

            # Pasivo Corriente (cuentas que inician con 21, 22, 23, 24)
            current_liability_accounts = liability_accounts.filtered(lambda a: a.code and a.code[:2] in ['21', '22', '23', '24'])
            analysis.current_liabilities = sum(analysis._get_account_balance(acc) for acc in current_liability_accounts)

            # Patrimonio
            equity_accounts = self.env['account.account'].search([
                ('account_type', '=', 'equity'),
                ('company_id', '=', analysis.company_id.id)
            ])
            analysis.equity = sum(analysis._get_account_balance(acc) for acc in equity_accounts)

            # Ingresos
            income_accounts = self.env['account.account'].search([
                ('account_type', '=', 'income'),
                ('company_id', '=', analysis.company_id.id)
            ])
            analysis.total_revenue = sum(analysis._get_account_balance(acc) for acc in income_accounts)

            # Costo de Ventas
            cost_accounts = self.env['account.account'].search([
                ('account_type', '=', 'cost'),
                ('company_id', '=', analysis.company_id.id)
            ])
            analysis.cost_of_sales = sum(analysis._get_account_balance(acc) for acc in cost_accounts)

            # Gastos
            expense_accounts = self.env['account.account'].search([
                ('account_type', '=', 'expense'),
                ('company_id', '=', analysis.company_id.id)
            ])
            total_expenses = sum(analysis._get_account_balance(acc) for acc in expense_accounts)

            analysis.operating_profit = analysis.total_revenue - analysis.cost_of_sales - total_expenses
            analysis.net_profit = analysis.operating_profit  # Simplificado

    def _get_account_balance(self, account):
        """Obtener saldo de una cuenta"""
        lines = self.env['account.move.line'].search([
            ('account_id', '=', account.id),
            ('date', '>=', self.date_from),
            ('date', '<=', self.date_to),
            ('move_id.state', '=', 'posted'),
        ])
        return sum(lines.mapped('debit')) - sum(lines.mapped('credit'))

    @api.depends('current_assets', 'current_liabilities')
    def _compute_liquidity_ratios(self):
        """Calcular indicadores de liquidez"""
        for analysis in self:
            if analysis.current_liabilities > 0:
                analysis.current_ratio = analysis.current_assets / analysis.current_liabilities

                # Inventario (cuenta 14)
                inventory_accounts = self.env['account.account'].search([
                    ('code', '=like', '14%'),
                    ('company_id', '=', analysis.company_id.id)
                ])
                inventory = sum(analysis._get_account_balance(acc) for acc in inventory_accounts)

                analysis.acid_test = (analysis.current_assets - inventory) / analysis.current_liabilities
            else:
                analysis.current_ratio = 0
                analysis.acid_test = 0

            analysis.working_capital = analysis.current_assets - analysis.current_liabilities

    @api.depends('total_assets', 'total_liabilities', 'equity')
    def _compute_debt_ratios(self):
        """Calcular indicadores de endeudamiento"""
        for analysis in self:
            if analysis.total_assets > 0:
                analysis.debt_ratio = (analysis.total_liabilities / analysis.total_assets) * 100
            else:
                analysis.debt_ratio = 0

            if analysis.equity > 0:
                analysis.debt_to_equity = (analysis.total_liabilities / analysis.equity) * 100
                analysis.financial_leverage = analysis.total_assets / analysis.equity
            else:
                analysis.debt_to_equity = 0
                analysis.financial_leverage = 0

    @api.depends('total_revenue', 'cost_of_sales', 'operating_profit', 'net_profit', 'total_assets', 'equity')
    def _compute_profitability_ratios(self):
        """Calcular indicadores de rentabilidad"""
        for analysis in self:
            if analysis.total_revenue > 0:
                analysis.gross_margin = ((analysis.total_revenue - analysis.cost_of_sales) / analysis.total_revenue) * 100
                analysis.operating_margin = (analysis.operating_profit / analysis.total_revenue) * 100
                analysis.net_margin = (analysis.net_profit / analysis.total_revenue) * 100
            else:
                analysis.gross_margin = 0
                analysis.operating_margin = 0
                analysis.net_margin = 0

            if analysis.total_assets > 0:
                analysis.roa = (analysis.net_profit / analysis.total_assets) * 100
            else:
                analysis.roa = 0

            if analysis.equity > 0:
                analysis.roe = (analysis.net_profit / analysis.equity) * 100
            else:
                analysis.roe = 0

    @api.depends('cost_of_sales', 'total_revenue')
    def _compute_activity_ratios(self):
        """Calcular indicadores de actividad"""
        for analysis in self:
            # Inventario promedio
            inventory_accounts = self.env['account.account'].search([
                ('code', '=like', '14%'),
                ('company_id', '=', analysis.company_id.id)
            ])
            inventory = sum(analysis._get_account_balance(acc) for acc in inventory_accounts)

            if inventory > 0:
                analysis.inventory_turnover = analysis.cost_of_sales / inventory
            else:
                analysis.inventory_turnover = 0

            # Cartera promedio
            receivables_accounts = self.env['account.account'].search([
                ('code', '=like', '13%'),
                ('company_id', '=', analysis.company_id.id)
            ])
            receivables = sum(analysis._get_account_balance(acc) for acc in receivables_accounts)

            if receivables > 0:
                analysis.receivables_turnover = analysis.total_revenue / receivables
                analysis.days_sales_outstanding = 365 / analysis.receivables_turnover if analysis.receivables_turnover > 0 else 0
            else:
                analysis.receivables_turnover = 0
                analysis.days_sales_outstanding = 0

    def action_generate_report(self):
        """Generar reporte de análisis financiero"""
        return self.env.ref('l10n_co_accounting_pro.action_report_financial_analysis').report_action(self)
