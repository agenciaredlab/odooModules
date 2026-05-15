# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError


class WizardDianTest(models.TransientModel):
    """
    Asistente para proceso de habilitación DIAN
    Genera y envía facturas de prueba para habilitación
    """
    _name = 'l10n_co.wizard.dian.test'
    _description = 'Asistente de Pruebas DIAN'

    dian_config_id = fields.Many2one('l10n_co.dian.config', string='Configuración DIAN',
                                     required=True)
    company_id = fields.Many2one('res.company', related='dian_config_id.company_id')

    # Estado del proceso
    state = fields.Selection([
        ('info', 'Información'),
        ('generate', 'Generar Facturas'),
        ('send', 'Enviar a DIAN'),
        ('done', 'Completado'),
    ], default='info')

    # Información del test set
    test_set_id = fields.Char(string='Test Set ID', related='dian_config_id.test_set_id',
                              readonly=False, required=True)

    # Cantidad de facturas a generar
    invoice_count = fields.Integer(string='Cantidad de Facturas', default=5,
                                   help='Número de facturas de prueba a generar')

    # Resultados
    generated_invoice_ids = fields.Many2many('l10n_co.electronic.invoice',
                                            string='Facturas Generadas')
    total_generated = fields.Integer(string='Total Generadas', compute='_compute_totals')
    total_sent = fields.Integer(string='Total Enviadas', compute='_compute_totals')
    total_accepted = fields.Integer(string='Total Aceptadas', compute='_compute_totals')
    total_rejected = fields.Integer(string='Total Rechazadas', compute='_compute_totals')

    log_text = fields.Text(string='Log de Proceso', readonly=True)

    @api.depends('generated_invoice_ids', 'generated_invoice_ids.state')
    def _compute_totals(self):
        for wizard in self:
            wizard.total_generated = len(wizard.generated_invoice_ids)
            wizard.total_sent = len(wizard.generated_invoice_ids.filtered(
                lambda i: i.state in ['sent', 'accepted', 'rejected']))
            wizard.total_accepted = len(wizard.generated_invoice_ids.filtered(
                lambda i: i.state == 'accepted'))
            wizard.total_rejected = len(wizard.generated_invoice_ids.filtered(
                lambda i: i.state == 'rejected'))

    def action_next(self):
        """Avanzar al siguiente paso"""
        self.ensure_one()

        if self.state == 'info':
            self.state = 'generate'
        elif self.state == 'generate':
            self._generate_test_invoices()
            self.state = 'send'
        elif self.state == 'send':
            self._send_test_invoices()
            self.state = 'done'

        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }

    def _generate_test_invoices(self):
        """Generar facturas de prueba"""
        self._log('Iniciando generación de facturas de prueba...')

        # Buscar o crear cliente de prueba
        test_partner = self.env['res.partner'].search([
            ('name', '=', 'Cliente de Prueba DIAN'),
            ('company_id', '=', self.company_id.id),
        ], limit=1)

        if not test_partner:
            test_partner = self.env['res.partner'].create({
                'name': 'Cliente de Prueba DIAN',
                'l10n_co_document_type': '13',
                'vat': '900900900',
                'street': 'Calle de Prueba 123',
                'city': 'Bogotá',
                'country_id': self.env.ref('base.co').id,
                'company_id': self.company_id.id,
            })

        # Buscar producto de prueba
        test_product = self.env['product.product'].search([
            ('name', '=', 'Producto de Prueba DIAN'),
        ], limit=1)

        if not test_product:
            test_product = self.env['product.product'].create({
                'name': 'Producto de Prueba DIAN',
                'type': 'service',
                'list_price': 100000.00,
            })

        # Buscar diario de ventas
        journal = self.env['account.journal'].search([
            ('type', '=', 'sale'),
            ('company_id', '=', self.company_id.id),
        ], limit=1)

        if not journal:
            raise UserError(_('No hay diario de ventas configurado'))

        # Generar facturas
        generated_invoices = self.env['l10n_co.electronic.invoice']

        for i in range(self.invoice_count):
            # Crear factura
            invoice = self.env['account.move'].create({
                'move_type': 'out_invoice',
                'partner_id': test_partner.id,
                'journal_id': journal.id,
                'invoice_date': fields.Date.today(),
                'company_id': self.company_id.id,
                'invoice_line_ids': [(0, 0, {
                    'product_id': test_product.id,
                    'name': f'Producto de Prueba {i+1}',
                    'quantity': 1,
                    'price_unit': 100000.00 + (i * 10000),
                })],
            })

            # Validar factura
            invoice.action_post()

            # Crear documento electrónico
            e_invoice = self.env['l10n_co.electronic.invoice'].create({
                'name': invoice.name,
                'move_id': invoice.id,
                'partner_id': test_partner.id,
                'company_id': self.company_id.id,
                'document_type': '01',
                'dian_config_id': self.dian_config_id.id,
                'test_set_id': self.test_set_id,
            })

            # Generar XML
            e_invoice.generate_xml()

            generated_invoices |= e_invoice
            self._log(f'Factura {invoice.name} generada correctamente')

        self.generated_invoice_ids = generated_invoices
        self._log(f'\nTotal de facturas generadas: {len(generated_invoices)}')

    def _send_test_invoices(self):
        """Enviar facturas de prueba a DIAN"""
        self._log('\nIniciando envío a DIAN...')

        for e_invoice in self.generated_invoice_ids:
            try:
                e_invoice.send_to_dian()
                self._log(f'Factura {e_invoice.name} enviada - Estado: {e_invoice.state}')
            except Exception as e:
                self._log(f'Error enviando factura {e_invoice.name}: {str(e)}')

        self._log(f'\nResumen:')
        self._log(f'Total enviadas: {self.total_sent}')
        self._log(f'Aceptadas: {self.total_accepted}')
        self._log(f'Rechazadas: {self.total_rejected}')

    def _log(self, message):
        """Agregar mensaje al log"""
        current_log = self.log_text or ''
        self.log_text = current_log + '\n' + message

    def action_view_invoices(self):
        """Ver facturas generadas"""
        return {
            'type': 'ir.actions.act_window',
            'name': _('Facturas de Prueba'),
            'res_model': 'l10n_co.electronic.invoice',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', self.generated_invoice_ids.ids)],
        }
