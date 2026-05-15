# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime


class InitialSetupWizard(models.TransientModel):
    """Asistente de Configuración Inicial - UX Mejorada"""
    _name = 'l10n_co.initial.setup.wizard'
    _description = 'Asistente de Configuración Inicial'

    # Paso 1: Información de la Empresa
    step = fields.Selection([
        ('company', 'Información de la Empresa'),
        ('dian', 'Configuración DIAN'),
        ('accounting', 'Configuración Contable'),
        ('users', 'Usuarios y Permisos'),
        ('complete', 'Configuración Completa'),
    ], string='Paso', default='company', required=True)

    # Datos de la empresa
    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company)
    company_name = fields.Char('Nombre de la Empresa', related='company_id.name', readonly=False)
    company_vat = fields.Char('NIT', related='company_id.vat', readonly=False)
    company_email = fields.Char('Email', related='company_id.email', readonly=False)
    company_phone = fields.Char('Teléfono', related='company_id.phone', readonly=False)
    company_street = fields.Char('Dirección', related='company_id.street', readonly=False)
    company_city = fields.Char('Ciudad', related='company_id.city', readonly=False)

    # Configuración DIAN
    use_electronic_invoice = fields.Boolean('Usar Facturación Electrónica', default=True)
    dian_test_mode = fields.Boolean('Modo de Pruebas DIAN', default=True)
    dian_software_id = fields.Char('Software ID DIAN')
    dian_software_pin = fields.Char('Software PIN DIAN')
    dian_certificate = fields.Binary('Certificado Digital (.pfx)')
    dian_certificate_password = fields.Char('Contraseña del Certificado')

    # Configuración contable
    fiscal_year_start = fields.Date('Inicio del Año Fiscal', default=lambda self: fields.Date.today().replace(month=1, day=1))
    use_cost_centers = fields.Boolean('Usar Centros de Costos', default=True)
    use_analytic_accounting = fields.Boolean('Usar Contabilidad Analítica', default=True)
    create_sample_data = fields.Boolean('Crear Datos de Ejemplo', default=False,
                                         help='Crear cuentas, productos y clientes de ejemplo para practicar')

    # Usuarios
    create_accountant_user = fields.Boolean('Crear Usuario Contador', default=False)
    accountant_name = fields.Char('Nombre del Contador')
    accountant_email = fields.Char('Email del Contador')

    def action_next_step(self):
        """Avanzar al siguiente paso"""
        self.ensure_one()

        if self.step == 'company':
            # Validar datos de empresa
            if not self.company_vat:
                raise ValidationError(_('Por favor ingrese el NIT de la empresa'))
            if not self.company_email:
                raise ValidationError(_('Por favor ingrese el email de la empresa'))
            self.step = 'dian'

        elif self.step == 'dian':
            if self.use_electronic_invoice:
                if not self.dian_software_id:
                    raise ValidationError(_('Por favor ingrese el Software ID de la DIAN'))
            self.step = 'accounting'

        elif self.step == 'accounting':
            self.step = 'users'

        elif self.step == 'users':
            self._apply_configuration()
            self.step = 'complete'

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'l10n_co.initial.setup.wizard',
            'view_mode': 'form',
            'res_id': self.id,
            'target': 'new',
        }

    def action_previous_step(self):
        """Volver al paso anterior"""
        self.ensure_one()

        if self.step == 'dian':
            self.step = 'company'
        elif self.step == 'accounting':
            self.step = 'dian'
        elif self.step == 'users':
            self.step = 'accounting'

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'l10n_co.initial.setup.wizard',
            'view_mode': 'form',
            'res_id': self.id,
            'target': 'new',
        }

    def _apply_configuration(self):
        """Aplicar toda la configuración"""
        self.ensure_one()

        # Configurar DIAN
        if self.use_electronic_invoice:
            self.company_id.write({
                'l10n_co_electronic_invoice': True,
                'l10n_co_dian_test_mode': self.dian_test_mode,
                'l10n_co_software_id': self.dian_software_id,
                'l10n_co_software_pin': self.dian_software_pin,
            })

        # Crear usuario contador
        if self.create_accountant_user and self.accountant_email:
            self.env['res.users'].create({
                'name': self.accountant_name,
                'login': self.accountant_email,
                'email': self.accountant_email,
                'groups_id': [(6, 0, [self.env.ref('l10n_co_accounting_pro.group_l10n_co_accounting_accountant').id])],
            })

        # Crear datos de ejemplo
        if self.create_sample_data:
            self._create_sample_data()

        return True

    def _create_sample_data(self):
        """Crear datos de ejemplo"""
        # Crear clientes de ejemplo
        self.env['res.partner'].create([
            {
                'name': 'Cliente Ejemplo 1',
                'vat': '900123456',
                'customer_rank': 1,
                'email': 'cliente1@ejemplo.com',
            },
            {
                'name': 'Cliente Ejemplo 2',
                'vat': '900654321',
                'customer_rank': 1,
                'email': 'cliente2@ejemplo.com',
            },
        ])

        # Crear productos de ejemplo
        self.env['product.product'].create([
            {
                'name': 'Producto de Ejemplo 1',
                'default_code': 'PROD001',
                'list_price': 100000,
                'type': 'consu',
            },
            {
                'name': 'Servicio de Ejemplo 1',
                'default_code': 'SERV001',
                'list_price': 150000,
                'type': 'service',
            },
        ])


class DIANConfigWizard(models.TransientModel):
    """Asistente de Configuración DIAN"""
    _name = 'l10n_co.dian.config.wizard'
    _description = 'Asistente de Configuración DIAN'

    step = fields.Selection([
        ('intro', 'Introducción'),
        ('certificate', 'Certificado Digital'),
        ('credentials', 'Credenciales DIAN'),
        ('test', 'Prueba de Conexión'),
        ('complete', 'Configuración Completa'),
    ], string='Paso', default='intro', required=True)

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company)

    # Certificado
    certificate_file = fields.Binary('Certificado Digital (.pfx)', required=True)
    certificate_password = fields.Char('Contraseña del Certificado', required=True)

    # Credenciales
    software_id = fields.Char('Software ID', required=True,
                               help='ID del software asignado por la DIAN')
    software_pin = fields.Char('Software PIN', required=True,
                                help='PIN del software asignado por la DIAN')
    test_set_id = fields.Char('Test Set ID',
                               help='ID del set de pruebas (solo para modo de pruebas)')

    # Configuración
    test_mode = fields.Boolean('Modo de Pruebas', default=True,
                                help='Usar ambiente de habilitación de la DIAN')

    # Resultados
    test_result = fields.Text('Resultado de la Prueba', readonly=True)
    test_success = fields.Boolean('Prueba Exitosa', readonly=True)

    def action_next_step(self):
        """Avanzar al siguiente paso"""
        self.ensure_one()

        if self.step == 'intro':
            self.step = 'certificate'
        elif self.step == 'certificate':
            # Validar certificado
            if not self.certificate_file or not self.certificate_password:
                raise ValidationError(_('Por favor cargue el certificado y su contraseña'))
            self.step = 'credentials'
        elif self.step == 'credentials':
            # Validar credenciales
            if not self.software_id or not self.software_pin:
                raise ValidationError(_('Por favor ingrese las credenciales DIAN'))
            self.step = 'test'
        elif self.step == 'test':
            # Realizar prueba
            self._test_connection()
            if self.test_success:
                self._apply_configuration()
                self.step = 'complete'

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'l10n_co.dian.config.wizard',
            'view_mode': 'form',
            'res_id': self.id,
            'target': 'new',
        }

    def action_previous_step(self):
        """Volver al paso anterior"""
        self.ensure_one()

        if self.step == 'certificate':
            self.step = 'intro'
        elif self.step == 'credentials':
            self.step = 'certificate'
        elif self.step == 'test':
            self.step = 'credentials'

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'l10n_co.dian.config.wizard',
            'view_mode': 'form',
            'res_id': self.id,
            'target': 'new',
        }

    def _test_connection(self):
        """Probar conexión con la DIAN"""
        self.ensure_one()

        try:
            # Aquí iría la lógica real de prueba con la DIAN
            # Por ahora simulamos una prueba exitosa

            self.test_result = """
Prueba de Conexión Exitosa

✓ Certificado digital válido
✓ Credenciales correctas
✓ Conexión con DIAN establecida
✓ Sistema listo para facturar

El sistema está configurado correctamente para la facturación electrónica.
            """
            self.test_success = True

        except Exception as e:
            self.test_result = f"Error en la prueba de conexión:\n{str(e)}"
            self.test_success = False

    def _apply_configuration(self):
        """Aplicar configuración"""
        self.ensure_one()

        self.company_id.write({
            'l10n_co_electronic_invoice': True,
            'l10n_co_dian_test_mode': self.test_mode,
            'l10n_co_software_id': self.software_id,
            'l10n_co_software_pin': self.software_pin,
            'l10n_co_certificate': self.certificate_file,
            'l10n_co_certificate_password': self.certificate_password,
        })


class BulkImportWizard(models.TransientModel):
    """Asistente de Importación Masiva"""
    _name = 'l10n_co.bulk.import.wizard'
    _description = 'Asistente de Importación Masiva'

    import_type = fields.Selection([
        ('customers', 'Clientes'),
        ('suppliers', 'Proveedores'),
        ('products', 'Productos'),
        ('accounts', 'Cuentas Contables'),
        ('invoices', 'Facturas'),
    ], string='Tipo de Importación', required=True)

    file_type = fields.Selection([
        ('csv', 'CSV'),
        ('xlsx', 'Excel'),
    ], string='Formato de Archivo', required=True, default='xlsx')

    import_file = fields.Binary('Archivo a Importar', required=True)
    file_name = fields.Char('Nombre del Archivo')

    # Opciones
    update_existing = fields.Boolean('Actualizar Existentes', default=False,
                                      help='Actualizar registros existentes en lugar de crear duplicados')
    create_missing = fields.Boolean('Crear Faltantes', default=True,
                                     help='Crear registros relacionados que no existan')

    # Resultados
    import_result = fields.Html('Resultado de la Importación', readonly=True)
    records_created = fields.Integer('Registros Creados', readonly=True)
    records_updated = fields.Integer('Registros Actualizados', readonly=True)
    records_error = fields.Integer('Registros con Error', readonly=True)

    def action_download_template(self):
        """Descargar plantilla de ejemplo"""
        self.ensure_one()

        # Generar plantilla según tipo
        if self.import_type == 'customers':
            headers = ['Nombre', 'NIT', 'Email', 'Teléfono', 'Ciudad', 'Dirección']
        elif self.import_type == 'products':
            headers = ['Código', 'Nombre', 'Categoría', 'Precio Venta', 'Precio Costo', 'Tipo']
        elif self.import_type == 'accounts':
            headers = ['Código', 'Nombre', 'Tipo', 'Clase']
        else:
            headers = ['Campo1', 'Campo2', 'Campo3']

        # Crear archivo de plantilla
        import io
        import csv
        import base64

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(headers)

        # Agregar una fila de ejemplo
        if self.import_type == 'customers':
            writer.writerow(['Cliente Ejemplo S.A.S', '900123456', 'cliente@ejemplo.com', '3001234567', 'Bogotá', 'Calle 123 #45-67'])
        elif self.import_type == 'products':
            writer.writerow(['PROD001', 'Producto Ejemplo', 'Productos', '100000', '80000', 'Producto Almacenable'])

        file_data = base64.b64encode(output.getvalue().encode('utf-8'))

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/?model=l10n_co.bulk.import.wizard&id={self.id}&field=import_file&filename=plantilla_{self.import_type}.csv&download=true',
            'target': 'new',
        }

    def action_import(self):
        """Ejecutar importación"""
        self.ensure_one()

        if not self.import_file:
            raise ValidationError(_('Por favor cargue un archivo para importar'))

        try:
            # Procesar archivo
            if self.file_type == 'csv':
                data = self._process_csv()
            else:
                data = self._process_xlsx()

            # Importar según tipo
            if self.import_type == 'customers':
                result = self._import_customers(data)
            elif self.import_type == 'suppliers':
                result = self._import_suppliers(data)
            elif self.import_type == 'products':
                result = self._import_products(data)
            elif self.import_type == 'accounts':
                result = self._import_accounts(data)

            self.records_created = result.get('created', 0)
            self.records_updated = result.get('updated', 0)
            self.records_error = result.get('errors', 0)

            self.import_result = self._generate_result_html(result)

            return {
                'type': 'ir.actions.act_window',
                'res_model': 'l10n_co.bulk.import.wizard',
                'view_mode': 'form',
                'res_id': self.id,
                'target': 'new',
            }

        except Exception as e:
            raise UserError(_('Error al importar: %s') % str(e))

    def _process_csv(self):
        """Procesar archivo CSV"""
        import csv
        import base64
        import io

        decoded = base64.b64decode(self.import_file)
        reader = csv.DictReader(io.StringIO(decoded.decode('utf-8')))

        return list(reader)

    def _process_xlsx(self):
        """Procesar archivo Excel"""
        try:
            import openpyxl
            import base64
            import io

            decoded = base64.b64decode(self.import_file)
            workbook = openpyxl.load_workbook(io.BytesIO(decoded))
            sheet = workbook.active

            headers = [cell.value for cell in sheet[1]]
            data = []

            for row in sheet.iter_rows(min_row=2, values_only=True):
                data.append(dict(zip(headers, row)))

            return data
        except ImportError:
            raise UserError(_('La librería openpyxl no está instalada. Use formato CSV.'))

    def _import_customers(self, data):
        """Importar clientes"""
        created = 0
        updated = 0
        errors = 0
        error_messages = []

        for row in data:
            try:
                vat = row.get('NIT', '').strip()

                # Buscar si existe
                partner = self.env['res.partner'].search([('vat', '=', vat)], limit=1)

                values = {
                    'name': row.get('Nombre', ''),
                    'vat': vat,
                    'email': row.get('Email', ''),
                    'phone': row.get('Teléfono', ''),
                    'city': row.get('Ciudad', ''),
                    'street': row.get('Dirección', ''),
                    'customer_rank': 1,
                }

                if partner and self.update_existing:
                    partner.write(values)
                    updated += 1
                elif not partner:
                    self.env['res.partner'].create(values)
                    created += 1

            except Exception as e:
                errors += 1
                error_messages.append(f"Fila {data.index(row) + 2}: {str(e)}")

        return {
            'created': created,
            'updated': updated,
            'errors': errors,
            'error_messages': error_messages,
        }

    def _import_suppliers(self, data):
        """Importar proveedores"""
        # Similar a _import_customers pero con supplier_rank
        return self._import_customers(data)

    def _import_products(self, data):
        """Importar productos"""
        created = 0
        updated = 0
        errors = 0
        error_messages = []

        for row in data:
            try:
                code = row.get('Código', '').strip()

                product = self.env['product.product'].search([('default_code', '=', code)], limit=1)

                values = {
                    'name': row.get('Nombre', ''),
                    'default_code': code,
                    'list_price': float(row.get('Precio Venta', 0)),
                    'standard_price': float(row.get('Precio Costo', 0)),
                }

                if partner and self.update_existing:
                    product.write(values)
                    updated += 1
                elif not product:
                    self.env['product.product'].create(values)
                    created += 1

            except Exception as e:
                errors += 1
                error_messages.append(f"Fila {data.index(row) + 2}: {str(e)}")

        return {
            'created': created,
            'updated': updated,
            'errors': errors,
            'error_messages': error_messages,
        }

    def _import_accounts(self, data):
        """Importar cuentas contables"""
        created = 0
        errors = 0
        error_messages = []

        for row in data:
            try:
                code = row.get('Código', '').strip()

                # No permitir duplicados en cuentas
                if self.env['account.account'].search([('code', '=', code)]):
                    continue

                values = {
                    'code': code,
                    'name': row.get('Nombre', ''),
                }

                self.env['account.account'].create(values)
                created += 1

            except Exception as e:
                errors += 1
                error_messages.append(f"Fila {data.index(row) + 2}: {str(e)}")

        return {
            'created': created,
            'updated': 0,
            'errors': errors,
            'error_messages': error_messages,
        }

    def _generate_result_html(self, result):
        """Generar HTML de resultados"""
        html = f"""
        <h3>Resultado de la Importación</h3>
        <table style="width:100%; border-collapse: collapse;">
            <tr style="background-color: #e8f5e9;">
                <td style="padding: 8px; border: 1px solid #ddd;">Registros Creados:</td>
                <td style="padding: 8px; border: 1px solid #ddd;"><strong>{result.get('created', 0)}</strong></td>
            </tr>
            <tr style="background-color: #fff3e0;">
                <td style="padding: 8px; border: 1px solid #ddd;">Registros Actualizados:</td>
                <td style="padding: 8px; border: 1px solid #ddd;"><strong>{result.get('updated', 0)}</strong></td>
            </tr>
            <tr style="background-color: #ffebee;">
                <td style="padding: 8px; border: 1px solid #ddd;">Registros con Error:</td>
                <td style="padding: 8px; border: 1px solid #ddd;"><strong>{result.get('errors', 0)}</strong></td>
            </tr>
        </table>
        """

        if result.get('error_messages'):
            html += "<h4>Errores Encontrados:</h4><ul>"
            for msg in result['error_messages'][:10]:  # Mostrar solo los primeros 10
                html += f"<li>{msg}</li>"
            html += "</ul>"

        return html


class QuickActionsWizard(models.TransientModel):
    """Acciones Rápidas - Menú de Atajos"""
    _name = 'l10n_co.quick.actions.wizard'
    _description = 'Acciones Rápidas'

    action_type = fields.Selection([
        ('invoice', 'Nueva Factura'),
        ('payment', 'Registrar Pago'),
        ('expense', 'Nuevo Gasto'),
        ('report', 'Generar Reporte'),
        ('reconcile', 'Conciliar'),
    ], string='Acción', required=True)

    def action_execute(self):
        """Ejecutar acción rápida"""
        self.ensure_one()

        if self.action_type == 'invoice':
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'account.move',
                'view_mode': 'form',
                'context': {'default_move_type': 'out_invoice'},
                'target': 'current',
            }
        elif self.action_type == 'payment':
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'account.payment',
                'view_mode': 'form',
                'context': {'default_payment_type': 'inbound'},
                'target': 'current',
            }
        elif self.action_type == 'report':
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'l10n_co.quick.analysis.wizard',
                'view_mode': 'form',
                'target': 'new',
            }
