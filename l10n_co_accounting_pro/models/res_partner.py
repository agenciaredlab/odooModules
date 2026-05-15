# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class ResPartner(models.Model):
    """Extensión de contactos/terceros para Colombia"""
    _inherit = 'res.partner'

    # Tipo de documento de identificación
    l10n_co_document_type = fields.Selection([
        ('11', 'Registro Civil'),
        ('12', 'Tarjeta de Identidad'),
        ('13', 'Cédula de Ciudadanía'),
        ('21', 'Tarjeta de Extranjería'),
        ('22', 'Cédula de Extranjería'),
        ('31', 'NIT'),
        ('41', 'Pasaporte'),
        ('42', 'Documento de Identificación Extranjero'),
        ('50', 'NIT de otro país'),
        ('91', 'NUIP'),
    ], string='Tipo de Documento', default='13')

    l10n_co_document_code = fields.Char(string='Código Documento',
                                        compute='_compute_document_code', store=True)

    # Régimen tributario
    tax_regime = fields.Selection([
        ('simplified', 'Régimen Simplificado'),
        ('common', 'Régimen Común'),
        ('special', 'Régimen Especial'),
        ('no_apply', 'No Aplica'),
    ], string='Régimen Tributario', default='common')

    # Responsabilidades fiscales
    fiscal_responsibility_ids = fields.Many2many(
        'l10n_co.fiscal.responsibility',
        'partner_fiscal_responsibility_rel',
        'partner_id',
        'responsibility_id',
        string='Responsabilidades Fiscales'
    )

    # Gran contribuyente
    is_gran_contribuyente = fields.Boolean(string='Gran Contribuyente')

    # Autoretenedor
    is_self_retention = fields.Boolean(string='Autoretenedor')

    # Agente de retención
    is_retention_agent = fields.Boolean(string='Agente de Retención')

    # Información de retenciones
    retention_percentage_rent = fields.Float(string='% Retención Renta', default=0.0)
    retention_percentage_iva = fields.Float(string='% Retención IVA', default=0.0)
    retention_percentage_ica = fields.Float(string='% Retención ICA', default=0.0)

    # Tipo de persona
    person_type = fields.Selection([
        ('natural', 'Persona Natural'),
        ('juridica', 'Persona Jurídica'),
    ], string='Tipo de Persona', default='natural')

    # Verificación de dígito de verificación para NIT
    l10n_co_verification_digit = fields.Char(string='Dígito de Verificación', size=1,
                                             compute='_compute_verification_digit', store=True)

    @api.depends('l10n_co_document_type')
    def _compute_document_code(self):
        """Mapear código numérico del tipo de documento"""
        for partner in self:
            partner.l10n_co_document_code = partner.l10n_co_document_type or '13'

    @api.depends('vat', 'l10n_co_document_type')
    def _compute_verification_digit(self):
        """Calcular dígito de verificación para NIT"""
        for partner in self:
            if partner.l10n_co_document_type == '31' and partner.vat:
                partner.l10n_co_verification_digit = self._calculate_verification_digit(partner.vat)
            else:
                partner.l10n_co_verification_digit = False

    def _calculate_verification_digit(self, nit):
        """Algoritmo para calcular dígito de verificación de NIT colombiano"""
        if not nit:
            return False

        # Eliminar caracteres no numéricos
        nit_clean = ''.join(filter(str.isdigit, str(nit)))

        if not nit_clean:
            return False

        # Vector de pesos
        weights = [3, 7, 13, 17, 19, 23, 29, 37, 41, 43, 47, 53, 59, 67, 71]

        # Calcular suma ponderada
        total = 0
        nit_reversed = nit_clean[::-1]

        for i, digit in enumerate(nit_reversed):
            if i < len(weights):
                total += int(digit) * weights[i]

        # Calcular residuo
        remainder = total % 11

        # Calcular dígito de verificación
        if remainder in [0, 1]:
            return str(remainder)
        else:
            return str(11 - remainder)

    @api.onchange('l10n_co_document_type')
    def _onchange_document_type(self):
        """Actualizar tipo de persona según documento"""
        if self.l10n_co_document_type == '31':
            self.person_type = 'juridica'
        elif self.l10n_co_document_type in ['13', '11', '12', '21', '22', '41', '42', '91']:
            self.person_type = 'natural'

    @api.constrains('vat', 'l10n_co_document_type')
    def _check_vat_verification(self):
        """Validar dígito de verificación del NIT"""
        for partner in self:
            if partner.l10n_co_document_type == '31' and partner.vat and partner.country_id.code == 'CO':
                # Aquí se podría validar el dígito de verificación
                pass


class City(models.Model):
    """Ciudades colombianas con código DANE"""
    _name = 'res.city'
    _description = 'Ciudades'

    name = fields.Char(string='Nombre', required=True)
    l10n_co_dane_code = fields.Char(string='Código DANE', size=5)
    state_id = fields.Many2one('res.country.state', string='Departamento', required=True)
    country_id = fields.Many2one('res.country', related='state_id.country_id', store=True)

    _sql_constraints = [
        ('dane_code_unique', 'unique(l10n_co_dane_code)', 'El código DANE debe ser único!'),
    ]


class ResPartnerExtended(models.Model):
    """Agregar campo de ciudad"""
    _inherit = 'res.partner'

    city_id = fields.Many2one('res.city', string='Ciudad',
                             domain="[('state_id', '=', state_id)]")

    @api.onchange('city_id')
    def _onchange_city_id(self):
        """Actualizar nombre de ciudad al seleccionar"""
        if self.city_id:
            self.city = self.city_id.name
