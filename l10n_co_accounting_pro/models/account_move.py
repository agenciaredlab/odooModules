# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError


class AccountMoveType(models.Model):
    """Tipos de comprobantes contables colombianos"""
    _name = 'l10n_co.voucher.type'
    _description = 'Tipos de Comprobantes Contables'
    _order = 'sequence, name'

    name = fields.Char(string='Nombre', required=True)
    code = fields.Char(string='Código', required=True, size=10)
    sequence_id = fields.Many2one('ir.sequence', string='Secuencia', required=True)
    company_id = fields.Many2one('res.company', string='Compañía', default=lambda self: self.env.company)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    # Configuración del tipo
    move_type = fields.Selection([
        ('entry', 'Asiento Manual'),
        ('out_invoice', 'Factura de Venta'),
        ('in_invoice', 'Factura de Compra'),
        ('out_refund', 'Nota Crédito Venta'),
        ('in_refund', 'Nota Crédito Compra'),
    ], string='Tipo de Movimiento Odoo', default='entry')

    _sql_constraints = [
        ('code_unique', 'unique(code, company_id)', 'El código del comprobante debe ser único por compañía!'),
    ]


class AccountMove(models.Model):
    """Extensión del modelo de movimientos contables para Colombia"""
    _inherit = 'account.move'

    # Campos colombianos
    voucher_type_id = fields.Many2one('l10n_co.voucher.type', string='Tipo de Comprobante',
                                      domain="[('company_id', '=', company_id)]")

    # Facturación electrónica
    is_electronic_invoice = fields.Boolean(string='Factura Electrónica', default=False)
    electronic_invoice_id = fields.Many2one('l10n_co.electronic.invoice', string='Factura Electrónica')
    dian_status = fields.Selection([
        ('draft', 'Borrador'),
        ('pending', 'Pendiente'),
        ('sent', 'Enviada'),
        ('accepted', 'Aceptada'),
        ('rejected', 'Rechazada'),
        ('error', 'Error'),
    ], string='Estado DIAN', default='draft', tracking=True)

    cufe_cude = fields.Char(string='CUFE/CUDE', copy=False, readonly=True,
                           help='Código Único de Facturación Electrónica')
    qr_code = fields.Binary(string='Código QR', copy=False, readonly=True)

    # Retenciones
    retention_ids = fields.One2many('l10n_co.retention.line', 'move_id', string='Retenciones')
    total_retention = fields.Monetary(string='Total Retenciones', compute='_compute_retentions', store=True)

    # Información adicional colombiana
    operation_type = fields.Selection([
        ('10', 'Estándar'),
        ('20', 'AIU'),
        ('30', 'Mandato'),
        ('40', 'Transporte'),
    ], string='Tipo de Operación', default='10')

    @api.depends('retention_ids', 'retention_ids.amount')
    def _compute_retentions(self):
        for move in self:
            move.total_retention = sum(move.retention_ids.mapped('amount'))

    def action_post(self):
        """Override para validar facturación electrónica"""
        res = super(AccountMove, self).action_post()
        for move in self:
            if move.is_electronic_invoice and move.move_type in ['out_invoice', 'out_refund']:
                # Generar factura electrónica automáticamente
                move._generate_electronic_invoice()
        return res

    def _generate_electronic_invoice(self):
        """Generar documento electrónico para DIAN"""
        self.ensure_one()
        if not self.electronic_invoice_id:
            electronic_invoice = self.env['l10n_co.electronic.invoice'].create({
                'move_id': self.id,
                'partner_id': self.partner_id.id,
                'company_id': self.company_id.id,
            })
            self.electronic_invoice_id = electronic_invoice.id
            electronic_invoice.generate_xml()

    def action_send_dian(self):
        """Enviar factura electrónica a DIAN"""
        for move in self:
            if not move.electronic_invoice_id:
                raise UserError(_('Primero debe generar el documento electrónico'))
            move.electronic_invoice_id.send_to_dian()


class AccountMoveLine(models.Model):
    """Extensión de líneas de movimientos contables"""
    _inherit = 'account.move.line'

    # Centro de costos
    cost_center_id = fields.Many2one('account.analytic.account', string='Centro de Costos')

    # Tercero adicional (para cuentas que lo requieran)
    third_party_id = fields.Many2one('res.partner', string='Tercero')

    @api.constrains('account_id', 'third_party_id')
    def _check_third_party(self):
        """Validar que las cuentas que requieren tercero lo tengan"""
        for line in self:
            if line.account_id.allow_third_party and not line.third_party_id and line.debit + line.credit > 0:
                raise ValidationError(_('La cuenta %s requiere un tercero') % line.account_id.display_name)


class RetentionType(models.Model):
    """Tipos de retenciones colombianas"""
    _name = 'l10n_co.retention.type'
    _description = 'Tipos de Retenciones'

    name = fields.Char(string='Nombre', required=True)
    code = fields.Char(string='Código', required=True)
    percentage = fields.Float(string='Porcentaje', required=True)
    account_id = fields.Many2one('account.account', string='Cuenta Contable', required=True)
    base_type = fields.Selection([
        ('subtotal', 'Subtotal'),
        ('iva', 'IVA'),
        ('total', 'Total'),
    ], string='Aplicar Sobre', default='subtotal', required=True)
    retention_category = fields.Selection([
        ('renta', 'Retención en la Fuente'),
        ('iva', 'Retención de IVA'),
        ('ica', 'Retención de ICA'),
    ], string='Categoría', required=True)
    company_id = fields.Many2one('res.company', string='Compañía', default=lambda self: self.env.company)
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ('code_unique', 'unique(code, company_id)', 'El código de retención debe ser único por compañía!'),
    ]


class RetentionLine(models.Model):
    """Líneas de retención en facturas"""
    _name = 'l10n_co.retention.line'
    _description = 'Líneas de Retención'

    move_id = fields.Many2one('account.move', string='Factura', required=True, ondelete='cascade')
    retention_type_id = fields.Many2one('l10n_co.retention.type', string='Tipo de Retención', required=True)
    base_amount = fields.Monetary(string='Base', required=True)
    percentage = fields.Float(string='Porcentaje', related='retention_type_id.percentage')
    amount = fields.Monetary(string='Valor', compute='_compute_amount', store=True)
    account_id = fields.Many2one('account.account', related='retention_type_id.account_id', string='Cuenta')
    company_id = fields.Many2one('res.company', related='move_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='move_id.currency_id')

    @api.depends('base_amount', 'percentage')
    def _compute_amount(self):
        for line in self:
            line.amount = line.base_amount * (line.percentage / 100.0)
