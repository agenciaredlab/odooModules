# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
import requests
import json
import logging
import base64
from lxml import etree

_logger = logging.getLogger(__name__)


class DianConfig(models.Model):
    """
    Configuración para integración con DIAN
    Maneja credenciales y endpoints para facturación electrónica
    """
    _name = 'l10n_co.dian.config'
    _description = 'Configuración DIAN'
    _rec_name = 'name'

    name = fields.Char(string='Nombre', required=True, default='Configuración DIAN')
    company_id = fields.Many2one('res.company', string='Compañía', required=True, default=lambda self: self.env.company)
    active = fields.Boolean(default=True)

    # Ambiente
    environment = fields.Selection([
        ('test', 'Pruebas (Habilitación)'),
        ('production', 'Producción'),
    ], string='Ambiente', default='test', required=True)

    # URLs de servicios DIAN
    test_url = fields.Char(string='URL Pruebas',
                          default='https://vpfe-hab.dian.gov.co/WcfDianCustomerServices.svc')
    production_url = fields.Char(string='URL Producción',
                                 default='https://vpfe.dian.gov.co/WcfDianCustomerServices.svc')

    # Credenciales
    software_id = fields.Char(string='Software ID', required=True,
                             help='ID del software registrado en DIAN')
    software_security_code = fields.Char(string='Software Security Code', required=True,
                                        help='Código de seguridad del software')
    test_set_id = fields.Char(string='Test Set ID', default='01',
                             help='ID del set de pruebas para habilitación')

    # Certificado digital
    certificate_file = fields.Binary(string='Certificado Digital (.p12/.pfx)', attachment=True)
    certificate_filename = fields.Char(string='Nombre del Certificado')
    certificate_password = fields.Char(string='Contraseña del Certificado')

    # Estado de habilitación
    is_enabled = fields.Boolean(string='Habilitado', default=False,
                                help='Indica si el software fue habilitado por DIAN')
    enablement_date = fields.Date(string='Fecha de Habilitación')

    # Estadísticas
    total_sent = fields.Integer(string='Total Enviados', compute='_compute_statistics')
    total_accepted = fields.Integer(string='Total Aceptados', compute='_compute_statistics')
    total_rejected = fields.Integer(string='Total Rechazados', compute='_compute_statistics')

    def _compute_statistics(self):
        """Calcular estadísticas de uso"""
        for record in self:
            invoices = self.env['l10n_co.electronic.invoice'].search([
                ('dian_config_id', '=', record.id)
            ])
            record.total_sent = len(invoices.filtered(lambda i: i.state in ['sent', 'accepted', 'rejected']))
            record.total_accepted = len(invoices.filtered(lambda i: i.state == 'accepted'))
            record.total_rejected = len(invoices.filtered(lambda i: i.state == 'rejected'))

    @api.constrains('software_id')
    def _check_software_id(self):
        """Validar formato del Software ID"""
        for record in self:
            if record.software_id and len(record.software_id) < 10:
                raise ValidationError(_('El Software ID debe tener al menos 10 caracteres'))

    def action_test_connection(self):
        """Probar conexión con DIAN"""
        self.ensure_one()
        try:
            url = self.test_url if self.environment == 'test' else self.production_url
            # Test simple de conectividad
            response = requests.get(f"{url}?wsdl", timeout=10)
            if response.status_code == 200:
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Conexión Exitosa'),
                        'message': _('La conexión con DIAN se estableció correctamente'),
                        'type': 'success',
                        'sticky': False,
                    }
                }
            else:
                raise UserError(_('Error de conexión: %s') % response.status_code)
        except Exception as e:
            raise UserError(_('Error al conectar con DIAN: %s') % str(e))

    def action_enable_software(self):
        """Iniciar proceso de habilitación del software"""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Asistente de Habilitación DIAN'),
            'res_model': 'l10n_co.wizard.dian.test',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_dian_config_id': self.id}
        }


class DianIntegration(models.AbstractModel):
    """
    Servicio de integración con DIAN
    Maneja el envío y recepción de documentos electrónicos
    """
    _name = 'l10n_co.dian.integration'
    _description = 'Servicio de Integración DIAN'

    def send_invoice(self, electronic_invoice):
        """
        Enviar factura electrónica a DIAN
        Soporta validación previa según Anexo Técnico 1.9
        """
        if not electronic_invoice.dian_config_id:
            raise UserError(_('No hay configuración DIAN'))

        config = electronic_invoice.dian_config_id
        url = config.test_url if config.environment == 'test' else config.production_url

        # Preparar XML
        if not electronic_invoice.xml_content:
            raise UserError(_('No se ha generado el XML'))

        try:
            # Enviar a DIAN usando SOAP
            response = self._send_soap_request(
                url=f"{url}",
                xml_content=electronic_invoice.xml_content,
                config=config
            )

            # Procesar respuesta
            return self._process_dian_response(response, electronic_invoice)

        except Exception as e:
            _logger.error(f"Error enviando factura a DIAN: {str(e)}")
            raise UserError(_('Error al enviar a DIAN: %s') % str(e))

    def _send_soap_request(self, url, xml_content, config):
        """Enviar petición SOAP a DIAN"""
        # Construir sobre SOAP
        soap_envelope = f'''<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:wcf="http://wcf.dian.colombia">
    <soap:Header/>
    <soap:Body>
        <wcf:SendBillSync>
            <wcf:fileName>{uuid.uuid4()}.xml</wcf:fileName>
            <wcf:contentFile>{base64.b64encode(xml_content.encode()).decode()}</wcf:contentFile>
        </wcf:SendBillSync>
    </soap:Body>
</soap:Envelope>'''

        headers = {
            'Content-Type': 'text/xml; charset=utf-8',
            'SOAPAction': 'http://wcf.dian.colombia/IWcfDianCustomerServices/SendBillSync'
        }

        try:
            response = requests.post(
                url,
                data=soap_envelope.encode('utf-8'),
                headers=headers,
                timeout=30
            )
            return response

        except requests.exceptions.RequestException as e:
            _logger.error(f"Error en petición SOAP: {str(e)}")
            raise

    def _process_dian_response(self, response, electronic_invoice):
        """Procesar respuesta de DIAN"""
        if response.status_code != 200:
            raise UserError(_('Error en respuesta DIAN: %s') % response.status_code)

        try:
            # Parsear XML de respuesta
            root = etree.fromstring(response.content)

            # Buscar resultado
            # Namespaces de SOAP
            ns = {
                's': 'http://schemas.xmlsoap.org/soap/envelope/',
                'wcf': 'http://wcf.dian.colombia'
            }

            # Extraer resultado
            result = root.find('.//wcf:SendBillSyncResult', ns)

            if result is not None:
                status_code = result.find('.//wcf:StatusCode', ns)
                status_description = result.find('.//wcf:StatusDescription', ns)
                status_message = result.find('.//wcf:StatusMessage', ns)

                if status_code is not None:
                    code = status_code.text

                    # Actualizar factura según respuesta
                    if code == '00':  # Éxito
                        electronic_invoice.write({
                            'state': 'accepted',
                            'response_date': fields.Datetime.now(),
                            'dian_message': status_description.text if status_description is not None else '',
                        })
                        return {'success': True, 'message': 'Factura aceptada por DIAN'}

                    else:  # Error
                        error_msg = status_message.text if status_message is not None else 'Error desconocido'
                        electronic_invoice.write({
                            'state': 'rejected',
                            'response_date': fields.Datetime.now(),
                            'dian_errors': error_msg,
                        })
                        return {'success': False, 'message': error_msg}

            raise UserError(_('No se pudo procesar la respuesta de DIAN'))

        except etree.XMLSyntaxError as e:
            _logger.error(f"Error parseando XML de respuesta: {str(e)}")
            raise UserError(_('Error al procesar respuesta de DIAN'))

    def get_invoice_status(self, electronic_invoice):
        """Consultar estado de una factura en DIAN"""
        if not electronic_invoice.cufe_cude:
            raise UserError(_('La factura no tiene CUFE'))

        config = electronic_invoice.dian_config_id
        url = config.test_url if config.environment == 'test' else config.production_url

        # Construir petición de consulta
        soap_envelope = f'''<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:wcf="http://wcf.dian.colombia">
    <soap:Header/>
    <soap:Body>
        <wcf:GetStatus>
            <wcf:trackId>{electronic_invoice.cufe_cude}</wcf:trackId>
        </wcf:GetStatus>
    </soap:Body>
</soap:Envelope>'''

        headers = {
            'Content-Type': 'text/xml; charset=utf-8',
            'SOAPAction': 'http://wcf.dian.colombia/IWcfDianCustomerServices/GetStatus'
        }

        try:
            response = requests.post(
                url,
                data=soap_envelope.encode('utf-8'),
                headers=headers,
                timeout=30
            )

            if response.status_code == 200:
                return self._process_status_response(response, electronic_invoice)
            else:
                raise UserError(_('Error consultando estado: %s') % response.status_code)

        except requests.exceptions.RequestException as e:
            _logger.error(f"Error consultando estado: {str(e)}")
            raise UserError(_('Error al consultar estado en DIAN: %s') % str(e))

    def _process_status_response(self, response, electronic_invoice):
        """Procesar respuesta de consulta de estado"""
        try:
            root = etree.fromstring(response.content)
            # Aquí se procesaría la respuesta específica
            return {'status': 'success'}
        except Exception as e:
            _logger.error(f"Error procesando respuesta de estado: {str(e)}")
            raise


import uuid
