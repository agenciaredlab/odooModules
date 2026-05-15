# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
import hashlib
import base64
from datetime import datetime
import logging

_logger = logging.getLogger(__name__)


class ElectronicInvoice(models.Model):
    """
    Gestión de Facturación Electrónica DIAN
    Soporta formato UBL 2.1 según Anexo Técnico 1.9
    """
    _name = 'l10n_co.electronic.invoice'
    _description = 'Factura Electrónica DIAN'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'

    name = fields.Char(string='Número', required=True, copy=False, tracking=True)
    move_id = fields.Many2one('account.move', string='Factura', required=True, ondelete='cascade')
    partner_id = fields.Many2one('res.partner', string='Cliente', required=True)
    company_id = fields.Many2one('res.company', string='Compañía', required=True, default=lambda self: self.env.company)

    # Estado del documento
    state = fields.Selection([
        ('draft', 'Borrador'),
        ('generated', 'XML Generado'),
        ('sent', 'Enviado a DIAN'),
        ('accepted', 'Aceptado por DIAN'),
        ('rejected', 'Rechazado por DIAN'),
        ('cancelled', 'Anulado'),
    ], string='Estado', default='draft', required=True, tracking=True)

    # Tipo de documento electrónico
    document_type = fields.Selection([
        ('01', 'Factura de Venta'),
        ('02', 'Factura de Exportación'),
        ('03', 'Factura de Contingencia'),
        ('04', 'Factura de Importación'),
        ('91', 'Nota Crédito'),
        ('92', 'Nota Débito'),
    ], string='Tipo de Documento', default='01', required=True)

    # CUFE/CUDE
    cufe_cude = fields.Char(string='CUFE/CUDE', copy=False, readonly=True, tracking=True,
                           help='Código Único de Facturación Electrónica')
    cufe_algorithm = fields.Char(string='Algoritmo CUFE', default='CUFE-SHA384')

    # Archivos XML
    xml_file = fields.Binary(string='Archivo XML', copy=False, attachment=True)
    xml_filename = fields.Char(string='Nombre XML', copy=False)
    xml_content = fields.Text(string='Contenido XML', copy=False)

    # Archivos de respuesta DIAN
    ar_xml_file = fields.Binary(string='ApplicationResponse XML', copy=False, attachment=True)
    ar_xml_filename = fields.Char(string='Nombre AR', copy=False)

    # Código QR
    qr_code = fields.Binary(string='Código QR', copy=False, attachment=True)
    qr_data = fields.Text(string='Datos QR', copy=False)

    # Información de envío DIAN
    dian_response = fields.Text(string='Respuesta DIAN', copy=False)
    dian_message = fields.Text(string='Mensaje DIAN', copy=False)
    dian_errors = fields.Text(string='Errores DIAN', copy=False)
    sent_date = fields.Datetime(string='Fecha de Envío', copy=False)
    response_date = fields.Datetime(string='Fecha de Respuesta', copy=False)

    # Configuración DIAN
    dian_config_id = fields.Many2one('l10n_co.dian.config', string='Configuración DIAN',
                                     default=lambda self: self.env['l10n_co.dian.config'].search(
                                         [('company_id', '=', self.env.company.id)], limit=1))

    # Eventos del documento
    event_ids = fields.One2many('l10n_co.electronic.invoice.event', 'invoice_id', string='Eventos')

    # Campos técnicos
    test_set_id = fields.Char(string='Test Set ID', help='Para ambiente de pruebas DIAN')
    software_id = fields.Char(string='Software ID', help='ID del software habilitado en DIAN')
    software_security_code = fields.Char(string='Software Security Code')

    def generate_xml(self):
        """Generar archivo XML en formato UBL 2.1"""
        self.ensure_one()
        try:
            xml_content = self._build_xml_ubl()
            self.xml_content = xml_content
            self.xml_filename = f"fe{self.move_id.name.replace('/', '_')}.xml"
            self.xml_file = base64.b64encode(xml_content.encode('utf-8'))

            # Generar CUFE
            self._generate_cufe()

            # Generar QR
            self._generate_qr()

            self.state = 'generated'
            self.message_post(body=_('XML generado correctamente'))

        except Exception as e:
            _logger.error(f"Error generando XML: {str(e)}")
            raise UserError(_('Error al generar XML: %s') % str(e))

    def _build_xml_ubl(self):
        """Construir XML en formato UBL 2.1 según Anexo Técnico 1.9"""
        self.ensure_one()

        # Namespace declarations
        ns = {
            'xmlns': 'urn:oasis:names:specification:ubl:schema:xsd:Invoice-2',
            'xmlns:cac': 'urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2',
            'xmlns:cbc': 'urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2',
            'xmlns:ext': 'urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2',
            'xmlns:sts': 'dian:gov:co:facturaelectronica:Structures-2-1',
            'xmlns:xades': 'http://uri.etsi.org/01903/v1.3.2#',
            'xmlns:xades141': 'http://uri.etsi.org/01903/v1.4.1#',
            'xmlns:xsi': 'http://www.w3.org/2001/XMLSchema-instance',
        }

        ns_str = ' '.join([f'{k}="{v}"' for k, v in ns.items()])

        # Build XML structure
        xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<Invoice {ns_str}>
    <ext:UBLExtensions>
        <ext:UBLExtension>
            <ext:ExtensionContent>
                <sts:DianExtensions>
                    <sts:InvoiceControl>
                        <sts:InvoiceAuthorization>{self.company_id.dian_authorization or ''}</sts:InvoiceAuthorization>
                        <sts:AuthorizationPeriod>
                            <cbc:StartDate>{self.company_id.dian_auth_start_date or ''}</cbc:StartDate>
                            <cbc:EndDate>{self.company_id.dian_auth_end_date or ''}</cbc:EndDate>
                        </sts:AuthorizationPeriod>
                        <sts:AuthorizedInvoices>
                            <sts:Prefix>{self.company_id.invoice_prefix or ''}</sts:Prefix>
                            <sts:From>{self.company_id.dian_range_from or ''}</sts:From>
                            <sts:To>{self.company_id.dian_range_to or ''}</sts:To>
                        </sts:AuthorizedInvoices>
                    </sts:InvoiceControl>
                    <sts:SoftwareProvider>
                        <sts:ProviderID schemeID="{self.company_id.partner_id.l10n_co_document_type or '31'}"
                                       schemeName="{self.company_id.partner_id.l10n_co_document_code or '31'}"
                                       schemeAgencyID="195"
                                       schemeAgencyName="CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)">
                            {self.company_id.vat or ''}
                        </sts:ProviderID>
                        <sts:SoftwareID schemeAgencyID="195"
                                       schemeAgencyName="CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)">
                            {self.software_id or self.dian_config_id.software_id or ''}
                        </sts:SoftwareID>
                    </sts:SoftwareProvider>
                </sts:DianExtensions>
            </ext:ExtensionContent>
        </ext:UBLExtension>
    </ext:UBLExtensions>

    <cbc:UBLVersionID>UBL 2.1</cbc:UBLVersionID>
    <cbc:CustomizationID>10</cbc:CustomizationID>
    <cbc:ProfileID>DIAN 2.1</cbc:ProfileID>
    <cbc:ProfileExecutionID>{self.dian_config_id.environment or 'test'}</cbc:ProfileExecutionID>
    <cbc:ID>{self.move_id.name}</cbc:ID>
    <cbc:UUID schemeID="{self.cufe_algorithm}" schemeName="CUFE-SHA384">{self.cufe_cude or ''}</cbc:UUID>
    <cbc:IssueDate>{self.move_id.invoice_date}</cbc:IssueDate>
    <cbc:IssueTime>{datetime.now().strftime('%H:%M:%S')}-05:00</cbc:IssueTime>
    <cbc:InvoiceTypeCode>{self.document_type}</cbc:InvoiceTypeCode>
    <cbc:DocumentCurrencyCode>{self.move_id.currency_id.name}</cbc:DocumentCurrencyCode>
    <cbc:LineCountNumeric>{len(self.move_id.invoice_line_ids)}</cbc:LineCountNumeric>

    {self._build_xml_supplier()}
    {self._build_xml_customer()}
    {self._build_xml_tax_total()}
    {self._build_xml_legal_monetary_total()}
    {self._build_xml_invoice_lines()}

</Invoice>'''

        return xml

    def _build_xml_supplier(self):
        """Construir sección del proveedor (emisor)"""
        company = self.company_id
        return f'''
    <cac:AccountingSupplierParty>
        <cbc:AdditionalAccountID>{company.partner_id.l10n_co_document_type or '31'}</cbc:AdditionalAccountID>
        <cac:Party>
            <cac:PartyIdentification>
                <cbc:ID schemeID="{company.partner_id.l10n_co_document_type or '31'}"
                        schemeName="{company.partner_id.l10n_co_document_code or '31'}"
                        schemeAgencyID="195"
                        schemeAgencyName="CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)">
                    {company.vat or ''}
                </cbc:ID>
            </cac:PartyIdentification>
            <cac:PartyName>
                <cbc:Name>{company.name}</cbc:Name>
            </cac:PartyName>
            <cac:PhysicalLocation>
                <cac:Address>
                    <cbc:ID>{company.partner_id.city_id.l10n_co_dane_code or ''}</cbc:ID>
                    <cbc:CityName>{company.city or ''}</cbc:CityName>
                    <cbc:CountrySubentity>{company.state_id.name or ''}</cbc:CountrySubentity>
                    <cbc:CountrySubentityCode>{company.state_id.code or ''}</cbc:CountrySubentityCode>
                    <cac:AddressLine>
                        <cbc:Line>{company.street or ''}</cbc:Line>
                    </cac:AddressLine>
                    <cac:Country>
                        <cbc:IdentificationCode>{company.country_id.code or 'CO'}</cbc:IdentificationCode>
                    </cac:Country>
                </cac:Address>
            </cac:PhysicalLocation>
            <cac:PartyTaxScheme>
                <cbc:RegistrationName>{company.name}</cbc:RegistrationName>
                <cbc:CompanyID schemeID="{company.partner_id.l10n_co_document_type or '31'}"
                              schemeName="{company.partner_id.l10n_co_document_code or '31'}"
                              schemeAgencyID="195"
                              schemeAgencyName="CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)">
                    {company.vat or ''}
                </cbc:CompanyID>
                <cac:TaxScheme>
                    <cbc:ID>01</cbc:ID>
                    <cbc:Name>IVA</cbc:Name>
                </cac:TaxScheme>
            </cac:PartyTaxScheme>
            <cac:PartyLegalEntity>
                <cbc:RegistrationName>{company.name}</cbc:RegistrationName>
                <cbc:CompanyID schemeID="{company.partner_id.l10n_co_document_type or '31'}"
                              schemeName="{company.partner_id.l10n_co_document_code or '31'}"
                              schemeAgencyID="195"
                              schemeAgencyName="CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)">
                    {company.vat or ''}
                </cbc:CompanyID>
            </cac:PartyLegalEntity>
        </cac:Party>
    </cac:AccountingSupplierParty>'''

    def _build_xml_customer(self):
        """Construir sección del cliente"""
        partner = self.partner_id
        return f'''
    <cac:AccountingCustomerParty>
        <cbc:AdditionalAccountID>{partner.l10n_co_document_type or '13'}</cbc:AdditionalAccountID>
        <cac:Party>
            <cac:PartyIdentification>
                <cbc:ID schemeID="{partner.l10n_co_document_type or '13'}"
                        schemeName="{partner.l10n_co_document_code or '13'}"
                        schemeAgencyID="195"
                        schemeAgencyName="CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)">
                    {partner.vat or partner.ref or ''}
                </cbc:ID>
            </cac:PartyIdentification>
            <cac:PartyName>
                <cbc:Name>{partner.name}</cbc:Name>
            </cac:PartyName>
            <cac:PhysicalLocation>
                <cac:Address>
                    <cbc:ID>{partner.city_id.l10n_co_dane_code if hasattr(partner, 'city_id') else ''}</cbc:ID>
                    <cbc:CityName>{partner.city or ''}</cbc:CityName>
                    <cbc:CountrySubentity>{partner.state_id.name or ''}</cbc:CountrySubentity>
                    <cbc:CountrySubentityCode>{partner.state_id.code or ''}</cbc:CountrySubentityCode>
                    <cac:AddressLine>
                        <cbc:Line>{partner.street or ''}</cbc:Line>
                    </cac:AddressLine>
                    <cac:Country>
                        <cbc:IdentificationCode>{partner.country_id.code or 'CO'}</cbc:IdentificationCode>
                    </cac:Country>
                </cac:Address>
            </cac:PhysicalLocation>
            <cac:PartyTaxScheme>
                <cbc:RegistrationName>{partner.name}</cbc:RegistrationName>
                <cbc:CompanyID schemeID="{partner.l10n_co_document_type or '13'}"
                              schemeName="{partner.l10n_co_document_code or '13'}"
                              schemeAgencyID="195"
                              schemeAgencyName="CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)">
                    {partner.vat or partner.ref or ''}
                </cbc:CompanyID>
                <cac:TaxScheme>
                    <cbc:ID>01</cbc:ID>
                    <cbc:Name>IVA</cbc:Name>
                </cac:TaxScheme>
            </cac:PartyTaxScheme>
            <cac:Person>
                <cbc:FirstName>{partner.name.split()[0] if partner.name else ''}</cbc:FirstName>
                <cbc:FamilyName>{' '.join(partner.name.split()[1:]) if partner.name and len(partner.name.split()) > 1 else ''}</cbc:FamilyName>
            </cac:Person>
        </cac:Party>
    </cac:AccountingCustomerParty>'''

    def _build_xml_tax_total(self):
        """Construir sección de totales de impuestos"""
        tax_lines = []
        for tax in self.move_id.line_ids.filtered(lambda l: l.tax_line_id):
            tax_lines.append(f'''
        <cac:TaxSubtotal>
            <cbc:TaxableAmount currencyID="{self.move_id.currency_id.name}">{abs(tax.tax_base_amount):.2f}</cbc:TaxableAmount>
            <cbc:TaxAmount currencyID="{self.move_id.currency_id.name}">{abs(tax.balance):.2f}</cbc:TaxAmount>
            <cac:TaxCategory>
                <cbc:Percent>{tax.tax_line_id.amount:.2f}</cbc:Percent>
                <cac:TaxScheme>
                    <cbc:ID>{tax.tax_line_id.l10n_co_dian_code or '01'}</cbc:ID>
                    <cbc:Name>{tax.tax_line_id.name}</cbc:Name>
                </cac:TaxScheme>
            </cac:TaxCategory>
        </cac:TaxSubtotal>''')

        total_tax = sum(self.move_id.line_ids.filtered(lambda l: l.tax_line_id).mapped('balance'))

        return f'''
    <cac:TaxTotal>
        <cbc:TaxAmount currencyID="{self.move_id.currency_id.name}">{abs(total_tax):.2f}</cbc:TaxAmount>
        {''.join(tax_lines)}
    </cac:TaxTotal>'''

    def _build_xml_legal_monetary_total(self):
        """Construir sección de totales monetarios"""
        subtotal = sum(self.move_id.invoice_line_ids.mapped('price_subtotal'))
        tax_total = abs(sum(self.move_id.line_ids.filtered(lambda l: l.tax_line_id).mapped('balance')))
        total = abs(self.move_id.amount_total)

        return f'''
    <cac:LegalMonetaryTotal>
        <cbc:LineExtensionAmount currencyID="{self.move_id.currency_id.name}">{subtotal:.2f}</cbc:LineExtensionAmount>
        <cbc:TaxExclusiveAmount currencyID="{self.move_id.currency_id.name}">{subtotal:.2f}</cbc:TaxExclusiveAmount>
        <cbc:TaxInclusiveAmount currencyID="{self.move_id.currency_id.name}">{total:.2f}</cbc:TaxInclusiveAmount>
        <cbc:PayableAmount currencyID="{self.move_id.currency_id.name}">{total:.2f}</cbc:PayableAmount>
    </cac:LegalMonetaryTotal>'''

    def _build_xml_invoice_lines(self):
        """Construir líneas de factura"""
        lines = []
        for idx, line in enumerate(self.move_id.invoice_line_ids, 1):
            tax_total = sum(line.tax_ids.mapped('amount')) * line.price_subtotal / 100
            lines.append(f'''
    <cac:InvoiceLine>
        <cbc:ID>{idx}</cbc:ID>
        <cbc:InvoicedQuantity unitCode="{line.product_uom_id.l10n_co_dian_code or 'EA'}">{line.quantity:.2f}</cbc:InvoicedQuantity>
        <cbc:LineExtensionAmount currencyID="{self.move_id.currency_id.name}">{line.price_subtotal:.2f}</cbc:LineExtensionAmount>
        <cac:Item>
            <cbc:Description>{line.name or line.product_id.name}</cbc:Description>
        </cac:Item>
        <cac:Price>
            <cbc:PriceAmount currencyID="{self.move_id.currency_id.name}">{line.price_unit:.2f}</cbc:PriceAmount>
        </cac:Price>
    </cac:InvoiceLine>''')

        return ''.join(lines)

    def _generate_cufe(self):
        """Generar CUFE (Código Único de Facturación Electrónica)"""
        self.ensure_one()

        # Componentes del CUFE según normativa DIAN
        invoice_number = self.move_id.name
        invoice_date = self.move_id.invoice_date.strftime('%Y-%m-%d') if self.move_id.invoice_date else ''
        invoice_time = datetime.now().strftime('%H:%M:%S-05:00')
        subtotal = sum(self.move_id.invoice_line_ids.mapped('price_subtotal'))
        tax_total = abs(sum(self.move_id.line_ids.filtered(lambda l: l.tax_line_id).mapped('balance')))
        total = abs(self.move_id.amount_total)
        nit_emisor = self.company_id.vat or ''
        nit_adquirente = self.partner_id.vat or self.partner_id.ref or ''
        software_security_code = self.software_security_code or self.dian_config_id.software_security_code or ''
        test_set_id = self.test_set_id or self.dian_config_id.test_set_id or ''

        # Construir string CUFE
        cufe_string = (
            f"{invoice_number}"
            f"{invoice_date}"
            f"{invoice_time}"
            f"{subtotal:.2f}"
            f"01{tax_total:.2f}"
            f"02{0:.2f}"
            f"03{0:.2f}"
            f"{total:.2f}"
            f"{nit_emisor}"
            f"{nit_adquirente}"
            f"{software_security_code}"
            f"{test_set_id}"
        )

        # Generar hash SHA-384
        cufe_hash = hashlib.sha384(cufe_string.encode('utf-8')).hexdigest()
        self.cufe_cude = cufe_hash

    def _generate_qr(self):
        """Generar código QR para la factura"""
        self.ensure_one()
        # Aquí se generaría el QR con la librería apropiada
        # Por ahora solo guardamos los datos
        qr_data = f"""
NumFac: {self.move_id.name}
FecFac: {self.move_id.invoice_date}
NitFac: {self.company_id.vat}
DocAdq: {self.partner_id.vat or self.partner_id.ref}
ValFac: {abs(self.move_id.amount_total):.2f}
ValIva: {abs(sum(self.move_id.line_ids.filtered(lambda l: l.tax_line_id).mapped('balance'))):.2f}
ValOtroIm: 0.00
ValTotal: {abs(self.move_id.amount_total):.2f}
CUFE: {self.cufe_cude}
        """
        self.qr_data = qr_data

    def send_to_dian(self):
        """Enviar documento electrónico a DIAN"""
        self.ensure_one()

        if self.state != 'generated':
            raise UserError(_('Primero debe generar el XML'))

        if not self.dian_config_id:
            raise UserError(_('No hay configuración DIAN'))

        try:
            # Llamar al servicio de integración DIAN
            dian_service = self.env['l10n_co.dian.integration']
            response = dian_service.send_invoice(self)

            self.sent_date = fields.Datetime.now()
            self.dian_response = str(response)
            self.state = 'sent'

            self.message_post(body=_('Documento enviado a DIAN'))

        except Exception as e:
            _logger.error(f"Error enviando a DIAN: {str(e)}")
            self.dian_errors = str(e)
            self.state = 'rejected'
            raise UserError(_('Error al enviar a DIAN: %s') % str(e))


class ElectronicInvoiceEvent(models.Model):
    """Eventos de documentos electrónicos (Anulación, Rechazo, etc.)"""
    _name = 'l10n_co.electronic.invoice.event'
    _description = 'Eventos de Facturación Electrónica'
    _order = 'create_date desc'

    invoice_id = fields.Many2one('l10n_co.electronic.invoice', string='Factura Electrónica', required=True, ondelete='cascade')
    event_type = fields.Selection([
        ('030', 'Acuse de Recibo'),
        ('031', 'Recibo del Bien o Servicio'),
        ('032', 'Aceptación Expresa'),
        ('033', 'Reclamo'),
        ('034', 'Rechazo'),
    ], string='Tipo de Evento', required=True)
    event_date = fields.Datetime(string='Fecha del Evento', default=fields.Datetime.now)
    notes = fields.Text(string='Observaciones')
    xml_file = fields.Binary(string='XML Evento', attachment=True)
    xml_filename = fields.Char(string='Nombre XML')
    state = fields.Selection([
        ('draft', 'Borrador'),
        ('sent', 'Enviado'),
        ('accepted', 'Aceptado'),
        ('rejected', 'Rechazado'),
    ], string='Estado', default='draft')
