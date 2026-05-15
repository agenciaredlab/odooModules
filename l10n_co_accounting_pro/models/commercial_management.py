# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime
from dateutil.relativedelta import relativedelta
import calendar


class RecurringInvoicing(models.Model):
    """Facturación Recurrente y Suscripciones"""
    _name = 'l10n_co.recurring.invoicing'
    _description = 'Facturación Recurrente'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'next_invoice_date'

    name = fields.Char('Referencia', required=True, copy=False, default='Nuevo', tracking=True)

    subscription_type = fields.Selection([
        ('service', 'Servicio Recurrente'),
        ('maintenance', 'Mantenimiento'),
        ('rent', 'Arrendamiento'),
        ('membership', 'Membresía'),
        ('license', 'Licencia de Software'),
        ('other', 'Otro'),
    ], string='Tipo de Suscripción', required=True, default='service', tracking=True)

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('active', 'Activa'),
        ('suspended', 'Suspendida'),
        ('cancelled', 'Cancelada'),
        ('finished', 'Finalizada'),
    ], string='Estado', default='draft', required=True, tracking=True)

    # Cliente
    partner_id = fields.Many2one('res.partner', 'Cliente', required=True, tracking=True)

    # Fechas
    start_date = fields.Date('Fecha de Inicio', required=True, default=fields.Date.today, tracking=True)
    end_date = fields.Date('Fecha de Fin', help='Dejar vacío para suscripción indefinida')
    next_invoice_date = fields.Date('Próxima Facturación', required=True, compute='_compute_next_invoice_date',
                                      store=True, tracking=True)

    # Frecuencia
    frequency = fields.Selection([
        ('daily', 'Diaria'),
        ('weekly', 'Semanal'),
        ('biweekly', 'Quincenal'),
        ('monthly', 'Mensual'),
        ('quarterly', 'Trimestral'),
        ('semiannual', 'Semestral'),
        ('annual', 'Anual'),
    ], string='Frecuencia', required=True, default='monthly', tracking=True)

    day_of_month = fields.Integer('Día del Mes', default=1, help='Día en que se genera la factura (1-31)')

    # Productos/Servicios
    line_ids = fields.One2many('l10n_co.recurring.invoicing.line', 'recurring_id', 'Líneas de Suscripción')

    # Montos
    subtotal = fields.Monetary('Subtotal', currency_field='currency_id', compute='_compute_amounts', store=True)
    tax_amount = fields.Monetary('Impuestos', currency_field='currency_id', compute='_compute_amounts', store=True)
    total_amount = fields.Monetary('Total', currency_field='currency_id', compute='_compute_amounts', store=True)

    # Facturación
    invoice_ids = fields.One2many('account.move', 'recurring_invoicing_id', 'Facturas Generadas')
    invoice_count = fields.Integer('Número de Facturas', compute='_compute_invoice_count')

    # Pagos automáticos
    auto_send_invoice = fields.Boolean('Enviar Factura Automáticamente', default=True)
    payment_method_id = fields.Many2one('account.payment.method', 'Método de Pago Predeterminado')

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    notes = fields.Text('Notas')

    @api.model
    def create(self, vals):
        if vals.get('name', 'Nuevo') == 'Nuevo':
            vals['name'] = self.env['ir.sequence'].next_by_code('l10n_co.recurring.invoicing') or 'RECUR'
        return super().create(vals)

    @api.depends('start_date', 'frequency', 'invoice_ids.invoice_date')
    def _compute_next_invoice_date(self):
        for record in self:
            if record.state != 'active':
                record.next_invoice_date = record.start_date
                continue

            # Obtener última factura generada
            last_invoice = record.invoice_ids.sorted('invoice_date', reverse=True)[:1]

            if last_invoice:
                base_date = last_invoice.invoice_date
            else:
                base_date = record.start_date

            # Calcular próxima fecha según frecuencia
            if record.frequency == 'daily':
                next_date = base_date + relativedelta(days=1)
            elif record.frequency == 'weekly':
                next_date = base_date + relativedelta(weeks=1)
            elif record.frequency == 'biweekly':
                next_date = base_date + relativedelta(weeks=2)
            elif record.frequency == 'monthly':
                next_date = base_date + relativedelta(months=1)
            elif record.frequency == 'quarterly':
                next_date = base_date + relativedelta(months=3)
            elif record.frequency == 'semiannual':
                next_date = base_date + relativedelta(months=6)
            elif record.frequency == 'annual':
                next_date = base_date + relativedelta(years=1)
            else:
                next_date = base_date

            record.next_invoice_date = next_date

    @api.depends('line_ids.subtotal', 'line_ids.tax_amount')
    def _compute_amounts(self):
        for record in self:
            record.subtotal = sum(record.line_ids.mapped('subtotal'))
            record.tax_amount = sum(record.line_ids.mapped('tax_amount'))
            record.total_amount = record.subtotal + record.tax_amount

    @api.depends('invoice_ids')
    def _compute_invoice_count(self):
        for record in self:
            record.invoice_count = len(record.invoice_ids)

    def action_activate(self):
        """Activar suscripción"""
        self.write({'state': 'active'})
        return True

    def action_suspend(self):
        """Suspender suscripción"""
        self.write({'state': 'suspended'})
        return True

    def action_cancel(self):
        """Cancelar suscripción"""
        self.write({'state': 'cancelled'})
        return True

    def action_generate_invoice(self):
        """Generar factura de la suscripción"""
        self.ensure_one()

        if self.state != 'active':
            raise ValidationError(_('La suscripción debe estar activa para generar facturas.'))

        # Crear factura
        invoice_vals = {
            'move_type': 'out_invoice',
            'partner_id': self.partner_id.id,
            'invoice_date': fields.Date.today(),
            'invoice_origin': self.name,
            'recurring_invoicing_id': self.id,
            'invoice_line_ids': [],
        }

        # Agregar líneas
        for line in self.line_ids:
            invoice_vals['invoice_line_ids'].append((0, 0, {
                'product_id': line.product_id.id,
                'name': line.description or line.product_id.name,
                'quantity': line.quantity,
                'price_unit': line.price_unit,
                'tax_ids': [(6, 0, line.product_id.taxes_id.ids)],
            }))

        invoice = self.env['account.move'].create(invoice_vals)

        # Enviar por email si está configurado
        if self.auto_send_invoice:
            template = self.env.ref('account.email_template_edi_invoice', raise_if_not_found=False)
            if template:
                template.send_mail(invoice.id, force_send=True)

        return {
            'name': _('Factura Generada'),
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'view_mode': 'form',
            'res_id': invoice.id,
        }

    @api.model
    def _cron_generate_recurring_invoices(self):
        """CRON para generar facturas recurrentes"""
        today = fields.Date.today()

        recurring_invoices = self.search([
            ('state', '=', 'active'),
            ('next_invoice_date', '<=', today),
        ])

        for recurring in recurring_invoices:
            # Verificar si ya llegó a la fecha de fin
            if recurring.end_date and today > recurring.end_date:
                recurring.state = 'finished'
                continue

            recurring.action_generate_invoice()

        return True


class RecurringInvoicingLine(models.Model):
    """Líneas de facturación recurrente"""
    _name = 'l10n_co.recurring.invoicing.line'
    _description = 'Línea de Facturación Recurrente'
    _order = 'sequence, id'

    recurring_id = fields.Many2one('l10n_co.recurring.invoicing', 'Facturación Recurrente',
                                    required=True, ondelete='cascade')
    sequence = fields.Integer('Secuencia', default=10)

    product_id = fields.Many2one('product.product', 'Producto/Servicio', required=True)
    description = fields.Text('Descripción')

    quantity = fields.Float('Cantidad', required=True, default=1.0)
    price_unit = fields.Monetary('Precio Unitario', required=True, currency_field='currency_id')

    subtotal = fields.Monetary('Subtotal', currency_field='currency_id', compute='_compute_amounts', store=True)
    tax_amount = fields.Monetary('Impuestos', currency_field='currency_id', compute='_compute_amounts', store=True)
    total = fields.Monetary('Total', currency_field='currency_id', compute='_compute_amounts', store=True)

    company_id = fields.Many2one('res.company', related='recurring_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    @api.depends('quantity', 'price_unit')
    def _compute_amounts(self):
        for line in self:
            line.subtotal = line.quantity * line.price_unit
            # Calcular impuestos (simplificado)
            tax_rate = 0.19 if line.product_id.taxes_id else 0.0
            line.tax_amount = line.subtotal * tax_rate
            line.total = line.subtotal + line.tax_amount


class SalesCommission(models.Model):
    """Comisiones de Vendedores"""
    _name = 'l10n_co.sales.commission'
    _description = 'Comisión de Ventas'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'period desc'

    name = fields.Char('Referencia', compute='_compute_name', store=True)
    period = fields.Char('Período', required=True, tracking=True)
    date_from = fields.Date('Desde', required=True, tracking=True)
    date_to = fields.Date('Hasta', required=True, tracking=True)

    salesperson_id = fields.Many2one('res.users', 'Vendedor', required=True, tracking=True)

    commission_type = fields.Selection([
        ('sales', 'Por Ventas'),
        ('collection', 'Por Cobros'),
        ('products', 'Por Productos'),
        ('margin', 'Por Margen'),
        ('mixed', 'Mixto'),
    ], string='Tipo de Comisión', required=True, default='sales', tracking=True)

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('calculated', 'Calculado'),
        ('approved', 'Aprobado'),
        ('paid', 'Pagado'),
    ], string='Estado', default='draft', required=True, tracking=True)

    # Totales
    total_sales = fields.Monetary('Total Ventas', currency_field='currency_id',
                                    compute='_compute_totals', store=True)
    total_commission = fields.Monetary('Total Comisión', currency_field='currency_id',
                                        compute='_compute_totals', store=True)
    commission_rate = fields.Float('Tasa Comisión (%)', default=5.0)

    # Líneas
    line_ids = fields.One2many('l10n_co.sales.commission.line', 'commission_id', 'Líneas de Comisión')

    # Pago
    payment_id = fields.Many2one('account.payment', 'Pago Realizado', readonly=True)

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    notes = fields.Text('Notas')

    @api.depends('period', 'salesperson_id')
    def _compute_name(self):
        for record in self:
            record.name = f'Comisión {record.salesperson_id.name} - {record.period}'

    @api.depends('line_ids.sales_amount', 'line_ids.commission_amount')
    def _compute_totals(self):
        for record in self:
            record.total_sales = sum(record.line_ids.mapped('sales_amount'))
            record.total_commission = sum(record.line_ids.mapped('commission_amount'))

    def action_calculate_commission(self):
        """Calcular comisiones del período"""
        self.ensure_one()

        # Limpiar líneas existentes
        self.line_ids.unlink()

        if self.commission_type == 'sales':
            self._calculate_sales_commission()
        elif self.commission_type == 'collection':
            self._calculate_collection_commission()
        elif self.commission_type == 'products':
            self._calculate_product_commission()
        elif self.commission_type == 'margin':
            self._calculate_margin_commission()

        self.state = 'calculated'
        return True

    def _calculate_sales_commission(self):
        """Comisión por ventas facturadas"""
        invoices = self.env['account.move'].search([
            ('move_type', '=', 'out_invoice'),
            ('state', '=', 'posted'),
            ('invoice_date', '>=', self.date_from),
            ('invoice_date', '<=', self.date_to),
            ('invoice_user_id', '=', self.salesperson_id.id),
        ])

        for invoice in invoices:
            commission_amount = invoice.amount_total * (self.commission_rate / 100)

            self.env['l10n_co.sales.commission.line'].create({
                'commission_id': self.id,
                'invoice_id': invoice.id,
                'sales_amount': invoice.amount_total,
                'commission_rate': self.commission_rate,
                'commission_amount': commission_amount,
            })

    def _calculate_collection_commission(self):
        """Comisión por cobros realizados"""
        payments = self.env['account.payment'].search([
            ('payment_type', '=', 'inbound'),
            ('partner_type', '=', 'customer'),
            ('state', '=', 'posted'),
            ('date', '>=', self.date_from),
            ('date', '<=', self.date_to),
        ])

        for payment in payments:
            # Verificar si la factura corresponde al vendedor
            invoice = payment.reconciled_invoice_ids.filtered(
                lambda i: i.invoice_user_id == self.salesperson_id
            )[:1]

            if invoice:
                commission_amount = payment.amount * (self.commission_rate / 100)

                self.env['l10n_co.sales.commission.line'].create({
                    'commission_id': self.id,
                    'payment_id': payment.id,
                    'sales_amount': payment.amount,
                    'commission_rate': self.commission_rate,
                    'commission_amount': commission_amount,
                })

    def _calculate_product_commission(self):
        """Comisión por productos vendidos"""
        # Implementar según productos específicos con comisiones
        pass

    def _calculate_margin_commission(self):
        """Comisión sobre margen de utilidad"""
        # Implementar cálculo sobre margen
        pass

    def action_approve(self):
        """Aprobar comisiones"""
        self.write({'state': 'approved'})
        return True


class SalesCommissionLine(models.Model):
    """Líneas de comisión"""
    _name = 'l10n_co.sales.commission.line'
    _description = 'Línea de Comisión'
    _order = 'id desc'

    commission_id = fields.Many2one('l10n_co.sales.commission', 'Comisión', required=True, ondelete='cascade')

    invoice_id = fields.Many2one('account.move', 'Factura')
    payment_id = fields.Many2one('account.payment', 'Pago')

    sales_amount = fields.Monetary('Monto Venta', required=True, currency_field='currency_id')
    commission_rate = fields.Float('Tasa %', required=True)
    commission_amount = fields.Monetary('Comisión', required=True, currency_field='currency_id')

    company_id = fields.Many2one('res.company', related='commission_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)


class ProfitabilityAnalysis(models.Model):
    """Análisis de Rentabilidad"""
    _name = 'l10n_co.profitability.analysis'
    _description = 'Análisis de Rentabilidad'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_from desc'

    name = fields.Char('Nombre del Análisis', required=True)
    date_from = fields.Date('Desde', required=True)
    date_to = fields.Date('Hasta', required=True)

    analysis_type = fields.Selection([
        ('product', 'Por Producto'),
        ('category', 'Por Categoría'),
        ('customer', 'Por Cliente'),
        ('salesperson', 'Por Vendedor'),
        ('region', 'Por Región'),
        ('business_line', 'Por Línea de Negocio'),
    ], string='Tipo de Análisis', required=True, default='product')

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('calculated', 'Calculado'),
    ], string='Estado', default='draft')

    # Líneas de análisis
    line_ids = fields.One2many('l10n_co.profitability.analysis.line', 'analysis_id', 'Líneas de Análisis')

    # Totales
    total_revenue = fields.Monetary('Ingresos Totales', currency_field='currency_id',
                                     compute='_compute_totals', store=True)
    total_cost = fields.Monetary('Costos Totales', currency_field='currency_id',
                                  compute='_compute_totals', store=True)
    total_profit = fields.Monetary('Utilidad Total', currency_field='currency_id',
                                    compute='_compute_totals', store=True)
    profit_margin = fields.Float('Margen de Utilidad %', compute='_compute_totals', store=True)

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    @api.depends('line_ids.revenue', 'line_ids.cost', 'line_ids.profit')
    def _compute_totals(self):
        for record in self:
            record.total_revenue = sum(record.line_ids.mapped('revenue'))
            record.total_cost = sum(record.line_ids.mapped('cost'))
            record.total_profit = sum(record.line_ids.mapped('profit'))

            if record.total_revenue > 0:
                record.profit_margin = (record.total_profit / record.total_revenue) * 100
            else:
                record.profit_margin = 0.0

    def action_calculate(self):
        """Calcular análisis de rentabilidad"""
        self.ensure_one()

        # Limpiar líneas
        self.line_ids.unlink()

        if self.analysis_type == 'product':
            self._calculate_by_product()
        elif self.analysis_type == 'customer':
            self._calculate_by_customer()
        elif self.analysis_type == 'salesperson':
            self._calculate_by_salesperson()

        self.state = 'calculated'
        return True

    def _calculate_by_product(self):
        """Análisis por producto"""
        invoice_lines = self.env['account.move.line'].search([
            ('parent_state', '=', 'posted'),
            ('move_id.move_type', '=', 'out_invoice'),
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
                    'product': product,
                    'revenue': 0.0,
                    'quantity': 0.0,
                    'cost': 0.0,
                }

            products[product.id]['revenue'] += line.price_subtotal
            products[product.id]['quantity'] += line.quantity
            products[product.id]['cost'] += line.quantity * product.standard_price

        # Crear líneas
        for product_data in products.values():
            profit = product_data['revenue'] - product_data['cost']
            margin = (profit / product_data['revenue'] * 100) if product_data['revenue'] > 0 else 0

            self.env['l10n_co.profitability.analysis.line'].create({
                'analysis_id': self.id,
                'product_id': product_data['product'].id,
                'quantity': product_data['quantity'],
                'revenue': product_data['revenue'],
                'cost': product_data['cost'],
                'profit': profit,
                'margin': margin,
            })

    def _calculate_by_customer(self):
        """Análisis por cliente"""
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
                    'partner': partner,
                    'revenue': 0.0,
                    'cost': 0.0,
                }

            customers[partner.id]['revenue'] += invoice.amount_total
            # Calcular costo de productos vendidos
            for line in invoice.invoice_line_ids.filtered(lambda l: l.product_id):
                customers[partner.id]['cost'] += line.quantity * line.product_id.standard_price

        # Crear líneas
        for customer_data in customers.values():
            profit = customer_data['revenue'] - customer_data['cost']
            margin = (profit / customer_data['revenue'] * 100) if customer_data['revenue'] > 0 else 0

            self.env['l10n_co.profitability.analysis.line'].create({
                'analysis_id': self.id,
                'partner_id': customer_data['partner'].id,
                'revenue': customer_data['revenue'],
                'cost': customer_data['cost'],
                'profit': profit,
                'margin': margin,
            })

    def _calculate_by_salesperson(self):
        """Análisis por vendedor"""
        invoices = self.env['account.move'].search([
            ('move_type', '=', 'out_invoice'),
            ('state', '=', 'posted'),
            ('invoice_date', '>=', self.date_from),
            ('invoice_date', '<=', self.date_to),
            ('invoice_user_id', '!=', False),
        ])

        # Agrupar por vendedor
        salespeople = {}
        for invoice in invoices:
            salesperson = invoice.invoice_user_id
            if salesperson.id not in salespeople:
                salespeople[salesperson.id] = {
                    'user': salesperson,
                    'revenue': 0.0,
                    'cost': 0.0,
                }

            salespeople[salesperson.id]['revenue'] += invoice.amount_total
            for line in invoice.invoice_line_ids.filtered(lambda l: l.product_id):
                salespeople[salesperson.id]['cost'] += line.quantity * line.product_id.standard_price

        # Crear líneas
        for salesperson_data in salespeople.values():
            profit = salesperson_data['revenue'] - salesperson_data['cost']
            margin = (profit / salesperson_data['revenue'] * 100) if salesperson_data['revenue'] > 0 else 0

            self.env['l10n_co.profitability.analysis.line'].create({
                'analysis_id': self.id,
                'salesperson_id': salesperson_data['user'].id,
                'revenue': salesperson_data['revenue'],
                'cost': salesperson_data['cost'],
                'profit': profit,
                'margin': margin,
            })


class ProfitabilityAnalysisLine(models.Model):
    """Líneas de análisis de rentabilidad"""
    _name = 'l10n_co.profitability.analysis.line'
    _description = 'Línea de Análisis de Rentabilidad'
    _order = 'profit desc'

    analysis_id = fields.Many2one('l10n_co.profitability.analysis', 'Análisis', required=True, ondelete='cascade')

    product_id = fields.Many2one('product.product', 'Producto')
    partner_id = fields.Many2one('res.partner', 'Cliente')
    salesperson_id = fields.Many2one('res.users', 'Vendedor')

    quantity = fields.Float('Cantidad')
    revenue = fields.Monetary('Ingresos', required=True, currency_field='currency_id')
    cost = fields.Monetary('Costos', required=True, currency_field='currency_id')
    profit = fields.Monetary('Utilidad', required=True, currency_field='currency_id')
    margin = fields.Float('Margen %', required=True)

    company_id = fields.Many2one('res.company', related='analysis_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)


class AccountMove(models.Model):
    """Extender facturas para facturación recurrente"""
    _inherit = 'account.move'

    recurring_invoicing_id = fields.Many2one('l10n_co.recurring.invoicing', 'Facturación Recurrente', readonly=True)


class BreakEvenAnalysis(models.Model):
    """Análisis de Punto de Equilibrio"""
    _name = 'l10n_co.breakeven.analysis'
    _description = 'Análisis de Punto de Equilibrio'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc'

    name = fields.Char('Nombre del Análisis', required=True)
    date = fields.Date('Fecha', required=True, default=fields.Date.today)

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('calculated', 'Calculado'),
        ('validated', 'Validado'),
    ], string='Estado', default='draft', tracking=True)

    # Costos Fijos
    fixed_cost_ids = fields.One2many('l10n_co.breakeven.fixed.cost', 'breakeven_id', 'Costos Fijos')
    total_fixed_costs = fields.Monetary('Total Costos Fijos', currency_field='currency_id',
                                         compute='_compute_totals', store=True)

    # Costos Variables
    variable_cost_per_unit = fields.Monetary('Costo Variable por Unidad', currency_field='currency_id', required=True)
    sale_price_per_unit = fields.Monetary('Precio de Venta por Unidad', currency_field='currency_id', required=True)

    # Resultados
    contribution_margin = fields.Monetary('Margen de Contribución', currency_field='currency_id',
                                           compute='_compute_breakeven', store=True)
    contribution_margin_rate = fields.Float('Tasa Margen de Contribución %',
                                             compute='_compute_breakeven', store=True)
    breakeven_units = fields.Float('Punto de Equilibrio (Unidades)',
                                     compute='_compute_breakeven', store=True)
    breakeven_amount = fields.Monetary('Punto de Equilibrio (Valor)', currency_field='currency_id',
                                        compute='_compute_breakeven', store=True)

    # Análisis de sensibilidad
    target_profit = fields.Monetary('Utilidad Objetivo', currency_field='currency_id', default=0.0)
    units_for_target = fields.Float('Unidades para Utilidad Objetivo',
                                      compute='_compute_breakeven', store=True)
    sales_for_target = fields.Monetary('Ventas para Utilidad Objetivo', currency_field='currency_id',
                                         compute='_compute_breakeven', store=True)

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    notes = fields.Text('Notas')

    @api.depends('fixed_cost_ids.amount')
    def _compute_totals(self):
        for record in self:
            record.total_fixed_costs = sum(record.fixed_cost_ids.mapped('amount'))

    @api.depends('total_fixed_costs', 'variable_cost_per_unit', 'sale_price_per_unit', 'target_profit')
    def _compute_breakeven(self):
        for record in self:
            # Margen de contribución = Precio de Venta - Costo Variable
            record.contribution_margin = record.sale_price_per_unit - record.variable_cost_per_unit

            # Tasa de margen de contribución = Margen / Precio de Venta * 100
            if record.sale_price_per_unit > 0:
                record.contribution_margin_rate = (record.contribution_margin / record.sale_price_per_unit) * 100
            else:
                record.contribution_margin_rate = 0.0

            # Punto de equilibrio en unidades = Costos Fijos / Margen de Contribución
            if record.contribution_margin > 0:
                record.breakeven_units = record.total_fixed_costs / record.contribution_margin
                record.breakeven_amount = record.breakeven_units * record.sale_price_per_unit

                # Unidades para utilidad objetivo = (Costos Fijos + Utilidad Objetivo) / Margen
                record.units_for_target = (record.total_fixed_costs + record.target_profit) / record.contribution_margin
                record.sales_for_target = record.units_for_target * record.sale_price_per_unit
            else:
                record.breakeven_units = 0.0
                record.breakeven_amount = 0.0
                record.units_for_target = 0.0
                record.sales_for_target = 0.0

    def action_calculate(self):
        """Calcular punto de equilibrio"""
        self.state = 'calculated'
        return True

    def action_validate(self):
        """Validar análisis"""
        self.state = 'validated'
        return True


class BreakEvenFixedCost(models.Model):
    """Costos Fijos para Punto de Equilibrio"""
    _name = 'l10n_co.breakeven.fixed.cost'
    _description = 'Costo Fijo'
    _order = 'sequence, id'

    breakeven_id = fields.Many2one('l10n_co.breakeven.analysis', 'Análisis', required=True, ondelete='cascade')
    sequence = fields.Integer('Secuencia', default=10)

    name = fields.Char('Concepto', required=True)
    cost_type = fields.Selection([
        ('rent', 'Arriendo'),
        ('salary', 'Salarios'),
        ('services', 'Servicios Públicos'),
        ('depreciation', 'Depreciación'),
        ('insurance', 'Seguros'),
        ('maintenance', 'Mantenimiento'),
        ('other', 'Otros'),
    ], string='Tipo de Costo', required=True, default='other')

    amount = fields.Monetary('Monto Mensual', required=True, currency_field='currency_id')

    company_id = fields.Many2one('res.company', related='breakeven_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)


class SalesProjection(models.Model):
    """Proyecciones de Ventas y Presupuesto"""
    _name = 'l10n_co.sales.projection'
    _description = 'Proyección de Ventas'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'year desc, period_start desc'

    name = fields.Char('Nombre', compute='_compute_name', store=True)
    year = fields.Integer('Año', required=True, default=lambda self: fields.Date.today().year, tracking=True)
    period_start = fields.Date('Inicio del Período', required=True)
    period_end = fields.Date('Fin del Período', required=True)

    projection_type = fields.Selection([
        ('linear', 'Proyección Lineal'),
        ('seasonal', 'Proyección Estacional'),
        ('growth', 'Proyección por Crecimiento'),
        ('manual', 'Manual'),
    ], string='Tipo de Proyección', required=True, default='linear', tracking=True)

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('calculated', 'Calculado'),
        ('approved', 'Aprobado'),
        ('in_progress', 'En Progreso'),
        ('closed', 'Cerrado'),
    ], string='Estado', default='draft', tracking=True)

    # Líneas de proyección
    line_ids = fields.One2many('l10n_co.sales.projection.line', 'projection_id', 'Líneas de Proyección')

    # Totales
    total_projected = fields.Monetary('Total Proyectado', currency_field='currency_id',
                                       compute='_compute_totals', store=True)
    total_actual = fields.Monetary('Total Real', currency_field='currency_id',
                                     compute='_compute_totals', store=True)
    variance = fields.Monetary('Variación', currency_field='currency_id',
                                 compute='_compute_totals', store=True)
    variance_percentage = fields.Float('Variación %', compute='_compute_totals', store=True)

    # Parámetros de proyección
    growth_rate = fields.Float('Tasa de Crecimiento Anual (%)', default=10.0)
    historical_months = fields.Integer('Meses Históricos a Considerar', default=12)

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    notes = fields.Text('Notas')

    @api.depends('year', 'period_start')
    def _compute_name(self):
        for record in self:
            record.name = f'Proyección {record.year} - {record.period_start.strftime("%B") if record.period_start else ""}'

    @api.depends('line_ids.projected_amount', 'line_ids.actual_amount')
    def _compute_totals(self):
        for record in self:
            record.total_projected = sum(record.line_ids.mapped('projected_amount'))
            record.total_actual = sum(record.line_ids.mapped('actual_amount'))
            record.variance = record.total_actual - record.total_projected

            if record.total_projected > 0:
                record.variance_percentage = (record.variance / record.total_projected) * 100
            else:
                record.variance_percentage = 0.0

    def action_calculate_projection(self):
        """Calcular proyección basada en datos históricos"""
        self.ensure_one()

        # Limpiar líneas existentes
        self.line_ids.unlink()

        if self.projection_type == 'linear':
            self._calculate_linear_projection()
        elif self.projection_type == 'growth':
            self._calculate_growth_projection()

        self.state = 'calculated'
        return True

    def _calculate_linear_projection(self):
        """Proyección lineal basada en promedio histórico"""
        # Obtener ventas históricas
        historical_start = self.period_start - relativedelta(months=self.historical_months)

        invoices = self.env['account.move'].search([
            ('move_type', '=', 'out_invoice'),
            ('state', '=', 'posted'),
            ('invoice_date', '>=', historical_start),
            ('invoice_date', '<', self.period_start),
        ])

        # Calcular promedio mensual
        total_historical = sum(invoices.mapped('amount_total'))
        monthly_average = total_historical / self.historical_months if self.historical_months > 0 else 0

        # Crear proyección mensual
        current_date = self.period_start
        while current_date <= self.period_end:
            month_end = current_date + relativedelta(day=31)
            if month_end > self.period_end:
                month_end = self.period_end

            self.env['l10n_co.sales.projection.line'].create({
                'projection_id': self.id,
                'period_start': current_date,
                'period_end': month_end,
                'projected_amount': monthly_average,
            })

            current_date = current_date + relativedelta(months=1)

    def _calculate_growth_projection(self):
        """Proyección con tasa de crecimiento"""
        # Obtener ventas del mismo período año anterior
        previous_year_start = self.period_start - relativedelta(years=1)
        previous_year_end = self.period_end - relativedelta(years=1)

        invoices = self.env['account.move'].search([
            ('move_type', '=', 'out_invoice'),
            ('state', '=', 'posted'),
            ('invoice_date', '>=', previous_year_start),
            ('invoice_date', '<=', previous_year_end),
        ])

        # Agrupar por mes
        monthly_sales = {}
        for invoice in invoices:
            month_key = invoice.invoice_date.replace(day=1)
            if month_key not in monthly_sales:
                monthly_sales[month_key] = 0.0
            monthly_sales[month_key] += invoice.amount_total

        # Crear proyección con crecimiento
        current_date = self.period_start
        while current_date <= self.period_end:
            month_end = current_date + relativedelta(day=31)
            if month_end > self.period_end:
                month_end = self.period_end

            # Buscar ventas del mismo mes año anterior
            prev_month = current_date - relativedelta(years=1)
            prev_month = prev_month.replace(day=1)
            base_amount = monthly_sales.get(prev_month, 0.0)

            # Aplicar tasa de crecimiento
            projected = base_amount * (1 + self.growth_rate / 100)

            self.env['l10n_co.sales.projection.line'].create({
                'projection_id': self.id,
                'period_start': current_date,
                'period_end': month_end,
                'projected_amount': projected,
            })

            current_date = current_date + relativedelta(months=1)

    def action_update_actuals(self):
        """Actualizar montos reales desde facturas"""
        for line in self.line_ids:
            invoices = self.env['account.move'].search([
                ('move_type', '=', 'out_invoice'),
                ('state', '=', 'posted'),
                ('invoice_date', '>=', line.period_start),
                ('invoice_date', '<=', line.period_end),
            ])
            line.actual_amount = sum(invoices.mapped('amount_total'))

    def action_approve(self):
        """Aprobar proyección"""
        self.state = 'approved'
        return True


class SalesProjectionLine(models.Model):
    """Líneas de proyección de ventas"""
    _name = 'l10n_co.sales.projection.line'
    _description = 'Línea de Proyección'
    _order = 'period_start'

    projection_id = fields.Many2one('l10n_co.sales.projection', 'Proyección', required=True, ondelete='cascade')

    period_start = fields.Date('Inicio Período', required=True)
    period_end = fields.Date('Fin Período', required=True)

    projected_amount = fields.Monetary('Monto Proyectado', required=True, currency_field='currency_id')
    actual_amount = fields.Monetary('Monto Real', currency_field='currency_id', default=0.0)
    variance = fields.Monetary('Variación', currency_field='currency_id',
                                compute='_compute_variance', store=True)
    variance_percentage = fields.Float('Variación %', compute='_compute_variance', store=True)

    company_id = fields.Many2one('res.company', related='projection_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    notes = fields.Text('Notas')

    @api.depends('projected_amount', 'actual_amount')
    def _compute_variance(self):
        for line in self:
            line.variance = line.actual_amount - line.projected_amount
            if line.projected_amount > 0:
                line.variance_percentage = (line.variance / line.projected_amount) * 100
            else:
                line.variance_percentage = 0.0


class ProductionOrder(models.Model):
    """Órdenes de Producción y Manufactura"""
    _name = 'l10n_co.production.order'
    _description = 'Orden de Producción'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_planned desc'

    name = fields.Char('Número', required=True, copy=False, default='Nuevo', tracking=True)

    product_id = fields.Many2one('product.product', 'Producto a Fabricar', required=True, tracking=True)
    product_qty = fields.Float('Cantidad', required=True, default=1.0, tracking=True)
    product_uom_id = fields.Many2one('uom.uom', 'Unidad de Medida', related='product_id.uom_id')

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('confirmed', 'Confirmada'),
        ('in_progress', 'En Progreso'),
        ('done', 'Terminada'),
        ('cancelled', 'Cancelada'),
    ], string='Estado', default='draft', required=True, tracking=True)

    # Fechas
    date_planned = fields.Datetime('Fecha Planeada', required=True, default=fields.Datetime.now, tracking=True)
    date_start = fields.Datetime('Fecha Inicio', tracking=True)
    date_finished = fields.Datetime('Fecha Fin', tracking=True)

    # Componentes/Materiales
    component_ids = fields.One2many('l10n_co.production.order.component', 'production_id', 'Componentes')

    # Costos
    material_cost = fields.Monetary('Costo Materiales', currency_field='currency_id',
                                      compute='_compute_costs', store=True)
    labor_cost = fields.Monetary('Costo Mano de Obra', currency_field='currency_id', default=0.0)
    overhead_cost = fields.Monetary('Costos Indirectos', currency_field='currency_id', default=0.0)
    total_cost = fields.Monetary('Costo Total', currency_field='currency_id',
                                   compute='_compute_costs', store=True)
    unit_cost = fields.Monetary('Costo Unitario', currency_field='currency_id',
                                  compute='_compute_costs', store=True)

    # Ubicaciones
    location_src_id = fields.Many2one('stock.location', 'Ubicación Origen',
                                       help='Ubicación desde donde se consumen los componentes')
    location_dest_id = fields.Many2one('stock.location', 'Ubicación Destino',
                                         help='Ubicación donde se almacena el producto terminado')

    # Centro de trabajo
    workcenter_id = fields.Many2one('l10n_co.cost.center', 'Centro de Trabajo')

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    notes = fields.Text('Notas')

    @api.model
    def create(self, vals):
        if vals.get('name', 'Nuevo') == 'Nuevo':
            vals['name'] = self.env['ir.sequence'].next_by_code('l10n_co.production.order') or 'PROD'
        return super().create(vals)

    @api.depends('component_ids.total_cost', 'labor_cost', 'overhead_cost', 'product_qty')
    def _compute_costs(self):
        for record in self:
            record.material_cost = sum(record.component_ids.mapped('total_cost'))
            record.total_cost = record.material_cost + record.labor_cost + record.overhead_cost

            if record.product_qty > 0:
                record.unit_cost = record.total_cost / record.product_qty
            else:
                record.unit_cost = 0.0

    def action_confirm(self):
        """Confirmar orden de producción"""
        self.write({
            'state': 'confirmed',
        })
        return True

    def action_start(self):
        """Iniciar producción"""
        self.write({
            'state': 'in_progress',
            'date_start': fields.Datetime.now(),
        })
        return True

    def action_finish(self):
        """Finalizar producción"""
        self.ensure_one()

        # Actualizar costo estándar del producto
        if self.unit_cost > 0:
            self.product_id.standard_price = self.unit_cost

        self.write({
            'state': 'done',
            'date_finished': fields.Datetime.now(),
        })
        return True

    def action_cancel(self):
        """Cancelar orden"""
        self.write({'state': 'cancelled'})
        return True


class ProductionOrderComponent(models.Model):
    """Componentes de Orden de Producción"""
    _name = 'l10n_co.production.order.component'
    _description = 'Componente de Producción'
    _order = 'sequence, id'

    production_id = fields.Many2one('l10n_co.production.order', 'Orden de Producción',
                                     required=True, ondelete='cascade')
    sequence = fields.Integer('Secuencia', default=10)

    product_id = fields.Many2one('product.product', 'Componente', required=True)
    product_qty = fields.Float('Cantidad', required=True, default=1.0)
    product_uom_id = fields.Many2one('uom.uom', 'Unidad', related='product_id.uom_id')

    unit_cost = fields.Monetary('Costo Unitario', currency_field='currency_id',
                                  related='product_id.standard_price', readonly=True)
    total_cost = fields.Monetary('Costo Total', currency_field='currency_id',
                                   compute='_compute_total_cost', store=True)

    company_id = fields.Many2one('res.company', related='production_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    @api.depends('product_qty', 'unit_cost')
    def _compute_total_cost(self):
        for component in self:
            component.total_cost = component.product_qty * component.unit_cost


class PaymentGatewayIntegration(models.Model):
    """Integración con Pasarelas de Pago Colombianas"""
    _name = 'l10n_co.payment.gateway'
    _description = 'Pasarela de Pago'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char('Nombre', required=True)

    gateway_type = fields.Selection([
        ('pse', 'PSE - Pagos Seguros en Línea'),
        ('payu', 'PayU Latam'),
        ('epayco', 'ePayco'),
        ('mercadopago', 'Mercado Pago'),
        ('wompi', 'Wompi'),
        ('other', 'Otro'),
    ], string='Tipo de Pasarela', required=True, default='pse', tracking=True)

    state = fields.Selection([
        ('inactive', 'Inactiva'),
        ('active', 'Activa'),
        ('suspended', 'Suspendida'),
    ], string='Estado', default='inactive', required=True, tracking=True)

    # Credenciales
    api_key = fields.Char('API Key', tracking=True)
    api_secret = fields.Char('API Secret')
    merchant_id = fields.Char('Merchant ID')
    account_id = fields.Char('Account ID')

    # Configuración
    is_test_mode = fields.Boolean('Modo de Prueba', default=True, tracking=True)
    test_url = fields.Char('URL de Pruebas', default='https://sandbox.gateway.com')
    production_url = fields.Char('URL de Producción', default='https://api.gateway.com')

    # Comisiones
    commission_percentage = fields.Float('Comisión %', default=2.5)
    fixed_fee = fields.Monetary('Tarifa Fija por Transacción', currency_field='currency_id', default=0.0)

    # Transacciones
    transaction_ids = fields.One2many('l10n_co.payment.transaction', 'gateway_id', 'Transacciones')
    transaction_count = fields.Integer('Número de Transacciones', compute='_compute_transaction_count')

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    notes = fields.Text('Notas')

    @api.depends('transaction_ids')
    def _compute_transaction_count(self):
        for record in self:
            record.transaction_count = len(record.transaction_ids)

    def action_activate(self):
        """Activar pasarela"""
        self.write({'state': 'active'})
        return True

    def action_suspend(self):
        """Suspender pasarela"""
        self.write({'state': 'suspended'})
        return True

    def process_payment(self, invoice_id, amount):
        """Procesar pago a través de la pasarela"""
        self.ensure_one()

        if self.state != 'active':
            raise UserError(_('La pasarela de pago no está activa.'))

        # Crear transacción
        transaction = self.env['l10n_co.payment.transaction'].create({
            'gateway_id': self.id,
            'invoice_id': invoice_id,
            'amount': amount,
            'state': 'pending',
        })

        # Aquí iría la integración real con la API de la pasarela
        # Por ahora solo simulamos la estructura

        return transaction


class PaymentTransaction(models.Model):
    """Transacciones de Pasarela de Pago"""
    _name = 'l10n_co.payment.transaction'
    _description = 'Transacción de Pago'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'

    name = fields.Char('Referencia', required=True, copy=False, default='Nuevo', tracking=True)

    gateway_id = fields.Many2one('l10n_co.payment.gateway', 'Pasarela', required=True, tracking=True)
    invoice_id = fields.Many2one('account.move', 'Factura', tracking=True)
    partner_id = fields.Many2one('res.partner', 'Cliente', related='invoice_id.partner_id', store=True)

    state = fields.Selection([
        ('pending', 'Pendiente'),
        ('processing', 'Procesando'),
        ('approved', 'Aprobada'),
        ('rejected', 'Rechazada'),
        ('cancelled', 'Cancelada'),
        ('refunded', 'Reembolsada'),
    ], string='Estado', default='pending', required=True, tracking=True)

    # Montos
    amount = fields.Monetary('Monto', required=True, currency_field='currency_id', tracking=True)
    commission_amount = fields.Monetary('Comisión', currency_field='currency_id',
                                          compute='_compute_commission', store=True)
    net_amount = fields.Monetary('Monto Neto', currency_field='currency_id',
                                   compute='_compute_commission', store=True)

    # Información de la transacción
    transaction_id = fields.Char('ID Transacción Externa', help='ID de la transacción en la pasarela')
    authorization_code = fields.Char('Código de Autorización')
    payment_method = fields.Char('Método de Pago', help='Ej: Tarjeta de Crédito, PSE, etc.')

    # Fechas
    transaction_date = fields.Datetime('Fecha Transacción', default=fields.Datetime.now, tracking=True)
    approval_date = fields.Datetime('Fecha Aprobación')

    company_id = fields.Many2one('res.company', related='gateway_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    response_data = fields.Text('Datos de Respuesta', help='JSON con respuesta de la pasarela')
    notes = fields.Text('Notas')

    @api.model
    def create(self, vals):
        if vals.get('name', 'Nuevo') == 'Nuevo':
            vals['name'] = self.env['ir.sequence'].next_by_code('l10n_co.payment.transaction') or 'PTRANS'
        return super().create(vals)

    @api.depends('amount', 'gateway_id.commission_percentage', 'gateway_id.fixed_fee')
    def _compute_commission(self):
        for transaction in self:
            if transaction.gateway_id:
                percentage_fee = transaction.amount * (transaction.gateway_id.commission_percentage / 100)
                transaction.commission_amount = percentage_fee + transaction.gateway_id.fixed_fee
                transaction.net_amount = transaction.amount - transaction.commission_amount
            else:
                transaction.commission_amount = 0.0
                transaction.net_amount = transaction.amount

    def action_approve(self):
        """Aprobar transacción"""
        self.write({
            'state': 'approved',
            'approval_date': fields.Datetime.now(),
        })

        # Registrar pago en la factura
        if self.invoice_id and self.invoice_id.state == 'posted':
            self._create_payment()

        return True

    def _create_payment(self):
        """Crear registro de pago en Odoo"""
        payment_vals = {
            'payment_type': 'inbound',
            'partner_type': 'customer',
            'partner_id': self.partner_id.id,
            'amount': self.amount,
            'date': fields.Date.today(),
            'ref': self.name,
            'journal_id': self.company_id.default_journal_id.id if hasattr(self.company_id, 'default_journal_id') else False,
        }

        payment = self.env['account.payment'].create(payment_vals)
        payment.action_post()

        return payment

    def action_reject(self):
        """Rechazar transacción"""
        self.write({'state': 'rejected'})
        return True


class WarrantyManagement(models.Model):
    """Gestión de Garantías y Postventa"""
    _name = 'l10n_co.warranty.management'
    _description = 'Gestión de Garantías'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'warranty_start_date desc'

    name = fields.Char('Número de Garantía', required=True, copy=False, default='Nuevo', tracking=True)

    product_id = fields.Many2one('product.product', 'Producto', required=True, tracking=True)
    partner_id = fields.Many2one('res.partner', 'Cliente', required=True, tracking=True)
    invoice_id = fields.Many2one('account.move', 'Factura de Compra', tracking=True)

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('active', 'Activa'),
        ('claim', 'Reclamación'),
        ('in_repair', 'En Reparación'),
        ('replaced', 'Reemplazada'),
        ('expired', 'Vencida'),
        ('closed', 'Cerrada'),
    ], string='Estado', default='draft', required=True, tracking=True)

    # Fechas de garantía
    warranty_start_date = fields.Date('Fecha Inicio Garantía', required=True,
                                        default=fields.Date.today, tracking=True)
    warranty_end_date = fields.Date('Fecha Fin Garantía', required=True,
                                      compute='_compute_warranty_end_date', store=True, tracking=True)
    warranty_duration = fields.Integer('Duración (Meses)', required=True, default=12)

    # Información de la reclamación
    claim_date = fields.Date('Fecha de Reclamación', tracking=True)
    claim_description = fields.Text('Descripción del Problema')
    claim_type = fields.Selection([
        ('defect', 'Defecto de Fábrica'),
        ('malfunction', 'Mal Funcionamiento'),
        ('damage', 'Daño'),
        ('other', 'Otro'),
    ], string='Tipo de Reclamación')

    # Resolución
    resolution_type = fields.Selection([
        ('repair', 'Reparación'),
        ('replacement', 'Reemplazo'),
        ('refund', 'Reembolso'),
        ('rejected', 'Rechazada'),
    ], string='Tipo de Resolución', tracking=True)

    resolution_date = fields.Date('Fecha de Resolución')
    resolution_notes = fields.Text('Notas de Resolución')

    # Costos
    repair_cost = fields.Monetary('Costo de Reparación', currency_field='currency_id', default=0.0)
    is_covered = fields.Boolean('Cubierto por Garantía', default=True,
                                  help='Si está cubierto, el costo lo asume la empresa')

    # Técnico asignado
    technician_id = fields.Many2one('res.users', 'Técnico Asignado', tracking=True)

    # Producto de reemplazo
    replacement_product_id = fields.Many2one('product.product', 'Producto de Reemplazo')
    replacement_serial = fields.Char('Serial de Reemplazo')

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    notes = fields.Text('Notas Adicionales')

    @api.model
    def create(self, vals):
        if vals.get('name', 'Nuevo') == 'Nuevo':
            vals['name'] = self.env['ir.sequence'].next_by_code('l10n_co.warranty.management') or 'WARR'
        return super().create(vals)

    @api.depends('warranty_start_date', 'warranty_duration')
    def _compute_warranty_end_date(self):
        for record in self:
            if record.warranty_start_date and record.warranty_duration:
                record.warranty_end_date = record.warranty_start_date + relativedelta(months=record.warranty_duration)
            else:
                record.warranty_end_date = False

    def action_activate(self):
        """Activar garantía"""
        self.write({'state': 'active'})
        return True

    def action_register_claim(self):
        """Registrar reclamación"""
        self.ensure_one()

        # Verificar si la garantía está vigente
        today = fields.Date.today()
        if today > self.warranty_end_date:
            raise ValidationError(_('La garantía ha vencido. Fecha de vencimiento: %s') % self.warranty_end_date)

        self.write({
            'state': 'claim',
            'claim_date': today,
        })
        return True

    def action_start_repair(self):
        """Iniciar reparación"""
        self.write({'state': 'in_repair'})
        return True

    def action_replace_product(self):
        """Reemplazar producto"""
        self.ensure_one()

        if not self.replacement_product_id:
            raise ValidationError(_('Debe especificar el producto de reemplazo.'))

        self.write({
            'state': 'replaced',
            'resolution_type': 'replacement',
            'resolution_date': fields.Date.today(),
        })
        return True

    def action_close(self):
        """Cerrar garantía"""
        self.write({
            'state': 'closed',
            'resolution_date': fields.Date.today(),
        })
        return True

    @api.model
    def _cron_check_expired_warranties(self):
        """CRON para marcar garantías vencidas"""
        today = fields.Date.today()

        active_warranties = self.search([
            ('state', '=', 'active'),
            ('warranty_end_date', '<', today),
        ])

        active_warranties.write({'state': 'expired'})
        return True
