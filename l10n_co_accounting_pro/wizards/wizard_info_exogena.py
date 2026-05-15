# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError
import base64
import io
import csv
from datetime import datetime


class WizardInfoExogena(models.TransientModel):
    """
    Asistente para generar Información Exógena (Medios Magnéticos)
    según requisitos de la DIAN
    """
    _name = 'l10n_co.wizard.info.exogena'
    _description = 'Asistente Información Exógena'

    # Periodo
    year = fields.Integer(string='Año Fiscal', required=True,
                         default=lambda self: fields.Date.today().year - 1)
    date_from = fields.Date(string='Desde', required=True)
    date_to = fields.Date(string='Hasta', required=True)

    company_id = fields.Many2one('res.company', string='Compañía',
                                 default=lambda self: self.env.company, required=True)

    # Formatos a generar
    generate_1001 = fields.Boolean(string='1001 - Pagos y Abonos en Cuenta', default=True)
    generate_1003 = fields.Boolean(string='1003 - Retenciones en la Fuente', default=True)
    generate_1005 = fields.Boolean(string='1005 - Autorretenciones CREE', default=False)
    generate_1006 = fields.Boolean(string='1006 - IVA Descontable', default=True)
    generate_1007 = fields.Boolean(string='1007 - IVA Generado', default=True)
    generate_1008 = fields.Boolean(string='1008 - Impuestos Descontables', default=False)
    generate_1009 = fields.Boolean(string='1009 - INC', default=False)
    generate_1011 = fields.Boolean(string='1011 - Ingresos Recibidos', default=True)

    # Resultados
    file_data = fields.Binary(string='Archivo Generado', readonly=True)
    file_name = fields.Char(string='Nombre del Archivo', readonly=True)
    state = fields.Selection([
        ('draft', 'Borrador'),
        ('done', 'Generado'),
    ], default='draft')

    @api.onchange('year')
    def _onchange_year(self):
        """Actualizar fechas automáticamente al cambiar año"""
        if self.year:
            self.date_from = fields.Date.from_string(f'{self.year}-01-01')
            self.date_to = fields.Date.from_string(f'{self.year}-12-31')

    def action_generate(self):
        """Generar archivos de información exógena"""
        self.ensure_one()

        # Validar fechas
        if self.date_from > self.date_to:
            raise UserError(_('La fecha inicial debe ser menor que la fecha final'))

        # Generar archivo según formato seleccionado
        output = io.BytesIO()

        # Formato 1001 - Pagos y Abonos en Cuenta
        if self.generate_1001:
            data_1001 = self._generate_format_1001()
            self._write_csv(output, '1001', data_1001)

        # Formato 1003 - Retenciones
        if self.generate_1003:
            data_1003 = self._generate_format_1003()
            self._write_csv(output, '1003', data_1003)

        # Formato 1006 - IVA Descontable
        if self.generate_1006:
            data_1006 = self._generate_format_1006()
            self._write_csv(output, '1006', data_1006)

        # Formato 1007 - IVA Generado
        if self.generate_1007:
            data_1007 = self._generate_format_1007()
            self._write_csv(output, '1007', data_1007)

        # Formato 1011 - Ingresos
        if self.generate_1011:
            data_1011 = self._generate_format_1011()
            self._write_csv(output, '1011', data_1011)

        # Generar archivo final
        filename = f"info_exogena_{self.year}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"

        self.write({
            'file_data': base64.b64encode(output.getvalue()),
            'file_name': filename,
            'state': 'done',
        })

        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }

    def _generate_format_1001(self):
        """Generar formato 1001 - Pagos y Abonos en Cuenta"""
        data = []

        # Buscar facturas de compra pagadas
        invoices = self.env['account.move'].search([
            ('move_type', 'in', ['in_invoice', 'in_refund']),
            ('state', '=', 'posted'),
            ('invoice_date', '>=', self.date_from),
            ('invoice_date', '<=', self.date_to),
            ('company_id', '=', self.company_id.id),
        ])

        for invoice in invoices:
            partner = invoice.partner_id
            data.append({
                'tipo_documento': partner.l10n_co_document_type or '31',
                'numero_identificacion': partner.vat or partner.ref or '',
                'dv': partner.l10n_co_verification_digit or '',
                'primer_apellido': '',
                'segundo_apellido': '',
                'primer_nombre': '',
                'otros_nombres': '',
                'razon_social': partner.name,
                'direccion': partner.street or '',
                'codigo_dpto': partner.state_id.code or '',
                'codigo_mpio': partner.city_id.l10n_co_dane_code if hasattr(partner, 'city_id') else '',
                'pais': partner.country_id.code or 'CO',
                'correo': partner.email or '',
                'pagos': abs(invoice.amount_total),
                'concepto': 'Compra de bienes o servicios',
            })

        return data

    def _generate_format_1003(self):
        """Generar formato 1003 - Retenciones en la Fuente"""
        data = []

        # Buscar retenciones realizadas
        retentions = self.env['l10n_co.retention.line'].search([
            ('move_id.invoice_date', '>=', self.date_from),
            ('move_id.invoice_date', '<=', self.date_to),
            ('company_id', '=', self.company_id.id),
            ('retention_type_id.retention_category', '=', 'renta'),
        ])

        for retention in retentions:
            partner = retention.move_id.partner_id
            data.append({
                'tipo_documento': partner.l10n_co_document_type or '31',
                'numero_identificacion': partner.vat or partner.ref or '',
                'dv': partner.l10n_co_verification_digit or '',
                'primer_apellido': '',
                'segundo_apellido': '',
                'primer_nombre': '',
                'otros_nombres': '',
                'razon_social': partner.name,
                'base_retencion': retention.base_amount,
                'valor_retencion': retention.amount,
                'concepto': retention.retention_type_id.code,
            })

        return data

    def _generate_format_1006(self):
        """Generar formato 1006 - IVA Descontable (compras)"""
        data = []

        # Buscar IVA en compras
        tax_lines = self.env['account.move.line'].search([
            ('move_id.move_type', 'in', ['in_invoice', 'in_refund']),
            ('move_id.state', '=', 'posted'),
            ('move_id.invoice_date', '>=', self.date_from),
            ('move_id.invoice_date', '<=', self.date_to),
            ('tax_line_id.l10n_co_tax_type', '=', 'iva'),
            ('company_id', '=', self.company_id.id),
        ])

        for line in tax_lines:
            partner = line.move_id.partner_id
            data.append({
                'tipo_documento': partner.l10n_co_document_type or '31',
                'numero_identificacion': partner.vat or partner.ref or '',
                'dv': partner.l10n_co_verification_digit or '',
                'razon_social': partner.name,
                'base_iva': abs(line.tax_base_amount),
                'valor_iva': abs(line.balance),
                'porcentaje': line.tax_line_id.amount,
            })

        return data

    def _generate_format_1007(self):
        """Generar formato 1007 - IVA Generado (ventas)"""
        data = []

        # Buscar IVA en ventas
        tax_lines = self.env['account.move.line'].search([
            ('move_id.move_type', 'in', ['out_invoice', 'out_refund']),
            ('move_id.state', '=', 'posted'),
            ('move_id.invoice_date', '>=', self.date_from),
            ('move_id.invoice_date', '<=', self.date_to),
            ('tax_line_id.l10n_co_tax_type', '=', 'iva'),
            ('company_id', '=', self.company_id.id),
        ])

        for line in tax_lines:
            partner = line.move_id.partner_id
            data.append({
                'tipo_documento': partner.l10n_co_document_type or '31',
                'numero_identificacion': partner.vat or partner.ref or '',
                'dv': partner.l10n_co_verification_digit or '',
                'razon_social': partner.name,
                'base_iva': abs(line.tax_base_amount),
                'valor_iva': abs(line.balance),
                'porcentaje': line.tax_line_id.amount,
            })

        return data

    def _generate_format_1011(self):
        """Generar formato 1011 - Ingresos Recibidos"""
        data = []

        # Buscar ingresos (facturas de venta)
        invoices = self.env['account.move'].search([
            ('move_type', 'in', ['out_invoice', 'out_refund']),
            ('state', '=', 'posted'),
            ('invoice_date', '>=', self.date_from),
            ('invoice_date', '<=', self.date_to),
            ('company_id', '=', self.company_id.id),
        ])

        for invoice in invoices:
            partner = invoice.partner_id
            data.append({
                'tipo_documento': partner.l10n_co_document_type or '31',
                'numero_identificacion': partner.vat or partner.ref or '',
                'dv': partner.l10n_co_verification_digit or '',
                'razon_social': partner.name,
                'ingresos_brutos': sum(invoice.invoice_line_ids.mapped('price_subtotal')),
                'ingresos_totales': abs(invoice.amount_total),
                'concepto': 'Venta de bienes o servicios',
            })

        return data

    def _write_csv(self, output, format_number, data):
        """Escribir datos en formato CSV"""
        if not data:
            return

        # Escribir archivo CSV
        csv_output = io.StringIO()
        if data:
            writer = csv.DictWriter(csv_output, fieldnames=data[0].keys(), delimiter=';')
            writer.writeheader()
            writer.writerows(data)

        # Convertir a bytes
        output.write(csv_output.getvalue().encode('utf-8'))

    def action_download(self):
        """Descargar archivo generado"""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content?model={self._name}&id={self.id}&field=file_data&filename={self.file_name}&download=true',
            'target': 'self',
        }
