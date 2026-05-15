# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime


class ForeignTradeImport(models.Model):
    """Importaciones y Comercio Exterior"""
    _name = 'l10n_co.foreign.trade.import'
    _description = 'Importación - Comercio Exterior'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'import_date desc'

    name = fields.Char('Número de Importación', required=True, copy=False, default='Nuevo', tracking=True)

    import_type = fields.Selection([
        ('ordinary', 'Ordinaria'),
        ('temporal', 'Temporal'),
        ('reimport', 'Reimportación'),
        ('warehouse', 'Depósito'),
    ], string='Tipo de Importación', required=True, default='ordinary', tracking=True)

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('in_transit', 'En Tránsito'),
        ('customs', 'En Aduana'),
        ('nationalized', 'Nacionalizada'),
        ('received', 'Recibida'),
        ('cancelled', 'Cancelada'),
    ], string='Estado', default='draft', required=True, tracking=True)

    # Información básica
    supplier_id = fields.Many2one('res.partner', 'Proveedor Exterior', required=True,
                                   domain="[('supplier_rank', '>', 0)]", tracking=True)
    supplier_country_id = fields.Many2one('res.country', 'País de Origen', required=True)

    import_date = fields.Date('Fecha de Importación', required=True, default=fields.Date.today, tracking=True)
    arrival_date = fields.Date('Fecha de Llegada Estimada')
    nationalization_date = fields.Date('Fecha de Nacionalización')

    # Documentos
    purchase_order = fields.Char('Orden de Compra')
    invoice_number = fields.Char('Factura Comercial', required=True)
    bl_number = fields.Char('BL / Guía Aérea', help='Bill of Lading o Airway Bill')
    import_declaration = fields.Char('Declaración de Importación')

    # Agentes
    customs_agency_id = fields.Many2one('res.partner', 'Agencia de Aduanas',
                                         domain="[('is_company', '=', True)]")
    transport_company_id = fields.Many2one('res.partner', 'Empresa de Transporte')

    # Valores FOB
    fob_value = fields.Monetary('Valor FOB', required=True, currency_field='foreign_currency_id', tracking=True)
    freight = fields.Monetary('Flete', currency_field='foreign_currency_id', default=0.0)
    insurance = fields.Monetary('Seguro', currency_field='foreign_currency_id', default=0.0)
    other_costs = fields.Monetary('Otros Costos', currency_field='foreign_currency_id', default=0.0)

    # CIF
    cif_value = fields.Monetary('Valor CIF', currency_field='foreign_currency_id',
                                 compute='_compute_cif_value', store=True)

    # Monedas
    foreign_currency_id = fields.Many2one('res.currency', 'Moneda Extranjera', required=True,
                                           default=lambda self: self.env.ref('base.USD'))
    exchange_rate = fields.Float('Tasa de Cambio', required=True, digits=(12, 6), default=1.0)

    # Costos de nacionalización
    customs_duties = fields.Monetary('Arancel', currency_field='currency_id', default=0.0)
    iva_import = fields.Monetary('IVA Importación', currency_field='currency_id', default=0.0)
    customs_fees = fields.Monetary('Honorarios Aduana', currency_field='currency_id', default=0.0)
    handling_fees = fields.Monetary('Gastos de Manejo', currency_field='currency_id', default=0.0)
    storage_fees = fields.Monetary('Almacenaje', currency_field='currency_id', default=0.0)

    # Total nacionalización
    total_nationalization = fields.Monetary('Costo Total Nacionalización', currency_field='currency_id',
                                             compute='_compute_total_nationalization', store=True)

    # Líneas de productos
    line_ids = fields.One2many('l10n_co.foreign.trade.import.line', 'import_id', 'Productos Importados')

    # Contabilización
    move_id = fields.Many2one('account.move', 'Asiento Contable', readonly=True)

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    notes = fields.Text('Notas')

    @api.model
    def create(self, vals):
        if vals.get('name', 'Nuevo') == 'Nuevo':
            vals['name'] = self.env['ir.sequence'].next_by_code('l10n_co.foreign.trade.import') or 'IMP'
        return super().create(vals)

    @api.depends('fob_value', 'freight', 'insurance', 'other_costs')
    def _compute_cif_value(self):
        for record in self:
            record.cif_value = record.fob_value + record.freight + record.insurance + record.other_costs

    @api.depends('cif_value', 'exchange_rate', 'customs_duties', 'iva_import',
                 'customs_fees', 'handling_fees', 'storage_fees')
    def _compute_total_nationalization(self):
        for record in self:
            cif_cop = record.cif_value * record.exchange_rate
            record.total_nationalization = (cif_cop + record.customs_duties + record.iva_import +
                                             record.customs_fees + record.handling_fees + record.storage_fees)

    def action_calculate_duties(self):
        """Calcular aranceles e IVA de importación"""
        self.ensure_one()

        cif_cop = self.cif_value * self.exchange_rate

        # Arancel (configurar según posición arancelaria)
        tariff_rate = 0.10  # 10% por defecto (configurar según producto)
        self.customs_duties = cif_cop * tariff_rate

        # IVA sobre (CIF + Arancel)
        taxable_base = cif_cop + self.customs_duties
        iva_rate = 0.19  # 19% IVA Colombia
        self.iva_import = taxable_base * iva_rate

        return True

    def action_nationalize(self):
        """Nacionalizar importación y crear asiento contable"""
        self.ensure_one()

        if not self.line_ids:
            raise ValidationError(_('Debe agregar al menos un producto a la importación.'))

        # Calcular costo unitario para cada producto
        total_units = sum(self.line_ids.mapped('quantity'))
        cost_per_unit = self.total_nationalization / total_units if total_units > 0 else 0

        # Actualizar costo en productos
        for line in self.line_ids:
            line.unit_cost = cost_per_unit
            line.total_cost = line.quantity * cost_per_unit

            # Actualizar costo estándar del producto
            if line.product_id:
                line.product_id.standard_price = cost_per_unit

        self.write({
            'state': 'nationalized',
            'nationalization_date': fields.Date.today(),
        })

        return True


class ForeignTradeImportLine(models.Model):
    """Líneas de productos importados"""
    _name = 'l10n_co.foreign.trade.import.line'
    _description = 'Línea de Importación'
    _order = 'sequence, id'

    import_id = fields.Many2one('l10n_co.foreign.trade.import', 'Importación',
                                 required=True, ondelete='cascade')
    sequence = fields.Integer('Secuencia', default=10)

    product_id = fields.Many2one('product.product', 'Producto', required=True)
    description = fields.Char('Descripción')

    tariff_code = fields.Char('Posición Arancelaria', help='Código del Sistema Armonizado')
    quantity = fields.Float('Cantidad', required=True, default=1.0)
    uom_id = fields.Many2one('uom.uom', 'Unidad de Medida')

    unit_cost = fields.Monetary('Costo Unitario', currency_field='currency_id')
    total_cost = fields.Monetary('Costo Total', currency_field='currency_id',
                                  compute='_compute_total_cost', store=True)

    company_id = fields.Many2one('res.company', related='import_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    @api.depends('quantity', 'unit_cost')
    def _compute_total_cost(self):
        for line in self:
            line.total_cost = line.quantity * line.unit_cost


class POSElectronic(models.Model):
    """Punto de Venta con Facturación Electrónica POS"""
    _name = 'l10n_co.pos.electronic'
    _description = 'Punto de Venta Electrónico'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, name desc'

    name = fields.Char('Número de Ticket POS', required=True, copy=False, default='Nuevo', tracking=True)
    date = fields.Datetime('Fecha y Hora', required=True, default=fields.Datetime.now, tracking=True)

    pos_session_id = fields.Char('Sesión POS')
    cashier_id = fields.Many2one('res.users', 'Cajero', required=True, default=lambda self: self.env.user)

    partner_id = fields.Many2one('res.partner', 'Cliente')
    partner_identification = fields.Char('Identificación Cliente')

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('paid', 'Pagado'),
        ('invoiced', 'Facturado Electrónicamente'),
        ('cancelled', 'Cancelado'),
    ], string='Estado', default='draft', required=True, tracking=True)

    # Líneas de venta
    line_ids = fields.One2many('l10n_co.pos.electronic.line', 'pos_id', 'Líneas de Venta')

    # Totales
    subtotal = fields.Monetary('Subtotal', currency_field='currency_id',
                                compute='_compute_totals', store=True)
    tax_amount = fields.Monetary('IVA', currency_field='currency_id',
                                  compute='_compute_totals', store=True)
    discount_amount = fields.Monetary('Descuento', currency_field='currency_id',
                                       compute='_compute_totals', store=True)
    total_amount = fields.Monetary('Total', currency_field='currency_id',
                                    compute='_compute_totals', store=True)

    # Pago
    payment_method = fields.Selection([
        ('cash', 'Efectivo'),
        ('card', 'Tarjeta'),
        ('transfer', 'Transferencia'),
        ('qr', 'Código QR'),
        ('mixed', 'Mixto'),
    ], string='Método de Pago', default='cash')

    amount_paid = fields.Monetary('Monto Pagado', currency_field='currency_id')
    amount_return = fields.Monetary('Cambio', currency_field='currency_id',
                                     compute='_compute_change', store=True)

    # Facturación electrónica
    electronic_invoice_id = fields.Many2one('l10n_co.electronic.invoice', 'Factura Electrónica')
    cufe = fields.Char('CUFE', related='electronic_invoice_id.cufe', readonly=True)

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    notes = fields.Text('Notas')

    @api.model
    def create(self, vals):
        if vals.get('name', 'Nuevo') == 'Nuevo':
            vals['name'] = self.env['ir.sequence'].next_by_code('l10n_co.pos.electronic') or 'POS'
        return super().create(vals)

    @api.depends('line_ids.subtotal', 'line_ids.tax_amount', 'line_ids.discount')
    def _compute_totals(self):
        for record in self:
            record.subtotal = sum(record.line_ids.mapped('subtotal'))
            record.tax_amount = sum(record.line_ids.mapped('tax_amount'))
            record.discount_amount = sum(record.line_ids.mapped('discount'))
            record.total_amount = record.subtotal + record.tax_amount - record.discount_amount

    @api.depends('total_amount', 'amount_paid')
    def _compute_change(self):
        for record in self:
            record.amount_return = record.amount_paid - record.total_amount if record.amount_paid > record.total_amount else 0.0

    def action_register_payment(self):
        """Registrar pago y generar factura electrónica POS"""
        self.ensure_one()

        if not self.line_ids:
            raise ValidationError(_('Debe agregar al menos un producto a la venta.'))

        # Generar factura electrónica POS automáticamente
        invoice_vals = {
            'move_type': 'out_invoice',
            'partner_id': self.partner_id.id if self.partner_id else self.env.ref('base.res_partner_1').id,
            'invoice_date': self.date.date(),
            'invoice_origin': self.name,
            'invoice_line_ids': [],
        }

        # Agregar líneas
        for line in self.line_ids:
            invoice_vals['invoice_line_ids'].append((0, 0, {
                'product_id': line.product_id.id,
                'name': line.product_id.name,
                'quantity': line.quantity,
                'price_unit': line.unit_price,
                'discount': (line.discount / line.subtotal * 100) if line.subtotal > 0 else 0,
                'tax_ids': [(6, 0, line.product_id.taxes_id.ids)],
            }))

        # Crear factura
        invoice = self.env['account.move'].create(invoice_vals)
        invoice.action_post()

        # Generar factura electrónica
        electronic_invoice = self.env['l10n_co.electronic.invoice'].create({
            'invoice_id': invoice.id,
            'invoice_type': 'pos',
        })
        electronic_invoice.generate_xml()

        self.write({
            'state': 'invoiced',
            'electronic_invoice_id': electronic_invoice.id,
        })

        return True


class POSElectronicLine(models.Model):
    """Líneas de venta POS"""
    _name = 'l10n_co.pos.electronic.line'
    _description = 'Línea de Venta POS'
    _order = 'sequence, id'

    pos_id = fields.Many2one('l10n_co.pos.electronic', 'POS', required=True, ondelete='cascade')
    sequence = fields.Integer('Secuencia', default=10)

    product_id = fields.Many2one('product.product', 'Producto', required=True)
    description = fields.Char('Descripción')

    quantity = fields.Float('Cantidad', required=True, default=1.0)
    unit_price = fields.Monetary('Precio Unitario', currency_field='currency_id', required=True)

    subtotal = fields.Monetary('Subtotal', currency_field='currency_id',
                                compute='_compute_amounts', store=True)
    discount = fields.Monetary('Descuento', currency_field='currency_id', default=0.0)
    tax_amount = fields.Monetary('IVA', currency_field='currency_id',
                                  compute='_compute_amounts', store=True)
    total = fields.Monetary('Total', currency_field='currency_id',
                             compute='_compute_amounts', store=True)

    company_id = fields.Many2one('res.company', related='pos_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    @api.depends('quantity', 'unit_price', 'discount')
    def _compute_amounts(self):
        for line in self:
            line.subtotal = line.quantity * line.unit_price

            # Calcular impuestos (IVA 19% por defecto)
            tax_rate = 0.19 if line.product_id.taxes_id else 0.0
            line.tax_amount = (line.subtotal - line.discount) * tax_rate

            line.total = line.subtotal - line.discount + line.tax_amount


class MultiCompanyConsolidation(models.Model):
    """Consolidación de Estados Financieros Multi-compañía"""
    _name = 'l10n_co.multicompany.consolidation'
    _description = 'Consolidación Multi-compañía'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_to desc'

    name = fields.Char('Nombre', required=True, compute='_compute_name', store=True)
    date_from = fields.Date('Fecha Desde', required=True, tracking=True)
    date_to = fields.Date('Fecha Hasta', required=True, tracking=True)

    parent_company_id = fields.Many2one('res.company', 'Compañía Matriz', required=True)
    company_ids = fields.Many2many('res.company', string='Compañías a Consolidar', required=True)

    consolidation_method = fields.Selection([
        ('full', 'Consolidación Total'),
        ('proportional', 'Consolidación Proporcional'),
        ('equity', 'Método de Participación'),
    ], string='Método de Consolidación', required=True, default='full', tracking=True)

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('calculated', 'Calculado'),
        ('adjusted', 'Ajustado'),
        ('finalized', 'Finalizado'),
    ], string='Estado', default='draft', required=True, tracking=True)

    # Líneas consolidadas
    line_ids = fields.One2many('l10n_co.multicompany.consolidation.line', 'consolidation_id',
                                'Líneas Consolidadas')

    # Ajustes de consolidación
    adjustment_ids = fields.One2many('l10n_co.multicompany.consolidation.adjustment', 'consolidation_id',
                                      'Ajustes de Consolidación')

    # Totales
    total_assets = fields.Monetary('Total Activos', currency_field='currency_id',
                                    compute='_compute_totals', store=True)
    total_liabilities = fields.Monetary('Total Pasivos', currency_field='currency_id',
                                         compute='_compute_totals', store=True)
    total_equity = fields.Monetary('Total Patrimonio', currency_field='currency_id',
                                    compute='_compute_totals', store=True)

    currency_id = fields.Many2one('res.currency', related='parent_company_id.currency_id', readonly=True)

    notes = fields.Text('Notas')

    @api.depends('date_from', 'date_to')
    def _compute_name(self):
        for record in self:
            record.name = f'Consolidación {record.date_from} - {record.date_to}'

    @api.depends('line_ids.balance')
    def _compute_totals(self):
        for record in self:
            asset_lines = record.line_ids.filtered(lambda l: l.account_type == 'asset')
            liability_lines = record.line_ids.filtered(lambda l: l.account_type == 'liability')
            equity_lines = record.line_ids.filtered(lambda l: l.account_type == 'equity')

            record.total_assets = sum(asset_lines.mapped('balance'))
            record.total_liabilities = sum(liability_lines.mapped('balance'))
            record.total_equity = sum(equity_lines.mapped('balance'))

    def action_calculate_consolidation(self):
        """Calcular consolidación de estados financieros"""
        self.ensure_one()

        # Limpiar líneas existentes
        self.line_ids.unlink()

        # Obtener cuentas y saldos de todas las compañías
        for company in self.company_ids:
            accounts = self.env['account.account'].search([
                ('company_id', '=', company.id),
            ])

            for account in accounts:
                # Calcular saldo del período
                move_lines = self.env['account.move.line'].search([
                    ('account_id', '=', account.id),
                    ('date', '>=', self.date_from),
                    ('date', '<=', self.date_to),
                    ('parent_state', '=', 'posted'),
                ])

                balance = sum(move_lines.mapped('debit')) - sum(move_lines.mapped('credit'))

                if abs(balance) > 0.01:  # Solo incluir cuentas con saldo
                    self.env['l10n_co.multicompany.consolidation.line'].create({
                        'consolidation_id': self.id,
                        'company_id': company.id,
                        'account_id': account.id,
                        'balance': balance,
                    })

        self.state = 'calculated'
        return True

    def action_apply_adjustments(self):
        """Aplicar ajustes de consolidación (eliminaciones inter-compañía, etc.)"""
        self.ensure_one()

        # Aquí se aplicarían los ajustes de consolidación
        # Ejemplo: eliminar transacciones inter-compañía

        self.state = 'adjusted'
        return True


class MultiCompanyConsolidationLine(models.Model):
    """Líneas de consolidación"""
    _name = 'l10n_co.multicompany.consolidation.line'
    _description = 'Línea de Consolidación'
    _order = 'account_code'

    consolidation_id = fields.Many2one('l10n_co.multicompany.consolidation', 'Consolidación',
                                        required=True, ondelete='cascade')

    company_id = fields.Many2one('res.company', 'Compañía', required=True)
    account_id = fields.Many2one('account.account', 'Cuenta', required=True)
    account_code = fields.Char('Código Cuenta', related='account_id.code', store=True)
    account_name = fields.Char('Nombre Cuenta', related='account_id.name', store=True)

    account_type = fields.Selection([
        ('asset', 'Activo'),
        ('liability', 'Pasivo'),
        ('equity', 'Patrimonio'),
        ('income', 'Ingreso'),
        ('expense', 'Gasto'),
    ], string='Tipo de Cuenta', compute='_compute_account_type', store=True)

    balance = fields.Monetary('Saldo', currency_field='currency_id', required=True)

    currency_id = fields.Many2one('res.currency', related='consolidation_id.currency_id', readonly=True)

    @api.depends('account_id')
    def _compute_account_type(self):
        for line in self:
            if line.account_id:
                code = line.account_id.code or ''
                if code.startswith('1'):
                    line.account_type = 'asset'
                elif code.startswith('2'):
                    line.account_type = 'liability'
                elif code.startswith('3'):
                    line.account_type = 'equity'
                elif code.startswith('4'):
                    line.account_type = 'income'
                elif code.startswith(('5', '6')):
                    line.account_type = 'expense'
                else:
                    line.account_type = 'asset'
            else:
                line.account_type = 'asset'


class MultiCompanyConsolidationAdjustment(models.Model):
    """Ajustes de consolidación"""
    _name = 'l10n_co.multicompany.consolidation.adjustment'
    _description = 'Ajuste de Consolidación'
    _order = 'sequence, id'

    consolidation_id = fields.Many2one('l10n_co.multicompany.consolidation', 'Consolidación',
                                        required=True, ondelete='cascade')
    sequence = fields.Integer('Secuencia', default=10)

    name = fields.Char('Descripción', required=True)

    adjustment_type = fields.Selection([
        ('elimination', 'Eliminación Inter-compañía'),
        ('currency', 'Ajuste por Conversión'),
        ('minority', 'Interés Minoritario'),
        ('goodwill', 'Plusvalía'),
        ('other', 'Otro'),
    ], string='Tipo de Ajuste', required=True)

    debit_account_id = fields.Many2one('account.account', 'Cuenta Débito')
    credit_account_id = fields.Many2one('account.account', 'Cuenta Crédito')
    amount = fields.Monetary('Monto', currency_field='currency_id', required=True)

    currency_id = fields.Many2one('res.currency', related='consolidation_id.currency_id', readonly=True)
