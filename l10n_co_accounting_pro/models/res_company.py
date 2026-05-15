# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class ResCompany(models.Model):
    """Extensión de compañía para datos colombianos"""
    _inherit = 'res.company'

    # Información DIAN para facturación electrónica
    dian_authorization = fields.Char(string='Número de Autorización DIAN',
                                    help='Número de resolución de autorización de facturación')
    dian_auth_start_date = fields.Date(string='Fecha Inicio Autorización')
    dian_auth_end_date = fields.Date(string='Fecha Fin Autorización')
    dian_range_from = fields.Integer(string='Numeración Desde')
    dian_range_to = fields.Integer(string='Numeración Hasta')
    invoice_prefix = fields.Char(string='Prefijo de Facturación')

    # Régimen tributario
    tax_regime = fields.Selection([
        ('simplified', 'Régimen Simplificado'),
        ('common', 'Régimen Común'),
        ('special', 'Régimen Especial'),
    ], string='Régimen Tributario', default='common')

    # Responsabilidades fiscales
    fiscal_responsibility_ids = fields.Many2many(
        'l10n_co.fiscal.responsibility',
        string='Responsabilidades Fiscales'
    )

    # Configuración contable colombiana
    use_puc = fields.Boolean(string='Usar Plan Único de Cuentas (PUC)', default=True,
                            help='Activar el uso del PUC colombiano')
    puc_version = fields.Selection([
        ('2650', 'Decreto 2650/1993 - Comerciantes'),
        ('niif_grupo1', 'NIIF Grupo 1 - Empresas Grandes'),
        ('niif_grupo2', 'NIIF Grupo 2 - PYMES'),
        ('niif_grupo3', 'NIIF Grupo 3 - Microempresas'),
    ], string='Versión del PUC', default='2650')

    # Información adicional
    ciiu_code = fields.Char(string='Código CIIU',
                           help='Clasificación Industrial Internacional Uniforme')
    merchant_registration = fields.Char(string='Matrícula Mercantil')

    # Configuración de retenciones
    retention_agent = fields.Boolean(string='Agente de Retención', default=False)
    self_retention_agent = fields.Boolean(string='Autoretenedor', default=False)


class FiscalResponsibility(models.Model):
    """Responsabilidades fiscales colombianas"""
    _name = 'l10n_co.fiscal.responsibility'
    _description = 'Responsabilidades Fiscales'

    name = fields.Char(string='Nombre', required=True)
    code = fields.Char(string='Código', required=True)
    description = fields.Text(string='Descripción')
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ('code_unique', 'unique(code)', 'El código debe ser único!'),
    ]
