# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta


class CostCenter(models.Model):
    """Centros de Costo para contabilidad analítica"""
    _name = 'l10n_co.cost.center'
    _description = 'Centro de Costo'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _parent_name = "parent_id"
    _parent_store = True
    _rec_name = 'complete_name'
    _order = 'complete_name'

    name = fields.Char('Nombre', required=True, tracking=True)
    code = fields.Char('Código', required=True, tracking=True)
    complete_name = fields.Char('Nombre Completo', compute='_compute_complete_name',
                                 recursive=True, store=True)

    parent_id = fields.Many2one('l10n_co.cost.center', 'Centro de Costo Padre',
                                index=True, ondelete='restrict')
    parent_path = fields.Char(index=True)
    child_ids = fields.One2many('l10n_co.cost.center', 'parent_id', 'Centros de Costo Hijos')

    cost_center_type = fields.Selection([
        ('administrative', 'Administrativo'),
        ('production', 'Producción'),
        ('sales', 'Ventas'),
        ('distribution', 'Distribución'),
        ('service', 'Servicio'),
        ('project', 'Proyecto'),
        ('other', 'Otro'),
    ], string='Tipo', required=True, default='administrative', tracking=True)

    responsible_id = fields.Many2one('res.users', 'Responsable', tracking=True)
    department_id = fields.Many2one('hr.department', 'Departamento')

    # Control presupuestal
    has_budget = fields.Boolean('Tiene Presupuesto', default=False)
    budget_amount = fields.Monetary('Monto Presupuestado', currency_field='currency_id')

    # Análisis
    executed_amount = fields.Monetary('Monto Ejecutado', currency_field='currency_id',
                                       compute='_compute_executed_amount')
    available_amount = fields.Monetary('Monto Disponible', currency_field='currency_id',
                                        compute='_compute_available_amount')
    execution_percentage = fields.Float('% Ejecución', compute='_compute_execution_percentage')

    active = fields.Boolean('Activo', default=True)
    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    description = fields.Text('Descripción')

    _sql_constraints = [
        ('code_unique', 'unique(code, company_id)', 'El código del centro de costo debe ser único por compañía!')
    ]

    @api.depends('name', 'parent_id.complete_name')
    def _compute_complete_name(self):
        for center in self:
            if center.parent_id:
                center.complete_name = f'{center.parent_id.complete_name} / {center.name}'
            else:
                center.complete_name = center.name

    @api.depends('budget_amount')
    def _compute_executed_amount(self):
        """Calcular monto ejecutado desde movimientos contables"""
        for center in self:
            # Buscar líneas de asientos contables con este centro de costo
            move_lines = self.env['account.move.line'].search([
                ('cost_center_id', '=', center.id),
                ('parent_state', '=', 'posted'),
            ])
            center.executed_amount = sum(move_lines.mapped('debit')) - sum(move_lines.mapped('credit'))

    @api.depends('budget_amount', 'executed_amount')
    def _compute_available_amount(self):
        for center in self:
            center.available_amount = center.budget_amount - abs(center.executed_amount)

    @api.depends('budget_amount', 'executed_amount')
    def _compute_execution_percentage(self):
        for center in self:
            if center.budget_amount > 0:
                center.execution_percentage = (abs(center.executed_amount) / center.budget_amount) * 100
            else:
                center.execution_percentage = 0.0


class AccountMoveLine(models.Model):
    """Extender líneas de asientos para incluir centro de costo"""
    _inherit = 'account.move.line'

    cost_center_id = fields.Many2one('l10n_co.cost.center', 'Centro de Costo',
                                      index=True, tracking=True)


class InventoryCosting(models.Model):
    """Costeo de Inventarios - Proceso mensual"""
    _name = 'l10n_co.inventory.costing'
    _description = 'Costeo de Inventarios'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc'

    name = fields.Char('Referencia', required=True, default='Nuevo')
    date = fields.Date('Fecha de Costeo', required=True, default=fields.Date.today, tracking=True)
    period_id = fields.Char('Período', compute='_compute_period', store=True)

    costing_method = fields.Selection([
        ('average', 'Promedio Ponderado'),
        ('fifo', 'FIFO (Primero en Entrar, Primero en Salir)'),
        ('standard', 'Costo Estándar'),
    ], string='Método de Costeo', required=True, default='average', tracking=True)

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('calculated', 'Calculado'),
        ('posted', 'Contabilizado'),
        ('cancelled', 'Cancelado'),
    ], string='Estado', default='draft', required=True, tracking=True)

    line_ids = fields.One2many('l10n_co.inventory.costing.line', 'costing_id', 'Líneas de Costeo')

    total_cost = fields.Monetary('Costo Total', currency_field='currency_id',
                                  compute='_compute_totals', store=True)
    total_quantity = fields.Float('Cantidad Total', compute='_compute_totals', store=True)

    move_id = fields.Many2one('account.move', 'Asiento Contable', readonly=True)

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    notes = fields.Text('Notas')

    @api.model
    def create(self, vals):
        if vals.get('name', 'Nuevo') == 'Nuevo':
            vals['name'] = self.env['ir.sequence'].next_by_code('l10n_co.inventory.costing') or 'COST'
        return super().create(vals)

    @api.depends('date')
    def _compute_period(self):
        for record in self:
            if record.date:
                record.period_id = record.date.strftime('%Y-%m')
            else:
                record.period_id = False

    @api.depends('line_ids.total_cost', 'line_ids.quantity_out')
    def _compute_totals(self):
        for record in self:
            record.total_cost = sum(record.line_ids.mapped('total_cost'))
            record.total_quantity = sum(record.line_ids.mapped('quantity_out'))

    def action_calculate_costing(self):
        """Calcular costeo de inventarios"""
        self.ensure_one()

        # Limpiar líneas existentes
        self.line_ids.unlink()

        # Obtener todos los productos con movimientos en el período
        products = self.env['product.product'].search([
            ('type', '=', 'product'),
        ])

        for product in products:
            # Obtener movimientos de salida del mes
            stock_moves_out = self.env['stock.move'].search([
                ('product_id', '=', product.id),
                ('state', '=', 'done'),
                ('date', '>=', self.date.replace(day=1)),
                ('date', '<=', self.date),
                ('location_id.usage', '=', 'internal'),
                ('location_dest_id.usage', '!=', 'internal'),
            ])

            if not stock_moves_out:
                continue

            qty_out = sum(stock_moves_out.mapped('product_uom_qty'))

            # Calcular costo según método
            if self.costing_method == 'average':
                unit_cost = product.standard_price
            elif self.costing_method == 'fifo':
                # Obtener costo FIFO (simplificado)
                unit_cost = product.standard_price
            else:  # standard
                unit_cost = product.standard_price

            total_cost = qty_out * unit_cost

            # Crear línea de costeo
            self.env['l10n_co.inventory.costing.line'].create({
                'costing_id': self.id,
                'product_id': product.id,
                'quantity_out': qty_out,
                'unit_cost': unit_cost,
                'total_cost': total_cost,
            })

        self.state = 'calculated'
        return True

    def action_post_costing(self):
        """Contabilizar costeo de inventarios"""
        self.ensure_one()

        if self.state != 'calculated':
            raise ValidationError(_('Debe calcular el costeo antes de contabilizarlo.'))

        # Crear asiento contable
        move_vals = {
            'date': self.date,
            'journal_id': self.env['account.journal'].search([
                ('type', '=', 'general'),
                ('company_id', '=', self.company_id.id)
            ], limit=1).id,
            'ref': f'Costeo de Inventarios {self.name}',
            'line_ids': []
        }

        # Cuenta de inventario y costo de ventas (configurar en la compañía)
        inventory_account = self.company_id.inventory_account_id
        cogs_account = self.company_id.cogs_account_id

        if not inventory_account or not cogs_account:
            raise ValidationError(_('Configure las cuentas de inventario y costo de ventas en la compañía.'))

        # Débito: Costo de Ventas, Crédito: Inventario
        move_vals['line_ids'].append((0, 0, {
            'account_id': cogs_account.id,
            'name': f'Costo de Ventas - {self.period_id}',
            'debit': self.total_cost,
            'credit': 0.0,
        }))

        move_vals['line_ids'].append((0, 0, {
            'account_id': inventory_account.id,
            'name': f'Inventario - {self.period_id}',
            'debit': 0.0,
            'credit': self.total_cost,
        }))

        move = self.env['account.move'].create(move_vals)
        move.action_post()

        self.write({
            'state': 'posted',
            'move_id': move.id,
        })

        return True


class InventoryCostingLine(models.Model):
    """Líneas de costeo de inventario"""
    _name = 'l10n_co.inventory.costing.line'
    _description = 'Línea de Costeo de Inventario'
    _order = 'product_id'

    costing_id = fields.Many2one('l10n_co.inventory.costing', 'Costeo', required=True, ondelete='cascade')
    product_id = fields.Many2one('product.product', 'Producto', required=True)

    quantity_out = fields.Float('Cantidad Salida', required=True)
    unit_cost = fields.Monetary('Costo Unitario', currency_field='currency_id', required=True)
    total_cost = fields.Monetary('Costo Total', currency_field='currency_id',
                                  compute='_compute_total', store=True)

    company_id = fields.Many2one('res.company', related='costing_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    @api.depends('quantity_out', 'unit_cost')
    def _compute_total(self):
        for line in self:
            line.total_cost = line.quantity_out * line.unit_cost


class AutomaticAccrual(models.Model):
    """Causación Automática - Diferidos, Anticipos, Provisiones"""
    _name = 'l10n_co.automatic.accrual'
    _description = 'Causación Automática'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc'

    name = fields.Char('Referencia', required=True, default='Nuevo')

    accrual_type = fields.Selection([
        ('deferred_expense', 'Gasto Diferido'),
        ('deferred_income', 'Ingreso Diferido'),
        ('advance_payment', 'Anticipo Recibido'),
        ('advance_given', 'Anticipo Entregado'),
        ('provision', 'Provisión'),
    ], string='Tipo de Causación', required=True, tracking=True)

    date_start = fields.Date('Fecha Inicio', required=True, tracking=True)
    date_end = fields.Date('Fecha Fin', required=True, tracking=True)

    total_amount = fields.Monetary('Monto Total', required=True, currency_field='currency_id', tracking=True)

    frequency = fields.Selection([
        ('monthly', 'Mensual'),
        ('quarterly', 'Trimestral'),
        ('semiannual', 'Semestral'),
        ('annual', 'Anual'),
    ], string='Frecuencia', required=True, default='monthly')

    # Cuentas contables
    deferred_account_id = fields.Many2one('account.account', 'Cuenta Diferido/Anticipo', required=True)
    expense_income_account_id = fields.Many2one('account.account', 'Cuenta Gasto/Ingreso', required=True)

    partner_id = fields.Many2one('res.partner', 'Contacto')
    cost_center_id = fields.Many2one('l10n_co.cost.center', 'Centro de Costo')

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('active', 'Activo'),
        ('completed', 'Completado'),
        ('cancelled', 'Cancelado'),
    ], string='Estado', default='draft', required=True, tracking=True)

    accrual_line_ids = fields.One2many('l10n_co.automatic.accrual.line', 'accrual_id',
                                        'Líneas de Causación')

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    description = fields.Text('Descripción')

    @api.model
    def create(self, vals):
        if vals.get('name', 'Nuevo') == 'Nuevo':
            vals['name'] = self.env['ir.sequence'].next_by_code('l10n_co.automatic.accrual') or 'ACR'
        return super().create(vals)

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        for record in self:
            if record.date_start >= record.date_end:
                raise ValidationError(_('La fecha de fin debe ser posterior a la fecha de inicio.'))

    def action_generate_accrual_schedule(self):
        """Generar cronograma de causación"""
        self.ensure_one()

        # Limpiar líneas existentes
        self.accrual_line_ids.unlink()

        # Calcular número de períodos
        months = (self.date_end.year - self.date_start.year) * 12 + \
                 (self.date_end.month - self.date_start.month)

        if self.frequency == 'monthly':
            periods = months
            period_months = 1
        elif self.frequency == 'quarterly':
            periods = int(months / 3)
            period_months = 3
        elif self.frequency == 'semiannual':
            periods = int(months / 6)
            period_months = 6
        elif self.frequency == 'annual':
            periods = int(months / 12)
            period_months = 12
        else:
            periods = months
            period_months = 1

        if periods <= 0:
            raise ValidationError(_('El período debe generar al menos una causación.'))

        amount_per_period = self.total_amount / periods
        current_date = self.date_start

        for period in range(1, int(periods) + 1):
            current_date = self.date_start + relativedelta(months=period_months * period)

            # Ajustar última cuota por redondeos
            if period == periods:
                accrued_so_far = amount_per_period * (periods - 1)
                amount_per_period = self.total_amount - accrued_so_far

            self.env['l10n_co.automatic.accrual.line'].create({
                'accrual_id': self.id,
                'period': period,
                'date': current_date,
                'amount': amount_per_period,
                'state': 'draft',
            })

        self.state = 'active'
        return True

    def action_process_accruals(self):
        """Procesar causaciones pendientes del mes actual"""
        today = fields.Date.today()

        for accrual in self:
            if accrual.state != 'active':
                continue

            # Buscar líneas pendientes hasta hoy
            lines_to_post = accrual.accrual_line_ids.filtered(
                lambda l: l.state == 'draft' and l.date <= today
            )

            for line in lines_to_post:
                line.action_post()

        return True


class AutomaticAccrualLine(models.Model):
    """Líneas de causación automática"""
    _name = 'l10n_co.automatic.accrual.line'
    _description = 'Línea de Causación Automática'
    _order = 'date'

    accrual_id = fields.Many2one('l10n_co.automatic.accrual', 'Causación', required=True, ondelete='cascade')
    period = fields.Integer('Período', required=True)
    date = fields.Date('Fecha', required=True)
    amount = fields.Monetary('Monto', currency_field='currency_id', required=True)

    state = fields.Selection([
        ('draft', 'Pendiente'),
        ('posted', 'Contabilizado'),
    ], string='Estado', default='draft', required=True)

    move_id = fields.Many2one('account.move', 'Asiento Contable', readonly=True)

    company_id = fields.Many2one('res.company', related='accrual_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    def action_post(self):
        """Contabilizar causación"""
        for line in self:
            if line.state == 'posted':
                continue

            accrual = line.accrual_id

            # Determinar débito y crédito según tipo
            if accrual.accrual_type in ['deferred_expense', 'advance_given']:
                # Débito: Gasto/Expense, Crédito: Diferido/Anticipo
                debit_account = accrual.expense_income_account_id
                credit_account = accrual.deferred_account_id
                description = f'Causación {accrual.name} - Período {line.period}'
            else:  # deferred_income, advance_payment, provision
                # Débito: Diferido/Anticipo, Crédito: Ingreso
                debit_account = accrual.deferred_account_id
                credit_account = accrual.expense_income_account_id
                description = f'Causación {accrual.name} - Período {line.period}'

            # Crear asiento
            move_vals = {
                'date': line.date,
                'journal_id': self.env['account.journal'].search([
                    ('type', '=', 'general'),
                    ('company_id', '=', accrual.company_id.id)
                ], limit=1).id,
                'ref': description,
                'line_ids': [
                    (0, 0, {
                        'account_id': debit_account.id,
                        'name': description,
                        'debit': line.amount,
                        'credit': 0.0,
                        'partner_id': accrual.partner_id.id if accrual.partner_id else False,
                        'cost_center_id': accrual.cost_center_id.id if accrual.cost_center_id else False,
                    }),
                    (0, 0, {
                        'account_id': credit_account.id,
                        'name': description,
                        'debit': 0.0,
                        'credit': line.amount,
                        'partner_id': accrual.partner_id.id if accrual.partner_id else False,
                        'cost_center_id': accrual.cost_center_id.id if accrual.cost_center_id else False,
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


class ResCompany(models.Model):
    """Extender compañía para cuentas de costeo"""
    _inherit = 'res.company'

    inventory_account_id = fields.Many2one('account.account', 'Cuenta de Inventario')
    cogs_account_id = fields.Many2one('account.account', 'Cuenta Costo de Ventas')
