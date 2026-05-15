# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError
from datetime import datetime


class AccountBalanceComprobacion(models.TransientModel):
    """
    Balance de Comprobación
    Reporte completo con débitos, créditos y saldos
    """
    _name = 'l10n_co.balance.comprobacion'
    _description = 'Balance de Comprobación'

    date_from = fields.Date(string='Desde', required=True, default=lambda self: fields.Date.today().replace(day=1))
    date_to = fields.Date(string='Hasta', required=True, default=fields.Date.today)
    company_id = fields.Many2one('res.company', string='Compañía', required=True, default=lambda self: self.env.company)

    # Nivel de detalle
    detail_level = fields.Selection([
        ('class', 'Por Clase'),
        ('group', 'Por Grupo'),
        ('account', 'Por Cuenta'),
        ('subaccount', 'Por Subcuenta'),
        ('auxiliary', 'Por Auxiliar'),
    ], string='Nivel de Detalle', default='subaccount', required=True)

    # Filtros
    account_from = fields.Char(string='Cuenta Desde')
    account_to = fields.Char(string='Cuenta Hasta')
    show_zero_balance = fields.Boolean(string='Mostrar Saldos en Cero', default=False)

    # Opciones de presentación
    show_initial_balance = fields.Boolean(string='Mostrar Saldo Inicial', default=True)
    show_movements = fields.Boolean(string='Mostrar Movimientos', default=True)
    show_final_balance = fields.Boolean(string='Mostrar Saldo Final', default=True)

    def action_generate_report(self):
        """Generar Balance de Comprobación"""
        self.ensure_one()

        # Obtener movimientos del periodo
        domain = [
            ('date', '>=', self.date_from),
            ('date', '<=', self.date_to),
            ('company_id', '=', self.company_id.id),
            ('move_id.state', '=', 'posted'),
        ]

        if self.account_from:
            domain.append(('account_id.code', '>=', self.account_from))
        if self.account_to:
            domain.append(('account_id.code', '<=', self.account_to))

        lines = self.env['account.move.line'].search(domain)

        # Agrupar por cuenta
        accounts_data = {}
        for line in lines:
            account = line.account_id
            if account.code not in accounts_data:
                accounts_data[account.code] = {
                    'account': account,
                    'initial_debit': 0,
                    'initial_credit': 0,
                    'period_debit': 0,
                    'period_credit': 0,
                }

            if line.debit > 0:
                accounts_data[account.code]['period_debit'] += line.debit
            if line.credit > 0:
                accounts_data[account.code]['period_credit'] += line.credit

        # Generar reporte
        return self.env.ref('l10n_co_accounting_pro.action_report_balance_comprobacion').report_action(self)


class LibroAuxiliar(models.TransientModel):
    """
    Libro Auxiliar por Cuenta
    Detalle de todos los movimientos de una cuenta
    """
    _name = 'l10n_co.libro.auxiliar'
    _description = 'Libro Auxiliar'

    date_from = fields.Date(string='Desde', required=True)
    date_to = fields.Date(string='Hasta', required=True)
    company_id = fields.Many2one('res.company', string='Compañía', required=True, default=lambda self: self.env.company)

    # Filtros
    account_ids = fields.Many2many('account.account', string='Cuentas')
    partner_id = fields.Many2one('res.partner', string='Tercero')
    cost_center_id = fields.Many2one('account.analytic.account', string='Centro de Costo')

    # Opciones
    group_by = fields.Selection([
        ('account', 'Por Cuenta'),
        ('partner', 'Por Tercero'),
        ('cost_center', 'Por Centro de Costo'),
        ('date', 'Por Fecha'),
    ], string='Agrupar Por', default='account')

    show_voucher_number = fields.Boolean(string='Mostrar Número de Comprobante', default=True)
    show_description = fields.Boolean(string='Mostrar Descripción', default=True)
    show_third_party = fields.Boolean(string='Mostrar Tercero', default=True)

    def action_generate_report(self):
        """Generar Libro Auxiliar"""
        self.ensure_one()

        domain = [
            ('date', '>=', self.date_from),
            ('date', '<=', self.date_to),
            ('company_id', '=', self.company_id.id),
            ('move_id.state', '=', 'posted'),
        ]

        if self.account_ids:
            domain.append(('account_id', 'in', self.account_ids.ids))
        if self.partner_id:
            domain.append(('partner_id', '=', self.partner_id.id))
        if self.cost_center_id:
            domain.append(('analytic_account_id', '=', self.cost_center_id.id))

        return self.env.ref('l10n_co_accounting_pro.action_report_libro_auxiliar').report_action(self)


class CarteraClientes(models.Model):
    """
    Cartera de Clientes (Cuentas por Cobrar)
    Gestión completa de cobros
    """
    _name = 'l10n_co.cartera.clientes'
    _description = 'Cartera de Clientes'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Número', required=True, copy=False, default='Nuevo')
    partner_id = fields.Many2one('res.partner', string='Cliente', required=True, tracking=True)
    company_id = fields.Many2one('res.company', string='Compañía', default=lambda self: self.env.company)

    # Información de factura
    invoice_id = fields.Many2one('account.move', string='Factura', domain="[('move_type', '=', 'out_invoice')]")
    invoice_date = fields.Date(string='Fecha Factura', related='invoice_id.invoice_date', store=True)
    due_date = fields.Date(string='Fecha Vencimiento', related='invoice_id.invoice_date_due', store=True)

    # Montos
    amount_total = fields.Monetary(string='Valor Total', related='invoice_id.amount_total', store=True)
    amount_paid = fields.Monetary(string='Valor Pagado', compute='_compute_amounts', store=True)
    amount_residual = fields.Monetary(string='Saldo Pendiente', compute='_compute_amounts', store=True)

    currency_id = fields.Many2one('res.currency', related='invoice_id.currency_id')

    # Estado de cartera
    state = fields.Selection([
        ('current', 'Al día'),
        ('overdue_1_30', 'Vencida 1-30 días'),
        ('overdue_31_60', 'Vencida 31-60 días'),
        ('overdue_61_90', 'Vencida 61-90 días'),
        ('overdue_90', 'Vencida +90 días'),
        ('paid', 'Pagada'),
    ], string='Estado', compute='_compute_state', store=True)

    days_overdue = fields.Integer(string='Días Vencidos', compute='_compute_days_overdue', store=True)

    # Gestión de cobro
    collection_ids = fields.One2many('l10n_co.collection.activity', 'cartera_id', string='Gestiones de Cobro')
    promise_to_pay_date = fields.Date(string='Fecha Promesa de Pago')

    @api.depends('invoice_id', 'invoice_id.payment_state')
    def _compute_amounts(self):
        for record in self:
            if record.invoice_id:
                record.amount_paid = record.amount_total - record.invoice_id.amount_residual
                record.amount_residual = record.invoice_id.amount_residual
            else:
                record.amount_paid = 0
                record.amount_residual = 0

    @api.depends('due_date', 'amount_residual')
    def _compute_days_overdue(self):
        today = fields.Date.today()
        for record in self:
            if record.due_date and record.amount_residual > 0:
                delta = today - record.due_date
                record.days_overdue = delta.days if delta.days > 0 else 0
            else:
                record.days_overdue = 0

    @api.depends('days_overdue', 'amount_residual')
    def _compute_state(self):
        for record in self:
            if record.amount_residual == 0:
                record.state = 'paid'
            elif record.days_overdue == 0:
                record.state = 'current'
            elif record.days_overdue <= 30:
                record.state = 'overdue_1_30'
            elif record.days_overdue <= 60:
                record.state = 'overdue_31_60'
            elif record.days_overdue <= 90:
                record.state = 'overdue_61_90'
            else:
                record.state = 'overdue_90'


class CollectionActivity(models.Model):
    """Actividades de Gestión de Cobro"""
    _name = 'l10n_co.collection.activity'
    _description = 'Gestión de Cobro'
    _order = 'date desc'

    cartera_id = fields.Many2one('l10n_co.cartera.clientes', string='Cartera', required=True, ondelete='cascade')
    date = fields.Date(string='Fecha', default=fields.Date.today, required=True)
    user_id = fields.Many2one('res.users', string='Responsable', default=lambda self: self.env.user)

    activity_type = fields.Selection([
        ('call', 'Llamada'),
        ('email', 'Email'),
        ('visit', 'Visita'),
        ('letter', 'Carta'),
        ('legal', 'Acción Legal'),
    ], string='Tipo de Gestión', required=True)

    notes = fields.Text(string='Observaciones')
    result = fields.Selection([
        ('contacted', 'Contactado'),
        ('promise', 'Promesa de Pago'),
        ('partial', 'Pago Parcial'),
        ('no_contact', 'Sin Contacto'),
        ('refused', 'Rechazó Pagar'),
    ], string='Resultado')

    next_action_date = fields.Date(string='Próxima Acción')


class Kardex(models.Model):
    """
    Kardex de Inventarios
    Control de movimientos de inventario
    """
    _name = 'l10n_co.kardex'
    _description = 'Kardex de Inventarios'
    _order = 'date desc, id desc'

    product_id = fields.Many2one('product.product', string='Producto', required=True, index=True)
    date = fields.Date(string='Fecha', required=True, index=True, default=fields.Date.today)

    # Movimiento
    move_type = fields.Selection([
        ('in', 'Entrada'),
        ('out', 'Salida'),
        ('adjustment', 'Ajuste'),
        ('transfer', 'Traslado'),
    ], string='Tipo de Movimiento', required=True)

    # Cantidades
    quantity_in = fields.Float(string='Cantidad Entrada', digits='Product Unit of Measure')
    quantity_out = fields.Float(string='Cantidad Salida', digits='Product Unit of Measure')
    quantity_balance = fields.Float(string='Saldo', compute='_compute_balance', store=True)

    # Valores
    unit_cost = fields.Monetary(string='Costo Unitario')
    value_in = fields.Monetary(string='Valor Entrada', compute='_compute_values', store=True)
    value_out = fields.Monetary(string='Valor Salida', compute='_compute_values', store=True)
    value_balance = fields.Monetary(string='Valor Saldo', compute='_compute_balance', store=True)

    currency_id = fields.Many2one('res.currency', default=lambda self: self.env.company.currency_id)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)

    # Referencias
    reference = fields.Char(string='Referencia')
    move_id = fields.Many2one('stock.move', string='Movimiento de Stock')

    # Ubicación
    location_id = fields.Many2one('stock.location', string='Ubicación')

    @api.depends('quantity_in', 'unit_cost')
    def _compute_values(self):
        for record in self:
            record.value_in = record.quantity_in * record.unit_cost
            record.value_out = record.quantity_out * record.unit_cost

    @api.depends('quantity_in', 'quantity_out')
    def _compute_balance(self):
        for record in self:
            # Buscar saldo anterior
            previous = self.search([
                ('product_id', '=', record.product_id.id),
                ('date', '<', record.date),
                ('id', '<', record.id),
            ], order='date desc, id desc', limit=1)

            previous_qty = previous.quantity_balance if previous else 0
            previous_value = previous.value_balance if previous else 0

            record.quantity_balance = previous_qty + record.quantity_in - record.quantity_out
            record.value_balance = previous_value + record.value_in - record.value_out


class Presupuesto(models.Model):
    """
    Presupuestos Contables
    Comparación presupuesto vs ejecutado
    """
    _name = 'l10n_co.presupuesto'
    _description = 'Presupuesto Contable'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Nombre', required=True, tracking=True)
    year = fields.Integer(string='Año', required=True, default=lambda self: fields.Date.today().year, tracking=True)
    company_id = fields.Many2one('res.company', string='Compañía', default=lambda self: self.env.company)

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('confirmed', 'Confirmado'),
        ('closed', 'Cerrado'),
    ], string='Estado', default='draft', tracking=True)

    line_ids = fields.One2many('l10n_co.presupuesto.line', 'budget_id', string='Líneas de Presupuesto')

    # Totales
    total_budgeted = fields.Monetary(string='Total Presupuestado', compute='_compute_totals', store=True)
    total_executed = fields.Monetary(string='Total Ejecutado', compute='_compute_totals', store=True)
    total_variance = fields.Monetary(string='Variación', compute='_compute_totals', store=True)
    execution_percentage = fields.Float(string='% Ejecución', compute='_compute_totals', store=True)

    currency_id = fields.Many2one('res.currency', default=lambda self: self.env.company.currency_id)

    @api.depends('line_ids', 'line_ids.amount_budgeted', 'line_ids.amount_executed')
    def _compute_totals(self):
        for budget in self:
            budget.total_budgeted = sum(budget.line_ids.mapped('amount_budgeted'))
            budget.total_executed = sum(budget.line_ids.mapped('amount_executed'))
            budget.total_variance = budget.total_budgeted - budget.total_executed

            if budget.total_budgeted > 0:
                budget.execution_percentage = (budget.total_executed / budget.total_budgeted) * 100
            else:
                budget.execution_percentage = 0

    def action_confirm(self):
        self.state = 'confirmed'

    def action_close(self):
        self.state = 'closed'


class PresupuestoLine(models.Model):
    """Líneas de Presupuesto"""
    _name = 'l10n_co.presupuesto.line'
    _description = 'Línea de Presupuesto'

    budget_id = fields.Many2one('l10n_co.presupuesto', string='Presupuesto', required=True, ondelete='cascade')
    account_id = fields.Many2one('account.account', string='Cuenta', required=True)
    cost_center_id = fields.Many2one('account.analytic.account', string='Centro de Costo')

    # Por mes
    jan = fields.Monetary(string='Enero')
    feb = fields.Monetary(string='Febrero')
    mar = fields.Monetary(string='Marzo')
    apr = fields.Monetary(string='Abril')
    may = fields.Monetary(string='Mayo')
    jun = fields.Monetary(string='Junio')
    jul = fields.Monetary(string='Julio')
    aug = fields.Monetary(string='Agosto')
    sep = fields.Monetary(string='Septiembre')
    oct = fields.Monetary(string='Octubre')
    nov = fields.Monetary(string='Noviembre')
    dec = fields.Monetary(string='Diciembre')

    # Totales
    amount_budgeted = fields.Monetary(string='Presupuestado', compute='_compute_amounts', store=True)
    amount_executed = fields.Monetary(string='Ejecutado', compute='_compute_executed')
    variance = fields.Monetary(string='Variación', compute='_compute_variance', store=True)
    variance_percentage = fields.Float(string='% Variación', compute='_compute_variance', store=True)

    currency_id = fields.Many2one('res.currency', related='budget_id.currency_id')

    @api.depends('jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec')
    def _compute_amounts(self):
        for line in self:
            line.amount_budgeted = sum([
                line.jan, line.feb, line.mar, line.apr, line.may, line.jun,
                line.jul, line.aug, line.sep, line.oct, line.nov, line.dec
            ])

    @api.depends('account_id', 'budget_id.year', 'cost_center_id')
    def _compute_executed(self):
        for line in self:
            if line.account_id and line.budget_id.year:
                # Buscar movimientos ejecutados
                domain = [
                    ('account_id', '=', line.account_id.id),
                    ('date', '>=', f'{line.budget_id.year}-01-01'),
                    ('date', '<=', f'{line.budget_id.year}-12-31'),
                    ('move_id.state', '=', 'posted'),
                ]

                if line.cost_center_id:
                    domain.append(('analytic_account_id', '=', line.cost_center_id.id))

                moves = self.env['account.move.line'].search(domain)
                line.amount_executed = sum(moves.mapped('debit')) - sum(moves.mapped('credit'))
            else:
                line.amount_executed = 0

    @api.depends('amount_budgeted', 'amount_executed')
    def _compute_variance(self):
        for line in self:
            line.variance = line.amount_budgeted - line.amount_executed
            if line.amount_budgeted > 0:
                line.variance_percentage = (line.variance / line.amount_budgeted) * 100
            else:
                line.variance_percentage = 0
