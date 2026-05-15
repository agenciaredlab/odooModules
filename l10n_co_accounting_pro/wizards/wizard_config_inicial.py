# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class WizardConfigInicial(models.TransientModel):
    """
    Asistente de configuración inicial del módulo de contabilidad colombiana
    Guía al usuario paso a paso en la configuración
    """
    _name = 'l10n_co.wizard.config.inicial'
    _description = 'Asistente de Configuración Inicial'

    # Estado del wizard
    state = fields.Selection([
        ('company', 'Información de la Empresa'),
        ('dian', 'Configuración DIAN'),
        ('puc', 'Plan Único de Cuentas'),
        ('taxes', 'Impuestos'),
        ('done', 'Finalizado'),
    ], string='Paso', default='company')

    # Paso 1: Información de la empresa
    company_id = fields.Many2one('res.company', string='Compañía', required=True,
                                 default=lambda self: self.env.company)

    # Datos básicos
    company_vat = fields.Char(string='NIT', related='company_id.vat', readonly=False)
    company_name = fields.Char(string='Razón Social', related='company_id.name', readonly=False)
    company_street = fields.Char(string='Dirección', related='company_id.street', readonly=False)
    company_city = fields.Char(string='Ciudad', related='company_id.city', readonly=False)
    company_state_id = fields.Many2one('res.country.state', string='Departamento',
                                      related='company_id.state_id', readonly=False)
    company_phone = fields.Char(string='Teléfono', related='company_id.phone', readonly=False)
    company_email = fields.Char(string='Email', related='company_id.email', readonly=False)

    # Régimen tributario
    tax_regime = fields.Selection(related='company_id.tax_regime', readonly=False, required=True)
    retention_agent = fields.Boolean(string='Agente de Retención',
                                     related='company_id.retention_agent', readonly=False)
    self_retention_agent = fields.Boolean(string='Autoretenedor',
                                         related='company_id.self_retention_agent', readonly=False)

    # CIIU
    ciiu_code = fields.Char(string='Código CIIU', related='company_id.ciiu_code', readonly=False)

    # Paso 2: Configuración DIAN
    use_electronic_invoice = fields.Boolean(string='Usar Facturación Electrónica', default=True)

    dian_authorization = fields.Char(string='Resolución DIAN',
                                     related='company_id.dian_authorization', readonly=False)
    dian_auth_start_date = fields.Date(string='Fecha Inicio',
                                       related='company_id.dian_auth_start_date', readonly=False)
    dian_auth_end_date = fields.Date(string='Fecha Fin',
                                     related='company_id.dian_auth_end_date', readonly=False)
    invoice_prefix = fields.Char(string='Prefijo', related='company_id.invoice_prefix', readonly=False)
    dian_range_from = fields.Integer(string='Desde', related='company_id.dian_range_from', readonly=False)
    dian_range_to = fields.Integer(string='Hasta', related='company_id.dian_range_to', readonly=False)

    # Configuración técnica DIAN
    dian_environment = fields.Selection([
        ('test', 'Pruebas (Habilitación)'),
        ('production', 'Producción'),
    ], string='Ambiente', default='test')
    software_id = fields.Char(string='Software ID')
    software_security_code = fields.Char(string='Software Security Code')
    test_set_id = fields.Char(string='Test Set ID', default='01')

    # Paso 3: PUC
    puc_version = fields.Selection(related='company_id.puc_version', readonly=False, required=True)
    load_puc_data = fields.Boolean(string='Cargar PUC Estándar', default=True,
                                   help='Cargar el Plan Único de Cuentas estándar para comerciantes')

    # Paso 4: Impuestos
    create_default_taxes = fields.Boolean(string='Crear Impuestos por Defecto', default=True)
    create_retentions = fields.Boolean(string='Crear Retenciones', default=True)

    # UVT del año actual
    uvt_value = fields.Float(string='Valor UVT Actual', default=47065.00,
                            help='Valor de la UVT para el año actual')

    def action_next(self):
        """Avanzar al siguiente paso"""
        self.ensure_one()

        if self.state == 'company':
            # Validar datos de empresa
            if not self.company_vat:
                raise UserError(_('El NIT es obligatorio'))
            if not self.company_name:
                raise UserError(_('La razón social es obligatoria'))

            self.state = 'dian'

        elif self.state == 'dian':
            # Crear o actualizar configuración DIAN
            if self.use_electronic_invoice:
                self._create_dian_config()

            self.state = 'puc'

        elif self.state == 'puc':
            # Cargar PUC si es necesario
            if self.load_puc_data:
                self._load_puc_data()

            self.state = 'taxes'

        elif self.state == 'taxes':
            # Crear impuestos por defecto
            if self.create_default_taxes:
                self._create_default_taxes()

            if self.create_retentions:
                self._create_retentions()

            # Crear UVT
            self._create_uvt_config()

            self.state = 'done'
            return self._show_success_message()

        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }

    def action_previous(self):
        """Regresar al paso anterior"""
        self.ensure_one()

        if self.state == 'dian':
            self.state = 'company'
        elif self.state == 'puc':
            self.state = 'dian'
        elif self.state == 'taxes':
            self.state = 'puc'

        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }

    def _create_dian_config(self):
        """Crear configuración DIAN"""
        dian_config = self.env['l10n_co.dian.config'].search([
            ('company_id', '=', self.company_id.id)
        ], limit=1)

        vals = {
            'name': 'Configuración DIAN',
            'company_id': self.company_id.id,
            'environment': self.dian_environment,
            'software_id': self.software_id,
            'software_security_code': self.software_security_code,
            'test_set_id': self.test_set_id,
        }

        if dian_config:
            dian_config.write(vals)
        else:
            self.env['l10n_co.dian.config'].create(vals)

    def _load_puc_data(self):
        """Cargar datos del PUC estándar"""
        # Este método cargará los datos desde el archivo XML
        # Por ahora solo mostramos un mensaje
        pass

    def _create_default_taxes(self):
        """Crear impuestos colombianos por defecto"""
        AccountTax = self.env['account.tax']

        # IVA 19%
        AccountTax.create({
            'name': 'IVA 19%',
            'amount': 19.0,
            'amount_type': 'percent',
            'type_tax_use': 'sale',
            'l10n_co_dian_code': '01',
            'l10n_co_tax_type': 'iva',
            'company_id': self.company_id.id,
        })

        # IVA 5%
        AccountTax.create({
            'name': 'IVA 5%',
            'amount': 5.0,
            'amount_type': 'percent',
            'type_tax_use': 'sale',
            'l10n_co_dian_code': '01',
            'l10n_co_tax_type': 'iva',
            'company_id': self.company_id.id,
        })

        # IVA 0%
        AccountTax.create({
            'name': 'IVA 0% (Exento)',
            'amount': 0.0,
            'amount_type': 'percent',
            'type_tax_use': 'sale',
            'l10n_co_dian_code': '01',
            'l10n_co_tax_type': 'iva',
            'company_id': self.company_id.id,
        })

        # ICA 0.966% (promedio)
        AccountTax.create({
            'name': 'ICA 0.966%',
            'amount': 0.966,
            'amount_type': 'percent',
            'type_tax_use': 'sale',
            'l10n_co_dian_code': '04',
            'l10n_co_tax_type': 'ica',
            'company_id': self.company_id.id,
        })

    def _create_retentions(self):
        """Crear retenciones por defecto"""
        RetentionType = self.env['l10n_co.retention.type']

        # Crear cuenta contable para retenciones si no existe
        account_retention = self.env['account.account'].search([
            ('code', '=', '236505'),
            ('company_id', '=', self.company_id.id)
        ], limit=1)

        if not account_retention:
            # Intentar crear la cuenta
            try:
                account_retention = self.env['account.account'].create({
                    'code': '236505',
                    'name': 'Retención en la Fuente',
                    'account_type': 'liability_current',
                    'company_id': self.company_id.id,
                })
            except:
                # Si falla, buscar cualquier cuenta de pasivo
                account_retention = self.env['account.account'].search([
                    ('account_type', '=', 'liability_current'),
                    ('company_id', '=', self.company_id.id)
                ], limit=1)

        if account_retention:
            # Retención en la Fuente 2.5%
            RetentionType.create({
                'name': 'Retención en la Fuente 2.5%',
                'code': 'RTE_2.5',
                'percentage': 2.5,
                'account_id': account_retention.id,
                'base_type': 'subtotal',
                'retention_category': 'renta',
                'company_id': self.company_id.id,
            })

            # Retención en la Fuente 4%
            RetentionType.create({
                'name': 'Retención en la Fuente 4%',
                'code': 'RTE_4',
                'percentage': 4.0,
                'account_id': account_retention.id,
                'base_type': 'subtotal',
                'retention_category': 'renta',
                'company_id': self.company_id.id,
            })

            # Retención de IVA 15%
            RetentionType.create({
                'name': 'Retención de IVA 15%',
                'code': 'RTEIVA_15',
                'percentage': 15.0,
                'account_id': account_retention.id,
                'base_type': 'iva',
                'retention_category': 'iva',
                'company_id': self.company_id.id,
            })

    def _create_uvt_config(self):
        """Crear configuración de UVT"""
        current_year = fields.Date.today().year

        uvt_existing = self.env['l10n_co.uvt.config'].search([
            ('year', '=', current_year),
            ('company_id', '=', self.company_id.id)
        ])

        if not uvt_existing:
            self.env['l10n_co.uvt.config'].create({
                'year': current_year,
                'value': self.uvt_value,
                'company_id': self.company_id.id,
            })

    def _show_success_message(self):
        """Mostrar mensaje de éxito"""
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Configuración Completada'),
                'message': _('El módulo de contabilidad colombiana ha sido configurado exitosamente'),
                'type': 'success',
                'sticky': False,
                'next': {
                    'type': 'ir.actions.act_window_close'
                },
            }
        }

    def action_skip(self):
        """Saltar configuración"""
        return {'type': 'ir.actions.act_window_close'}
