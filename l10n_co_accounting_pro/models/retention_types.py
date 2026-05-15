# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class RetentionConcept(models.Model):
    """Conceptos de retención en la fuente colombiana"""
    _name = 'l10n_co.retention.concept'
    _description = 'Conceptos de Retención'
    _order = 'code'

    name = fields.Char(string='Nombre', required=True)
    code = fields.Char(string='Código', required=True, index=True)
    description = fields.Text(string='Descripción')

    # Porcentajes según tipo de beneficiario
    percentage_natural = fields.Float(string='% Persona Natural', default=0.0)
    percentage_juridica = fields.Float(string='% Persona Jurídica', default=0.0)

    # Configuración
    retention_type = fields.Selection([
        ('rent', 'Retención en la Fuente'),
        ('iva', 'Retención de IVA'),
        ('ica', 'Retención de ICA'),
    ], string='Tipo', required=True, default='rent')

    # Cuentas contables
    account_payable_id = fields.Many2one('account.account', string='Cuenta por Pagar',
                                         domain="[('account_type', '=', 'liability_current')]")
    account_receivable_id = fields.Many2one('account.account', string='Cuenta por Cobrar',
                                            domain="[('account_type', '=', 'asset_current')]")

    # Base mínima para aplicar retención (UVT)
    base_minimum_uvt = fields.Float(string='Base Mínima (UVT)', default=0.0,
                                    help='Base mínima en UVT para aplicar retención')

    company_id = fields.Many2one('res.company', string='Compañía', default=lambda self: self.env.company)
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ('code_unique', 'unique(code, company_id)', 'El código debe ser único por compañía!'),
    ]


class UVTConfig(models.Model):
    """Configuración del valor de la UVT (Unidad de Valor Tributario)"""
    _name = 'l10n_co.uvt.config'
    _description = 'Configuración UVT'
    _order = 'year desc'

    name = fields.Char(string='Nombre', compute='_compute_name', store=True)
    year = fields.Integer(string='Año', required=True, default=lambda self: fields.Date.today().year)
    value = fields.Float(string='Valor UVT', required=True, digits=(12, 2),
                        help='Valor de la UVT en pesos colombianos')
    company_id = fields.Many2one('res.company', string='Compañía', default=lambda self: self.env.company)
    active = fields.Boolean(default=True)

    @api.depends('year', 'value')
    def _compute_name(self):
        for record in self:
            record.name = f"UVT {record.year} - ${record.value:,.2f}"

    _sql_constraints = [
        ('year_unique', 'unique(year, company_id)', 'Solo puede haber un valor de UVT por año y compañía!'),
    ]

    @api.model
    def get_current_uvt(self):
        """Obtener el valor actual de la UVT"""
        current_year = fields.Date.today().year
        uvt = self.search([
            ('year', '=', current_year),
            ('company_id', '=', self.env.company.id)
        ], limit=1)

        if not uvt:
            # Buscar el más reciente
            uvt = self.search([
                ('company_id', '=', self.env.company.id)
            ], order='year desc', limit=1)

        return uvt.value if uvt else 0.0
