# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
import base64
import csv
import io
from datetime import datetime


class ExogenousInformation(models.Model):
    """Información Exógena - Medios Magnéticos DIAN"""
    _name = 'l10n_co.exogenous.information'
    _description = 'Información Exógena DIAN'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'year desc, id desc'

    name = fields.Char('Referencia', compute='_compute_name', store=True)
    year = fields.Integer('Año Gravable', required=True, default=lambda self: fields.Date.today().year - 1, tracking=True)

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('calculated', 'Calculado'),
        ('validated', 'Validado'),
        ('sent', 'Enviado a DIAN'),
    ], string='Estado', default='draft', required=True, tracking=True)

    # Formatos generados
    format_1001 = fields.Binary('Formato 1001 - Pagos y Retenciones', attachment=True)
    format_1001_filename = fields.Char('Nombre Archivo 1001')

    format_1003 = fields.Binary('Formato 1003 - Retenciones Practicadas', attachment=True)
    format_1003_filename = fields.Char('Nombre Archivo 1003')

    format_1005 = fields.Binary('Formato 1005 - Ingresos Recibidos', attachment=True)
    format_1005_filename = fields.Char('Nombre Archivo 1005')

    format_1006 = fields.Binary('Formato 1006 - IVA Descontable', attachment=True)
    format_1006_filename = fields.Char('Nombre Archivo 1006')

    format_1007 = fields.Binary('Formato 1007 - Retención IVA', attachment=True)
    format_1007_filename = fields.Char('Nombre Archivo 1007')

    format_1008 = fields.Binary('Formato 1008 - Ingresos por Rentas de Trabajo', attachment=True)
    format_1008_filename = fields.Char('Nombre Archivo 1008')

    format_1009 = fields.Binary('Formato 1009 - Costos y Deducciones Nómina', attachment=True)
    format_1009_filename = fields.Char('Nombre Archivo 1009')

    format_1010 = fields.Binary('Formato 1010 - Aportes Parafiscales', attachment=True)
    format_1010_filename = fields.Char('Nombre Archivo 1010')

    format_1011 = fields.Binary('Formato 1011 - Pasivos', attachment=True)
    format_1011_filename = fields.Char('Nombre Archivo 1011')

    format_1012 = fields.Binary('Formato 1012 - Información por País', attachment=True)
    format_1012_filename = fields.Char('Nombre Archivo 1012')

    # Resumen
    total_partners = fields.Integer('Total Terceros', compute='_compute_summary', store=True)
    total_amount = fields.Monetary('Monto Total Reportado', currency_field='currency_id',
                                    compute='_compute_summary', store=True)

    # Líneas de información
    line_ids = fields.One2many('l10n_co.exogenous.information.line', 'exogenous_id', 'Líneas de Información')

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    notes = fields.Text('Notas')

    @api.depends('year')
    def _compute_name(self):
        for record in self:
            record.name = f'Información Exógena {record.year}'

    @api.depends('line_ids.amount')
    def _compute_summary(self):
        for record in self:
            record.total_partners = len(record.line_ids.mapped('partner_id'))
            record.total_amount = sum(record.line_ids.mapped('amount'))

    def action_calculate_exogenous(self):
        """Calcular información exógena del año"""
        self.ensure_one()

        # Limpiar líneas existentes
        self.line_ids.unlink()

        # Obtener movimientos contables del año
        date_start = datetime(self.year, 1, 1).date()
        date_end = datetime(self.year, 12, 31).date()

        # Buscar todos los pagos/abonos a terceros
        move_lines = self.env['account.move.line'].search([
            ('company_id', '=', self.company_id.id),
            ('date', '>=', date_start),
            ('date', '<=', date_end),
            ('parent_state', '=', 'posted'),
            ('partner_id', '!=', False),
        ])

        # Agrupar por tercero
        partner_data = {}
        for line in move_lines:
            partner = line.partner_id
            if partner.id not in partner_data:
                partner_data[partner.id] = {
                    'partner_id': partner.id,
                    'payments': 0.0,
                    'withholdings': 0.0,
                    'purchases': 0.0,
                    'sales': 0.0,
                }

            # Clasificar según la cuenta
            if line.account_id.code and line.account_id.code.startswith('2365'):  # Retenciones
                partner_data[partner.id]['withholdings'] += abs(line.credit - line.debit)
            elif line.credit > 0:  # Pagos/abonos
                partner_data[partner.id]['payments'] += line.credit
            elif line.debit > 0:  # Compras
                partner_data[partner.id]['purchases'] += line.debit

        # Crear líneas de información exógena
        for partner_id, data in partner_data.items():
            # Solo reportar si supera el umbral mínimo (configurar según normativa)
            if data['payments'] >= 500000 or data['withholdings'] >= 100000:  # Ejemplo
                self.env['l10n_co.exogenous.information.line'].create({
                    'exogenous_id': self.id,
                    'partner_id': partner_id,
                    'concept': 'payments',
                    'amount': data['payments'],
                    'withholding_amount': data['withholdings'],
                })

        self.state = 'calculated'
        return True

    def action_generate_format_1001(self):
        """Generar formato 1001 - Pagos o abonos en cuenta y retenciones practicadas"""
        self.ensure_one()

        output = io.StringIO()
        writer = csv.writer(output, delimiter='|')

        # Encabezado según especificaciones DIAN
        headers = [
            'Tipo de documento',
            'Número identificación',
            'Primer apellido',
            'Segundo apellido',
            'Primer nombre',
            'Otros nombres',
            'Razón social',
            'Dirección',
            'Código dpto',
            'Código mun',
            'País',
            'Pago o abono en cuenta deducible',
            'Pago o abono en cuenta NO deducible',
            'IVA mayor valor del costo',
            'Retención en la fuente practicada renta',
            'Retención asumida',
            'Retención en la fuente practicada IVA régimen común',
            'Retención en la fuente practicada IVA régimen simplificado',
        ]
        writer.writerow(headers)

        # Datos
        for line in self.line_ids.filtered(lambda l: l.concept == 'payments'):
            partner = line.partner_id

            row = [
                partner.l10n_latam_identification_type_id.l10n_co_document_code or '31',  # Tipo doc
                partner.vat or '',  # NIT
                '',  # Primer apellido
                '',  # Segundo apellido
                '',  # Primer nombre
                '',  # Otros nombres
                partner.name or '',  # Razón social
                partner.street or '',  # Dirección
                partner.state_id.code if partner.state_id else '',  # Código dpto
                partner.city_id.code if hasattr(partner, 'city_id') and partner.city_id else '',  # Código mun
                partner.country_id.code or 'CO',  # País
                int(line.amount),  # Pago deducible
                0,  # Pago NO deducible
                0,  # IVA mayor valor
                int(line.withholding_amount),  # Retención renta
                0,  # Retención asumida
                0,  # Retención IVA común
                0,  # Retención IVA simplificado
            ]
            writer.writerow(row)

        # Guardar archivo
        content = output.getvalue()
        output.close()

        filename = f'F1001_{self.year}_{self.company_id.vat}.txt'
        self.write({
            'format_1001': base64.b64encode(content.encode('latin-1')),
            'format_1001_filename': filename,
        })

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Formato Generado'),
                'message': f'Formato 1001 generado exitosamente: {filename}',
                'type': 'success',
                'sticky': False,
            }
        }

    def action_generate_all_formats(self):
        """Generar todos los formatos requeridos"""
        self.ensure_one()

        if self.state != 'calculated':
            raise ValidationError(_('Debe calcular la información exógena primero.'))

        # Generar cada formato
        self.action_generate_format_1001()
        # Aquí se pueden agregar los otros formatos

        self.state = 'validated'
        return True


class ExogenousInformationLine(models.Model):
    """Líneas de información exógena"""
    _name = 'l10n_co.exogenous.information.line'
    _description = 'Línea de Información Exógena'
    _order = 'partner_id'

    exogenous_id = fields.Many2one('l10n_co.exogenous.information', 'Información Exógena',
                                    required=True, ondelete='cascade')
    partner_id = fields.Many2one('res.partner', 'Tercero', required=True)

    concept = fields.Selection([
        ('payments', 'Pagos y Abonos'),
        ('withholdings_received', 'Retenciones Recibidas'),
        ('income', 'Ingresos'),
        ('purchases', 'Compras'),
        ('payroll', 'Nómina'),
        ('other', 'Otro'),
    ], string='Concepto', required=True)

    amount = fields.Monetary('Monto', currency_field='currency_id', required=True)
    withholding_amount = fields.Monetary('Retención', currency_field='currency_id', default=0.0)

    company_id = fields.Many2one('res.company', related='exogenous_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)


class TaxDeclaration(models.Model):
    """Declaraciones Tributarias - IVA, ICA, Retención en la Fuente"""
    _name = 'l10n_co.tax.declaration'
    _description = 'Declaración Tributaria'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'period desc, id desc'

    name = fields.Char('Referencia', compute='_compute_name', store=True)

    declaration_type = fields.Selection([
        ('iva', 'IVA Bimestral'),
        ('retefuente', 'Retención en la Fuente'),
        ('ica', 'Industria y Comercio (ICA)'),
        ('renta', 'Renta Anual'),
    ], string='Tipo de Declaración', required=True, tracking=True)

    period = fields.Char('Período', required=True, help='YYYY-MM para mensual, YYYY-B1/B2/B3... para bimestral')
    year = fields.Integer('Año', required=True, default=lambda self: fields.Date.today().year)

    date_from = fields.Date('Fecha Desde', required=True, tracking=True)
    date_to = fields.Date('Fecha Hasta', required=True, tracking=True)
    due_date = fields.Date('Fecha Vencimiento', tracking=True)

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('calculated', 'Calculado'),
        ('filed', 'Presentada'),
        ('paid', 'Pagada'),
    ], string='Estado', default='draft', required=True, tracking=True)

    # Valores calculados
    taxable_base = fields.Monetary('Base Gravable', currency_field='currency_id',
                                    compute='_compute_values', store=True)
    tax_amount = fields.Monetary('Impuesto a Pagar', currency_field='currency_id',
                                  compute='_compute_values', store=True)
    withholdings = fields.Monetary('Retenciones', currency_field='currency_id',
                                    compute='_compute_values', store=True)
    balance_favor = fields.Monetary('Saldo a Favor Período Anterior', currency_field='currency_id', default=0.0)
    sanctions = fields.Monetary('Sanciones', currency_field='currency_id', default=0.0)
    total_to_pay = fields.Monetary('Total a Pagar', currency_field='currency_id',
                                    compute='_compute_total_to_pay', store=True)

    # Líneas de detalle
    line_ids = fields.One2many('l10n_co.tax.declaration.line', 'declaration_id', 'Líneas de Detalle')

    # Información de presentación
    form_number = fields.Char('Número de Formulario')
    filing_date = fields.Date('Fecha de Presentación')
    payment_date = fields.Date('Fecha de Pago')
    payment_reference = fields.Char('Referencia de Pago')

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    notes = fields.Text('Notas')

    @api.depends('declaration_type', 'period', 'year')
    def _compute_name(self):
        for record in self:
            type_names = {
                'iva': 'IVA',
                'retefuente': 'Retención Fuente',
                'ica': 'ICA',
                'renta': 'Renta',
            }
            type_name = type_names.get(record.declaration_type, record.declaration_type)
            record.name = f'{type_name} - {record.period}'

    @api.depends('line_ids.taxable_base', 'line_ids.tax_amount', 'line_ids.withholding')
    def _compute_values(self):
        for record in self:
            record.taxable_base = sum(record.line_ids.mapped('taxable_base'))
            record.tax_amount = sum(record.line_ids.mapped('tax_amount'))
            record.withholdings = sum(record.line_ids.mapped('withholding'))

    @api.depends('tax_amount', 'withholdings', 'balance_favor', 'sanctions')
    def _compute_total_to_pay(self):
        for record in self:
            record.total_to_pay = record.tax_amount - record.withholdings - record.balance_favor + record.sanctions

    def action_calculate_declaration(self):
        """Calcular declaración tributaria"""
        self.ensure_one()

        # Limpiar líneas existentes
        self.line_ids.unlink()

        # Obtener movimientos contables del período
        move_lines = self.env['account.move.line'].search([
            ('company_id', '=', self.company_id.id),
            ('date', '>=', self.date_from),
            ('date', '<=', self.date_to),
            ('parent_state', '=', 'posted'),
        ])

        if self.declaration_type == 'iva':
            self._calculate_iva_declaration(move_lines)
        elif self.declaration_type == 'retefuente':
            self._calculate_retefuente_declaration(move_lines)
        elif self.declaration_type == 'ica':
            self._calculate_ica_declaration(move_lines)

        self.state = 'calculated'
        return True

    def _calculate_iva_declaration(self, move_lines):
        """Calcular declaración de IVA"""
        # IVA generado (ventas)
        iva_generated_lines = move_lines.filtered(
            lambda l: l.tax_line_id and l.tax_line_id.tax_group_id.name == 'IVA' and l.credit > 0
        )

        # IVA descontable (compras)
        iva_deductible_lines = move_lines.filtered(
            lambda l: l.tax_line_id and l.tax_line_id.tax_group_id.name == 'IVA' and l.debit > 0
        )

        # IVA Generado
        if iva_generated_lines:
            taxable_sales = sum(iva_generated_lines.mapped('tax_base_amount'))
            iva_generated = sum(iva_generated_lines.mapped('credit'))

            self.env['l10n_co.tax.declaration.line'].create({
                'declaration_id': self.id,
                'concept': 'iva_generated',
                'description': 'IVA Generado - Ventas',
                'taxable_base': taxable_sales,
                'tax_amount': iva_generated,
            })

        # IVA Descontable
        if iva_deductible_lines:
            taxable_purchases = sum(iva_deductible_lines.mapped('tax_base_amount'))
            iva_deductible = sum(iva_deductible_lines.mapped('debit'))

            self.env['l10n_co.tax.declaration.line'].create({
                'declaration_id': self.id,
                'concept': 'iva_deductible',
                'description': 'IVA Descontable - Compras',
                'taxable_base': taxable_purchases,
                'tax_amount': -iva_deductible,  # Negativo porque es a favor
            })

    def _calculate_retefuente_declaration(self, move_lines):
        """Calcular declaración de retención en la fuente"""
        # Retenciones practicadas
        retention_lines = move_lines.filtered(
            lambda l: l.account_id.code and l.account_id.code.startswith('2365')
        )

        # Agrupar por concepto de retención
        retention_by_concept = {}
        for line in retention_lines:
            concept = line.account_id.name
            if concept not in retention_by_concept:
                retention_by_concept[concept] = {
                    'base': 0.0,
                    'retention': 0.0,
                }

            retention_by_concept[concept]['base'] += abs(line.tax_base_amount or line.debit or line.credit)
            retention_by_concept[concept]['retention'] += abs(line.credit - line.debit)

        # Crear líneas
        for concept, data in retention_by_concept.items():
            self.env['l10n_co.tax.declaration.line'].create({
                'declaration_id': self.id,
                'concept': 'retention',
                'description': concept,
                'taxable_base': data['base'],
                'withholding': data['retention'],
            })

    def _calculate_ica_declaration(self, move_lines):
        """Calcular declaración de ICA"""
        # ICA sobre ingresos
        income_lines = move_lines.filtered(
            lambda l: l.account_id.code and l.account_id.code.startswith('4') and l.credit > 0
        )

        total_income = sum(income_lines.mapped('credit'))

        # Tasa de ICA (configurar según municipio, generalmente entre 0.2% y 1.4%)
        ica_rate = self.company_id.ica_rate or 0.01  # 1% por defecto

        self.env['l10n_co.tax.declaration.line'].create({
            'declaration_id': self.id,
            'concept': 'ica',
            'description': 'ICA sobre Ingresos',
            'taxable_base': total_income,
            'tax_amount': total_income * ica_rate,
        })

    def action_file_declaration(self):
        """Marcar declaración como presentada"""
        self.write({
            'state': 'filed',
            'filing_date': fields.Date.today(),
        })
        return True

    def action_mark_paid(self):
        """Marcar declaración como pagada"""
        self.write({
            'state': 'paid',
            'payment_date': fields.Date.today(),
        })
        return True


class TaxDeclarationLine(models.Model):
    """Líneas de detalle de declaraciones tributarias"""
    _name = 'l10n_co.tax.declaration.line'
    _description = 'Línea de Declaración Tributaria'
    _order = 'sequence, id'

    declaration_id = fields.Many2one('l10n_co.tax.declaration', 'Declaración',
                                      required=True, ondelete='cascade')
    sequence = fields.Integer('Secuencia', default=10)

    concept = fields.Selection([
        ('iva_generated', 'IVA Generado'),
        ('iva_deductible', 'IVA Descontable'),
        ('retention', 'Retención Practicada'),
        ('ica', 'ICA'),
        ('income', 'Ingreso'),
        ('cost', 'Costo'),
        ('deduction', 'Deducción'),
        ('other', 'Otro'),
    ], string='Concepto', required=True)

    description = fields.Char('Descripción', required=True)

    taxable_base = fields.Monetary('Base Gravable', currency_field='currency_id', default=0.0)
    tax_rate = fields.Float('Tarifa %', default=0.0)
    tax_amount = fields.Monetary('Impuesto', currency_field='currency_id', default=0.0)
    withholding = fields.Monetary('Retención', currency_field='currency_id', default=0.0)

    company_id = fields.Many2one('res.company', related='declaration_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)


class ResCompany(models.Model):
    """Extender compañía para configuración tributaria"""
    _inherit = 'res.company'

    ica_rate = fields.Float('Tarifa ICA (%)', default=1.0, help='Tarifa de Industria y Comercio según municipio')
    exogenous_threshold = fields.Monetary('Umbral Información Exógena', default=500000,
                                           help='Monto mínimo para reportar en información exógena')
