# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class AccountTax(models.Model):
    """Extensión de impuestos para Colombia"""
    _inherit = 'account.tax'

    # Código DIAN para facturación electrónica
    l10n_co_dian_code = fields.Selection([
        ('01', '01 - IVA'),
        ('02', '02 - Consumo'),
        ('03', '03 - INC'),
        ('04', '04 - ICA'),
        ('ZZ', 'ZZ - No aplica'),
    ], string='Código DIAN', default='01')

    # Tipo de impuesto colombiano
    l10n_co_tax_type = fields.Selection([
        ('iva', 'IVA'),
        ('consumption', 'Impuesto al Consumo'),
        ('inc', 'INC (Impuesto Nacional al Consumo)'),
        ('ica', 'ICA (Impuesto de Industria y Comercio)'),
        ('retention_rent', 'Retención en la Fuente (Renta)'),
        ('retention_iva', 'Retención de IVA'),
        ('retention_ica', 'Retención de ICA'),
        ('other', 'Otro'),
    ], string='Tipo de Impuesto Colombiano', default='iva')

    # Para retenciones
    is_retention = fields.Boolean(string='Es Retención', default=False)
    retention_type = fields.Selection([
        ('rent', 'Renta'),
        ('iva', 'IVA'),
        ('ica', 'ICA'),
    ], string='Tipo de Retención')

    # Configuración de bases para retención
    retention_base = fields.Selection([
        ('subtotal', 'Subtotal'),
        ('iva', 'IVA'),
        ('total', 'Total'),
    ], string='Base de Retención', default='subtotal')


class ProductUom(models.Model):
    """Extensión de unidades de medida para código DIAN"""
    _inherit = 'uom.uom'

    l10n_co_dian_code = fields.Char(string='Código DIAN',
                                    help='Código de unidad de medida según DIAN')
