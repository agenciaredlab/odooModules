# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
import math


class FixedAssetCategory(models.Model):
    """Categorías de Activos Fijos según NIIF"""
    _name = 'l10n_co.fixed.asset.category'
    _description = 'Categoría de Activo Fijo'
    _order = 'name'

    name = fields.Char('Nombre', required=True)
    code = fields.Char('Código', required=True)
    asset_type = fields.Selection([
        ('tangible', 'Tangible (PPE)'),
        ('intangible', 'Intangible'),
        ('investment_property', 'Propiedad de Inversión'),
        ('held_for_sale', 'Mantenido para la Venta'),
    ], string='Tipo de Activo', required=True, default='tangible')

    # Cuentas contables
    asset_account_id = fields.Many2one('account.account', 'Cuenta de Activo', required=True)
    depreciation_account_id = fields.Many2one('account.account', 'Cuenta Depreciación Acumulada')
    expense_account_id = fields.Many2one('account.account', 'Cuenta Gasto Depreciación')

    # Depreciación fiscal
    fiscal_useful_life = fields.Integer('Vida Útil Fiscal (años)', default=5)
    fiscal_depreciation_rate = fields.Float('Tasa Depreciación Fiscal (%)', compute='_compute_fiscal_rate')

    # Depreciación NIIF
    niif_useful_life = fields.Integer('Vida Útil NIIF (años)', default=5)
    niif_depreciation_rate = fields.Float('Tasa Depreciación NIIF (%)', compute='_compute_niif_rate')

    depreciation_method = fields.Selection([
        ('linear', 'Línea Recta'),
        ('declining', 'Saldos Decrecientes'),
        ('units', 'Unidades de Producción'),
    ], string='Método de Depreciación', default='linear', required=True)

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company)
    active = fields.Boolean('Activo', default=True)

    @api.depends('fiscal_useful_life')
    def _compute_fiscal_rate(self):
        for record in self:
            if record.fiscal_useful_life > 0:
                record.fiscal_depreciation_rate = (100.0 / record.fiscal_useful_life)
            else:
                record.fiscal_depreciation_rate = 0.0

    @api.depends('niif_useful_life')
    def _compute_niif_rate(self):
        for record in self:
            if record.niif_useful_life > 0:
                record.niif_depreciation_rate = (100.0 / record.niif_useful_life)
            else:
                record.niif_depreciation_rate = 0.0


class FixedAsset(models.Model):
    """Gestión de Activos Fijos con depreciación Fiscal y NIIF"""
    _name = 'l10n_co.fixed.asset'
    _description = 'Activo Fijo'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'code, name'

    name = fields.Char('Nombre del Activo', required=True, tracking=True)
    code = fields.Char('Código', required=True, copy=False, tracking=True)
    category_id = fields.Many2one('l10n_co.fixed.asset.category', 'Categoría', required=True, tracking=True)

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('active', 'Activo'),
        ('disposed', 'Dado de Baja'),
        ('sold', 'Vendido'),
    ], string='Estado', default='draft', required=True, tracking=True)

    # Información básica
    purchase_date = fields.Date('Fecha de Compra', required=True, tracking=True)
    start_depreciation_date = fields.Date('Inicio Depreciación', required=True, tracking=True)
    supplier_id = fields.Many2one('res.partner', 'Proveedor', domain="[('supplier_rank', '>', 0)]", tracking=True)
    invoice_number = fields.Char('Número de Factura')
    serial_number = fields.Char('Número de Serie')
    brand = fields.Char('Marca')
    model = fields.Char('Modelo')

    # Valores financieros
    purchase_value = fields.Monetary('Valor de Compra', required=True, currency_field='currency_id', tracking=True)
    salvage_value = fields.Monetary('Valor Residual', currency_field='currency_id', default=0.0, tracking=True)
    niif_valuation = fields.Monetary('Valoración NIIF', currency_field='currency_id', compute='_compute_niif_valuation', store=True)

    # Depreciación Fiscal
    fiscal_accumulated_depreciation = fields.Monetary('Depreciación Fiscal Acumulada',
                                                       currency_field='currency_id',
                                                       compute='_compute_depreciation_values', store=True)
    fiscal_book_value = fields.Monetary('Valor en Libros Fiscal',
                                        currency_field='currency_id',
                                        compute='_compute_depreciation_values', store=True)

    # Depreciación NIIF
    niif_accumulated_depreciation = fields.Monetary('Depreciación NIIF Acumulada',
                                                     currency_field='currency_id',
                                                     compute='_compute_depreciation_values', store=True)
    niif_book_value = fields.Monetary('Valor en Libros NIIF',
                                      currency_field='currency_id',
                                      compute='_compute_depreciation_values', store=True)

    # Diferencias NIIF
    depreciation_difference = fields.Monetary('Diferencia Depreciación',
                                              currency_field='currency_id',
                                              compute='_compute_depreciation_values', store=True)

    # Ubicación y responsable
    location = fields.Char('Ubicación', tracking=True)
    department_id = fields.Many2one('hr.department', 'Departamento', tracking=True)
    responsible_id = fields.Many2one('res.users', 'Responsable', tracking=True)

    # Seguros
    insurance_company = fields.Char('Aseguradora')
    insurance_policy = fields.Char('Número de Póliza')
    insurance_expiry_date = fields.Date('Vencimiento Seguro')
    insured_value = fields.Monetary('Valor Asegurado', currency_field='currency_id')

    # Mantenimiento
    last_maintenance_date = fields.Date('Última Mantención')
    next_maintenance_date = fields.Date('Próxima Mantención')
    maintenance_cost = fields.Monetary('Costo Mantención Anual', currency_field='currency_id')

    # Líneas de depreciación
    depreciation_line_ids = fields.One2many('l10n_co.fixed.asset.depreciation', 'asset_id', 'Líneas de Depreciación')

    # Transferencias
    transfer_ids = fields.One2many('l10n_co.fixed.asset.transfer', 'asset_id', 'Transferencias')

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    notes = fields.Text('Notas')

    _sql_constraints = [
        ('code_unique', 'unique(code, company_id)', 'El código del activo debe ser único por compañía!')
    ]

    @api.depends('purchase_value', 'depreciation_line_ids.amount_fiscal', 'depreciation_line_ids.amount_niif')
    def _compute_depreciation_values(self):
        for asset in self:
            posted_lines = asset.depreciation_line_ids.filtered(lambda l: l.state == 'posted')

            fiscal_accum = sum(posted_lines.mapped('amount_fiscal'))
            niif_accum = sum(posted_lines.mapped('amount_niif'))

            asset.fiscal_accumulated_depreciation = fiscal_accum
            asset.niif_accumulated_depreciation = niif_accum

            asset.fiscal_book_value = asset.purchase_value - fiscal_accum
            asset.niif_book_value = asset.purchase_value - niif_accum

            asset.depreciation_difference = niif_accum - fiscal_accum

    @api.depends('purchase_value', 'niif_accumulated_depreciation')
    def _compute_niif_valuation(self):
        for asset in self:
            asset.niif_valuation = asset.purchase_value - asset.niif_accumulated_depreciation

    def action_activate(self):
        """Activar activo y generar tabla de depreciación"""
        self.ensure_one()
        if not self.category_id:
            raise ValidationError(_('Debe seleccionar una categoría para el activo.'))

        self.state = 'active'
        self._generate_depreciation_schedule()
        return True

    def _generate_depreciation_schedule(self):
        """Generar cronograma de depreciación"""
        self.ensure_one()

        # Eliminar líneas existentes en borrador
        self.depreciation_line_ids.filtered(lambda l: l.state == 'draft').unlink()

        if not self.start_depreciation_date:
            raise ValidationError(_('Debe definir la fecha de inicio de depreciación.'))

        # Calcular número de períodos
        fiscal_periods = self.category_id.fiscal_useful_life * 12  # meses
        niif_periods = self.category_id.niif_useful_life * 12  # meses

        depreciable_amount_fiscal = self.purchase_value - self.salvage_value
        depreciable_amount_niif = self.purchase_value - self.salvage_value

        # Depreciación mensual
        monthly_fiscal = depreciable_amount_fiscal / fiscal_periods if fiscal_periods > 0 else 0
        monthly_niif = depreciable_amount_niif / niif_periods if niif_periods > 0 else 0

        # Generar líneas mensuales (usar el período más largo)
        max_periods = max(fiscal_periods, niif_periods)
        current_date = self.start_depreciation_date

        for month in range(int(max_periods)):
            amount_fiscal = monthly_fiscal if month < fiscal_periods else 0
            amount_niif = monthly_niif if month < niif_periods else 0

            self.env['l10n_co.fixed.asset.depreciation'].create({
                'asset_id': self.id,
                'date': current_date,
                'amount_fiscal': amount_fiscal,
                'amount_niif': amount_niif,
                'state': 'draft',
            })

            current_date = current_date + relativedelta(months=1)

    def action_run_depreciation(self):
        """Ejecutar depreciación del mes actual"""
        today = fields.Date.today()
        assets = self.filtered(lambda a: a.state == 'active')

        for asset in assets:
            lines = asset.depreciation_line_ids.filtered(
                lambda l: l.state == 'draft' and l.date <= today
            )
            for line in lines:
                line.action_post()

        return True

    def action_dispose(self):
        """Dar de baja el activo"""
        self.ensure_one()
        self.state = 'disposed'
        return True


class FixedAssetDepreciation(models.Model):
    """Líneas de depreciación de activos"""
    _name = 'l10n_co.fixed.asset.depreciation'
    _description = 'Depreciación de Activo Fijo'
    _order = 'date, id'

    asset_id = fields.Many2one('l10n_co.fixed.asset', 'Activo Fijo', required=True, ondelete='cascade')
    date = fields.Date('Fecha', required=True)

    amount_fiscal = fields.Monetary('Depreciación Fiscal', currency_field='currency_id', required=True)
    amount_niif = fields.Monetary('Depreciación NIIF', currency_field='currency_id', required=True)
    amount_difference = fields.Monetary('Diferencia', currency_field='currency_id',
                                        compute='_compute_difference', store=True)

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('posted', 'Contabilizado'),
    ], string='Estado', default='draft', required=True)

    move_id = fields.Many2one('account.move', 'Asiento Contable', readonly=True)

    currency_id = fields.Many2one('res.currency', related='asset_id.currency_id', readonly=True)
    company_id = fields.Many2one('res.company', related='asset_id.company_id', readonly=True, store=True)

    @api.depends('amount_fiscal', 'amount_niif')
    def _compute_difference(self):
        for line in self:
            line.amount_difference = line.amount_niif - line.amount_fiscal

    def action_post(self):
        """Contabilizar depreciación"""
        for line in self:
            if line.state == 'posted':
                continue

            asset = line.asset_id
            category = asset.category_id

            # Crear asiento contable
            move_vals = {
                'date': line.date,
                'journal_id': self.env['account.journal'].search([
                    ('type', '=', 'general'),
                    ('company_id', '=', asset.company_id.id)
                ], limit=1).id,
                'ref': f'Depreciación {asset.code} - {line.date}',
                'line_ids': [
                    # Débito: Gasto de depreciación
                    (0, 0, {
                        'account_id': category.expense_account_id.id,
                        'name': f'Depreciación {asset.name}',
                        'debit': line.amount_niif,
                        'credit': 0.0,
                    }),
                    # Crédito: Depreciación acumulada
                    (0, 0, {
                        'account_id': category.depreciation_account_id.id,
                        'name': f'Depreciación acumulada {asset.name}',
                        'debit': 0.0,
                        'credit': line.amount_niif,
                    }),
                ]
            }

            move = self.env['account.move'].create(move_vals)
            move.action_post()

            line.write({
                'state': 'posted',
                'move_id': move.id,
            })

        return True


class FixedAssetTransfer(models.Model):
    """Transferencias de activos fijos"""
    _name = 'l10n_co.fixed.asset.transfer'
    _description = 'Transferencia de Activo Fijo'
    _order = 'date desc'

    asset_id = fields.Many2one('l10n_co.fixed.asset', 'Activo', required=True, ondelete='cascade')
    date = fields.Date('Fecha', required=True, default=fields.Date.today)

    from_location = fields.Char('Ubicación Origen', required=True)
    to_location = fields.Char('Ubicación Destino', required=True)

    from_responsible_id = fields.Many2one('res.users', 'Responsable Origen')
    to_responsible_id = fields.Many2one('res.users', 'Responsable Destino', required=True)

    from_department_id = fields.Many2one('hr.department', 'Departamento Origen')
    to_department_id = fields.Many2one('hr.department', 'Departamento Destino')

    notes = fields.Text('Notas')
    state = fields.Selection([
        ('draft', 'Borrador'),
        ('done', 'Realizada'),
    ], string='Estado', default='draft')

    company_id = fields.Many2one('res.company', related='asset_id.company_id', store=True)

    def action_confirm(self):
        """Confirmar transferencia"""
        for transfer in self:
            transfer.asset_id.write({
                'location': transfer.to_location,
                'responsible_id': transfer.to_responsible_id.id,
                'department_id': transfer.to_department_id.id if transfer.to_department_id else False,
            })
            transfer.state = 'done'
        return True


class AccountsPayable(models.Model):
    """Gestión detallada de Cuentas por Pagar"""
    _name = 'l10n_co.accounts.payable'
    _description = 'Cuentas por Pagar'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'due_date, partner_id'

    name = fields.Char('Referencia', required=True, copy=False, default='Nuevo')
    partner_id = fields.Many2one('res.partner', 'Proveedor', required=True,
                                  domain="[('supplier_rank', '>', 0)]", tracking=True)

    invoice_id = fields.Many2one('account.move', 'Factura',
                                  domain="[('move_type', '=', 'in_invoice'), ('partner_id', '=', partner_id)]")

    invoice_date = fields.Date('Fecha Factura', required=True, tracking=True)
    due_date = fields.Date('Fecha Vencimiento', required=True, tracking=True)

    amount_total = fields.Monetary('Monto Total', required=True, currency_field='currency_id', tracking=True)
    amount_paid = fields.Monetary('Monto Pagado', currency_field='currency_id',
                                   compute='_compute_amounts', store=True)
    amount_residual = fields.Monetary('Saldo Pendiente', currency_field='currency_id',
                                       compute='_compute_amounts', store=True)

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('confirmed', 'Confirmada'),
        ('partial', 'Pago Parcial'),
        ('paid', 'Pagada'),
        ('overdue', 'Vencida'),
    ], string='Estado', default='draft', compute='_compute_state', store=True, tracking=True)

    days_overdue = fields.Integer('Días Vencidos', compute='_compute_days_overdue')
    aging_category = fields.Selection([
        ('current', 'Corriente'),
        ('1-30', '1-30 días'),
        ('31-60', '31-60 días'),
        ('61-90', '61-90 días'),
        ('90+', 'Más de 90 días'),
    ], string='Categoría de Antigüedad', compute='_compute_aging_category')

    payment_term_id = fields.Many2one('account.payment.term', 'Término de Pago')
    payment_ids = fields.One2many('l10n_co.payable.payment', 'payable_id', 'Pagos')

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    notes = fields.Text('Notas')

    @api.model
    def create(self, vals):
        if vals.get('name', 'Nuevo') == 'Nuevo':
            vals['name'] = self.env['ir.sequence'].next_by_code('l10n_co.accounts.payable') or 'Nuevo'
        return super().create(vals)

    @api.depends('payment_ids.amount', 'amount_total')
    def _compute_amounts(self):
        for record in self:
            paid = sum(record.payment_ids.filtered(lambda p: p.state == 'posted').mapped('amount'))
            record.amount_paid = paid
            record.amount_residual = record.amount_total - paid

    @api.depends('amount_residual', 'due_date', 'amount_total')
    def _compute_state(self):
        today = fields.Date.today()
        for record in self:
            if record.amount_residual <= 0:
                record.state = 'paid'
            elif record.amount_paid > 0:
                record.state = 'partial'
            elif record.due_date and record.due_date < today and record.amount_residual > 0:
                record.state = 'overdue'
            elif record.name != 'Nuevo':
                record.state = 'confirmed'
            else:
                record.state = 'draft'

    @api.depends('due_date')
    def _compute_days_overdue(self):
        today = fields.Date.today()
        for record in self:
            if record.due_date and record.due_date < today:
                delta = today - record.due_date
                record.days_overdue = delta.days
            else:
                record.days_overdue = 0

    @api.depends('days_overdue')
    def _compute_aging_category(self):
        for record in self:
            days = record.days_overdue
            if days <= 0:
                record.aging_category = 'current'
            elif days <= 30:
                record.aging_category = '1-30'
            elif days <= 60:
                record.aging_category = '31-60'
            elif days <= 90:
                record.aging_category = '61-90'
            else:
                record.aging_category = '90+'

    def action_create_payment(self):
        """Crear pago para esta cuenta"""
        self.ensure_one()
        return {
            'name': 'Registrar Pago',
            'type': 'ir.actions.act_window',
            'res_model': 'l10n_co.payable.payment',
            'view_mode': 'form',
            'context': {
                'default_payable_id': self.id,
                'default_partner_id': self.partner_id.id,
                'default_amount': self.amount_residual,
            },
            'target': 'new',
        }


class PayablePayment(models.Model):
    """Pagos de cuentas por pagar"""
    _name = 'l10n_co.payable.payment'
    _description = 'Pago de Cuenta por Pagar'
    _order = 'payment_date desc'

    payable_id = fields.Many2one('l10n_co.accounts.payable', 'Cuenta por Pagar', required=True, ondelete='cascade')
    partner_id = fields.Many2one('res.partner', related='payable_id.partner_id', store=True)

    payment_date = fields.Date('Fecha de Pago', required=True, default=fields.Date.today)
    amount = fields.Monetary('Monto', required=True, currency_field='currency_id')

    payment_method = fields.Selection([
        ('cash', 'Efectivo'),
        ('check', 'Cheque'),
        ('transfer', 'Transferencia'),
        ('card', 'Tarjeta'),
        ('other', 'Otro'),
    ], string='Método de Pago', required=True, default='transfer')

    reference = fields.Char('Referencia')

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('posted', 'Contabilizado'),
        ('cancelled', 'Cancelado'),
    ], string='Estado', default='draft')

    move_id = fields.Many2one('account.move', 'Asiento Contable', readonly=True)

    company_id = fields.Many2one('res.company', related='payable_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    notes = fields.Text('Notas')

    def action_post(self):
        """Contabilizar pago"""
        for payment in self:
            # Crear asiento contable
            # (Simplificado - en producción integrar con account.payment)
            payment.state = 'posted'
        return True


class CashFlowManagement(models.Model):
    """Gestión de Flujo de Caja y Tesorería"""
    _name = 'l10n_co.cash.flow'
    _description = 'Flujo de Caja'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc'

    name = fields.Char('Referencia', required=True, default='Nuevo')
    date = fields.Date('Fecha', required=True, default=fields.Date.today, tracking=True)
    period = fields.Selection([
        ('daily', 'Diario'),
        ('weekly', 'Semanal'),
        ('monthly', 'Mensual'),
        ('yearly', 'Anual'),
    ], string='Período', required=True, default='monthly')

    # Saldos
    opening_balance = fields.Monetary('Saldo Inicial', currency_field='currency_id', tracking=True)
    closing_balance = fields.Monetary('Saldo Final', currency_field='currency_id',
                                       compute='_compute_closing_balance', store=True)

    # Ingresos
    total_income = fields.Monetary('Total Ingresos', currency_field='currency_id',
                                    compute='_compute_totals', store=True)
    # Egresos
    total_expenses = fields.Monetary('Total Egresos', currency_field='currency_id',
                                      compute='_compute_totals', store=True)

    # Flujo neto
    net_cash_flow = fields.Monetary('Flujo Neto', currency_field='currency_id',
                                     compute='_compute_totals', store=True)

    # Líneas de movimiento
    line_ids = fields.One2many('l10n_co.cash.flow.line', 'cash_flow_id', 'Movimientos')

    # Proyecciones
    is_projection = fields.Boolean('Es Proyección', default=False)
    projected_income = fields.Monetary('Ingresos Proyectados', currency_field='currency_id')
    projected_expenses = fields.Monetary('Egresos Proyectados', currency_field='currency_id')

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('confirmed', 'Confirmado'),
        ('closed', 'Cerrado'),
    ], string='Estado', default='draft', tracking=True)

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    notes = fields.Text('Notas')

    @api.model
    def create(self, vals):
        if vals.get('name', 'Nuevo') == 'Nuevo':
            vals['name'] = self.env['ir.sequence'].next_by_code('l10n_co.cash.flow') or 'Nuevo'
        return super().create(vals)

    @api.depends('line_ids.amount', 'line_ids.type')
    def _compute_totals(self):
        for record in self:
            income_lines = record.line_ids.filtered(lambda l: l.type == 'income')
            expense_lines = record.line_ids.filtered(lambda l: l.type == 'expense')

            record.total_income = sum(income_lines.mapped('amount'))
            record.total_expenses = sum(expense_lines.mapped('amount'))
            record.net_cash_flow = record.total_income - record.total_expenses

    @api.depends('opening_balance', 'net_cash_flow')
    def _compute_closing_balance(self):
        for record in self:
            record.closing_balance = record.opening_balance + record.net_cash_flow

    def action_confirm(self):
        """Confirmar flujo de caja"""
        self.write({'state': 'confirmed'})
        return True


class CashFlowLine(models.Model):
    """Líneas de movimiento de flujo de caja"""
    _name = 'l10n_co.cash.flow.line'
    _description = 'Movimiento de Flujo de Caja'
    _order = 'date, id'

    cash_flow_id = fields.Many2one('l10n_co.cash.flow', 'Flujo de Caja', required=True, ondelete='cascade')
    date = fields.Date('Fecha', required=True, default=fields.Date.today)

    name = fields.Char('Descripción', required=True)
    type = fields.Selection([
        ('income', 'Ingreso'),
        ('expense', 'Egreso'),
    ], string='Tipo', required=True)

    category = fields.Selection([
        ('sales', 'Ventas'),
        ('collections', 'Cobros'),
        ('loans', 'Préstamos'),
        ('purchases', 'Compras'),
        ('payroll', 'Nómina'),
        ('taxes', 'Impuestos'),
        ('payments', 'Pagos a Proveedores'),
        ('other', 'Otros'),
    ], string='Categoría', required=True)

    amount = fields.Monetary('Monto', required=True, currency_field='currency_id')

    partner_id = fields.Many2one('res.partner', 'Contacto')
    account_id = fields.Many2one('account.account', 'Cuenta Contable')

    company_id = fields.Many2one('res.company', related='cash_flow_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)


class FinancialObligation(models.Model):
    """Obligaciones Financieras (Préstamos, Créditos)"""
    _name = 'l10n_co.financial.obligation'
    _description = 'Obligación Financiera'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_start desc'

    name = fields.Char('Número de Crédito', required=True, tracking=True)
    financial_entity = fields.Char('Entidad Financiera', required=True, tracking=True)

    obligation_type = fields.Selection([
        ('loan', 'Préstamo'),
        ('credit_line', 'Línea de Crédito'),
        ('leasing', 'Leasing'),
        ('other', 'Otro'),
    ], string='Tipo', required=True, default='loan', tracking=True)

    date_start = fields.Date('Fecha de Inicio', required=True, tracking=True)
    date_end = fields.Date('Fecha de Vencimiento', required=True, tracking=True)

    principal_amount = fields.Monetary('Monto Principal', required=True, currency_field='currency_id', tracking=True)
    interest_rate = fields.Float('Tasa de Interés (%)', required=True, tracking=True)
    interest_type = fields.Selection([
        ('fixed', 'Fija'),
        ('variable', 'Variable'),
    ], string='Tipo de Interés', default='fixed', required=True)

    payment_frequency = fields.Selection([
        ('monthly', 'Mensual'),
        ('quarterly', 'Trimestral'),
        ('semiannual', 'Semestral'),
        ('annual', 'Anual'),
    ], string='Frecuencia de Pago', default='monthly', required=True)

    payment_amount = fields.Monetary('Cuota', currency_field='currency_id',
                                      compute='_compute_payment_amount', store=True)

    # Saldos
    balance_principal = fields.Monetary('Saldo Capital', currency_field='currency_id',
                                         compute='_compute_balances', store=True)
    balance_interest = fields.Monetary('Intereses Pendientes', currency_field='currency_id',
                                        compute='_compute_balances', store=True)
    total_paid = fields.Monetary('Total Pagado', currency_field='currency_id',
                                  compute='_compute_balances', store=True)

    # Tabla de amortización
    amortization_line_ids = fields.One2many('l10n_co.financial.obligation.amortization',
                                             'obligation_id', 'Tabla de Amortización')

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('active', 'Activa'),
        ('paid', 'Pagada'),
        ('cancelled', 'Cancelada'),
    ], string='Estado', default='draft', tracking=True)

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    notes = fields.Text('Notas')

    @api.depends('principal_amount', 'interest_rate', 'date_start', 'date_end', 'payment_frequency')
    def _compute_payment_amount(self):
        for record in self:
            if not record.principal_amount or not record.interest_rate or not record.date_start or not record.date_end:
                record.payment_amount = 0
                continue

            # Calcular número de períodos
            months = (record.date_end.year - record.date_start.year) * 12 + \
                     (record.date_end.month - record.date_start.month)

            if record.payment_frequency == 'monthly':
                periods = months
            elif record.payment_frequency == 'quarterly':
                periods = months / 3
            elif record.payment_frequency == 'semiannual':
                periods = months / 6
            elif record.payment_frequency == 'annual':
                periods = months / 12
            else:
                periods = months

            if periods <= 0:
                record.payment_amount = 0
                continue

            # Tasa de interés por período
            rate_per_period = (record.interest_rate / 100) / (12 / (months / periods if periods > 0 else 1))

            # Fórmula de cuota fija (sistema francés)
            if rate_per_period > 0:
                record.payment_amount = record.principal_amount * \
                    (rate_per_period * math.pow(1 + rate_per_period, periods)) / \
                    (math.pow(1 + rate_per_period, periods) - 1)
            else:
                record.payment_amount = record.principal_amount / periods

    @api.depends('amortization_line_ids.principal_paid', 'amortization_line_ids.interest_paid')
    def _compute_balances(self):
        for record in self:
            paid_lines = record.amortization_line_ids.filtered(lambda l: l.state == 'paid')

            principal_paid = sum(paid_lines.mapped('principal_paid'))
            interest_paid = sum(paid_lines.mapped('interest_paid'))

            record.balance_principal = record.principal_amount - principal_paid
            record.balance_interest = sum(record.amortization_line_ids.filtered(
                lambda l: l.state != 'paid').mapped('interest_amount'))
            record.total_paid = principal_paid + interest_paid

    def action_generate_amortization(self):
        """Generar tabla de amortización"""
        self.ensure_one()

        # Eliminar líneas existentes
        self.amortization_line_ids.unlink()

        if not self.principal_amount or not self.date_start or not self.date_end:
            raise ValidationError(_('Complete todos los campos requeridos.'))

        # Calcular períodos
        months = (self.date_end.year - self.date_start.year) * 12 + \
                 (self.date_end.month - self.date_start.month)

        if self.payment_frequency == 'monthly':
            periods = months
            period_months = 1
        elif self.payment_frequency == 'quarterly':
            periods = int(months / 3)
            period_months = 3
        elif self.payment_frequency == 'semiannual':
            periods = int(months / 6)
            period_months = 6
        elif self.payment_frequency == 'annual':
            periods = int(months / 12)
            period_months = 12
        else:
            periods = months
            period_months = 1

        balance = self.principal_amount
        current_date = self.date_start
        rate_per_period = (self.interest_rate / 100) / (12 / period_months)

        for period in range(1, int(periods) + 1):
            current_date = self.date_start + relativedelta(months=period_months * period)

            interest = balance * rate_per_period
            principal = self.payment_amount - interest
            balance -= principal

            # Ajustar última cuota por redondeos
            if period == periods:
                principal += balance
                balance = 0

            self.env['l10n_co.financial.obligation.amortization'].create({
                'obligation_id': self.id,
                'period': period,
                'date': current_date,
                'payment_amount': self.payment_amount,
                'principal_amount': principal,
                'interest_amount': interest,
                'balance': max(balance, 0),
                'state': 'pending',
            })

        self.state = 'active'
        return True


class FinancialObligationAmortization(models.Model):
    """Tabla de amortización de obligaciones financieras"""
    _name = 'l10n_co.financial.obligation.amortization'
    _description = 'Amortización de Obligación Financiera'
    _order = 'period'

    obligation_id = fields.Many2one('l10n_co.financial.obligation', 'Obligación', required=True, ondelete='cascade')
    period = fields.Integer('Período', required=True)
    date = fields.Date('Fecha de Pago', required=True)

    payment_amount = fields.Monetary('Cuota Total', currency_field='currency_id', required=True)
    principal_amount = fields.Monetary('Capital', currency_field='currency_id', required=True)
    interest_amount = fields.Monetary('Interés', currency_field='currency_id', required=True)
    balance = fields.Monetary('Saldo', currency_field='currency_id', required=True)

    principal_paid = fields.Monetary('Capital Pagado', currency_field='currency_id', default=0)
    interest_paid = fields.Monetary('Interés Pagado', currency_field='currency_id', default=0)
    payment_date = fields.Date('Fecha Real de Pago')

    state = fields.Selection([
        ('pending', 'Pendiente'),
        ('paid', 'Pagado'),
        ('overdue', 'Vencido'),
    ], string='Estado', default='pending', compute='_compute_state', store=True)

    company_id = fields.Many2one('res.company', related='obligation_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    @api.depends('date', 'principal_paid', 'interest_paid', 'principal_amount', 'interest_amount')
    def _compute_state(self):
        today = fields.Date.today()
        for line in self:
            if line.principal_paid >= line.principal_amount and line.interest_paid >= line.interest_amount:
                line.state = 'paid'
            elif line.date < today:
                line.state = 'overdue'
            else:
                line.state = 'pending'

    def action_register_payment(self):
        """Registrar pago de cuota"""
        self.ensure_one()
        self.write({
            'principal_paid': self.principal_amount,
            'interest_paid': self.interest_amount,
            'payment_date': fields.Date.today(),
        })
        return True
