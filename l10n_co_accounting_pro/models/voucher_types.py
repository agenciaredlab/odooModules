# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


# Este modelo ya está definido en account_move.py como AccountMoveType
# Aquí solo agregamos funciones auxiliares si se necesitan

class AccountJournal(models.Model):
    """Extensión de diarios contables para Colombia"""
    _inherit = 'account.journal'

    # Tipo de comprobante por defecto
    default_voucher_type_id = fields.Many2one('l10n_co.voucher.type',
                                              string='Tipo de Comprobante por Defecto',
                                              domain="[('company_id', '=', company_id)]")

    # Para facturación electrónica
    use_electronic_invoice = fields.Boolean(string='Usar Facturación Electrónica',
                                           default=False,
                                           help='Generar automáticamente documentos electrónicos para DIAN')

    # Configuración específica colombiana
    is_purchase_withholding = fields.Boolean(string='Diario de Retenciones en Compras',
                                            default=False)
    is_sale_withholding = fields.Boolean(string='Diario de Retenciones en Ventas',
                                        default=False)
