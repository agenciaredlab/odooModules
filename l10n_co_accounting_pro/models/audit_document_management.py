# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
import json
import hashlib
from datetime import datetime


class AuditTrail(models.Model):
    """Trazabilidad y auditoría completa del sistema"""
    _name = 'l10n_co.audit.trail'
    _description = 'Auditoría y Trazabilidad'
    _order = 'create_date desc'
    _rec_name = 'action_description'

    # Información del evento
    model_name = fields.Char('Modelo', required=True, index=True)
    model_id = fields.Char('ID del Registro', index=True)
    record_name = fields.Char('Nombre del Registro')

    action_type = fields.Selection([
        ('create', 'Creación'),
        ('write', 'Modificación'),
        ('unlink', 'Eliminación'),
        ('read', 'Lectura'),
        ('execute', 'Ejecución de Acción'),
    ], string='Tipo de Acción', required=True, index=True)

    action_description = fields.Char('Descripción', compute='_compute_action_description', store=True)

    # Información del usuario
    user_id = fields.Many2one('res.users', 'Usuario', required=True, default=lambda self: self.env.user, index=True)
    user_name = fields.Char('Nombre Usuario', related='user_id.name', store=True)
    user_login = fields.Char('Login Usuario', related='user_id.login', store=True)

    # Información de la sesión
    session_id = fields.Char('ID de Sesión')
    ip_address = fields.Char('Dirección IP')
    user_agent = fields.Char('Navegador/Cliente')

    # Detalles del cambio
    old_values = fields.Text('Valores Anteriores')
    new_values = fields.Text('Valores Nuevos')
    changed_fields = fields.Text('Campos Modificados')

    # Contexto adicional
    method = fields.Char('Método')
    context = fields.Text('Contexto')

    # Timestamp
    create_date = fields.Datetime('Fecha y Hora', required=True, default=fields.Datetime.now, index=True)

    # Categorización
    category = fields.Selection([
        ('financial', 'Financiero'),
        ('inventory', 'Inventario'),
        ('sales', 'Ventas'),
        ('purchases', 'Compras'),
        ('hr', 'Recursos Humanos'),
        ('configuration', 'Configuración'),
        ('security', 'Seguridad'),
        ('other', 'Otro'),
    ], string='Categoría', compute='_compute_category', store=True, index=True)

    risk_level = fields.Selection([
        ('low', 'Bajo'),
        ('medium', 'Medio'),
        ('high', 'Alto'),
        ('critical', 'Crítico'),
    ], string='Nivel de Riesgo', compute='_compute_risk_level', store=True, index=True)

    # Integridad
    checksum = fields.Char('Checksum', compute='_compute_checksum', store=True)

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, index=True)

    @api.depends('model_name', 'action_type', 'record_name')
    def _compute_action_description(self):
        for record in self:
            action_names = {
                'create': 'Creó',
                'write': 'Modificó',
                'unlink': 'Eliminó',
                'read': 'Consultó',
                'execute': 'Ejecutó',
            }
            action = action_names.get(record.action_type, record.action_type)
            model = record.model_name.replace('.', ' ').title()
            name = record.record_name or f"ID {record.model_id}"
            record.action_description = f"{action} {model}: {name}"

    @api.depends('model_name')
    def _compute_category(self):
        """Categorizar automáticamente según el modelo"""
        category_mapping = {
            'account.': 'financial',
            'l10n_co.puc': 'financial',
            'l10n_co.electronic.invoice': 'financial',
            'l10n_co.fixed.asset': 'financial',
            'stock.': 'inventory',
            'l10n_co.kardex': 'inventory',
            'sale.': 'sales',
            'purchase.': 'purchases',
            'l10n_co.accounts.payable': 'purchases',
            'hr.': 'hr',
            'l10n_co.electronic.payroll': 'hr',
            'res.users': 'security',
            'res.groups': 'security',
            'ir.rule': 'security',
        }

        for record in self:
            record.category = 'other'
            for prefix, cat in category_mapping.items():
                if record.model_name.startswith(prefix):
                    record.category = cat
                    break

    @api.depends('action_type', 'model_name')
    def _compute_risk_level(self):
        """Calcular nivel de riesgo según la acción y modelo"""
        for record in self:
            # Eliminaciones son siempre de alto riesgo
            if record.action_type == 'unlink':
                record.risk_level = 'high'
            # Modelos críticos
            elif any(x in record.model_name for x in ['res.users', 'res.groups', 'ir.config', 'account.move']):
                if record.action_type == 'write':
                    record.risk_level = 'high'
                else:
                    record.risk_level = 'medium'
            # Lecturas son bajo riesgo
            elif record.action_type == 'read':
                record.risk_level = 'low'
            # Creaciones y modificaciones normales
            else:
                record.risk_level = 'medium'

    @api.depends('model_name', 'model_id', 'action_type', 'create_date')
    def _compute_checksum(self):
        """Generar checksum para verificar integridad"""
        for record in self:
            data = f"{record.model_name}|{record.model_id}|{record.action_type}|{record.create_date}"
            record.checksum = hashlib.sha256(data.encode()).hexdigest()[:32]

    @api.model
    def log_action(self, model_name, model_id, action_type, old_vals=None, new_vals=None, context=None):
        """Método helper para registrar acciones"""
        # Obtener información de la sesión
        request = self.env.context.get('request')
        ip_address = request.httprequest.remote_addr if request and hasattr(request, 'httprequest') else None
        user_agent = request.httprequest.headers.get('User-Agent', '') if request and hasattr(request, 'httprequest') else None

        # Obtener nombre del registro
        record_name = None
        try:
            if model_id and self.env[model_name].browse(int(model_id)).exists():
                record = self.env[model_name].browse(int(model_id))
                record_name = record.display_name
        except:
            pass

        # Preparar campos modificados
        changed_fields = []
        if old_vals and new_vals:
            for field in new_vals.keys():
                if field in old_vals and old_vals[field] != new_vals[field]:
                    changed_fields.append(field)

        values = {
            'model_name': model_name,
            'model_id': str(model_id) if model_id else None,
            'record_name': record_name,
            'action_type': action_type,
            'old_values': json.dumps(old_vals) if old_vals else None,
            'new_values': json.dumps(new_vals) if new_vals else None,
            'changed_fields': ', '.join(changed_fields) if changed_fields else None,
            'ip_address': ip_address,
            'user_agent': user_agent,
            'context': json.dumps(context) if context else None,
        }

        return self.create(values)

    def action_view_details(self):
        """Ver detalles completos de la auditoría"""
        self.ensure_one()
        return {
            'name': 'Detalles de Auditoría',
            'type': 'ir.actions.act_window',
            'res_model': 'l10n_co.audit.trail',
            'view_mode': 'form',
            'res_id': self.id,
            'target': 'new',
        }


class AuditReport(models.TransientModel):
    """Reportes de auditoría"""
    _name = 'l10n_co.audit.report'
    _description = 'Reporte de Auditoría'

    name = fields.Char('Nombre del Reporte', required=True, default='Reporte de Auditoría')

    date_from = fields.Datetime('Desde', required=True, default=lambda self: fields.Datetime.now().replace(day=1))
    date_to = fields.Datetime('Hasta', required=True, default=fields.Datetime.now)

    user_ids = fields.Many2many('res.users', string='Usuarios')
    category = fields.Selection([
        ('financial', 'Financiero'),
        ('inventory', 'Inventario'),
        ('sales', 'Ventas'),
        ('purchases', 'Compras'),
        ('hr', 'Recursos Humanos'),
        ('configuration', 'Configuración'),
        ('security', 'Seguridad'),
        ('other', 'Otro'),
    ], string='Categoría')

    action_type = fields.Selection([
        ('create', 'Creación'),
        ('write', 'Modificación'),
        ('unlink', 'Eliminación'),
        ('read', 'Lectura'),
        ('execute', 'Ejecución de Acción'),
    ], string='Tipo de Acción')

    risk_level = fields.Selection([
        ('low', 'Bajo'),
        ('medium', 'Medio'),
        ('high', 'Alto'),
        ('critical', 'Crítico'),
    ], string='Nivel de Riesgo')

    model_name = fields.Char('Modelo')

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company)

    def action_generate_report(self):
        """Generar reporte de auditoría"""
        self.ensure_one()

        domain = [
            ('create_date', '>=', self.date_from),
            ('create_date', '<=', self.date_to),
        ]

        if self.user_ids:
            domain.append(('user_id', 'in', self.user_ids.ids))
        if self.category:
            domain.append(('category', '=', self.category))
        if self.action_type:
            domain.append(('action_type', '=', self.action_type))
        if self.risk_level:
            domain.append(('risk_level', '=', self.risk_level))
        if self.model_name:
            domain.append(('model_name', 'ilike', self.model_name))
        if self.company_id:
            domain.append(('company_id', '=', self.company_id.id))

        return {
            'name': 'Resultados de Auditoría',
            'type': 'ir.actions.act_window',
            'res_model': 'l10n_co.audit.trail',
            'view_mode': 'tree,form',
            'domain': domain,
            'context': {'search_default_group_by_user': 1, 'search_default_group_by_category': 1},
        }


class DocumentManagement(models.Model):
    """Gestión documental para contabilidad colombiana"""
    _name = 'l10n_co.document.management'
    _description = 'Gestión Documental'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'

    name = fields.Char('Nombre del Documento', required=True, tracking=True)
    code = fields.Char('Código', copy=False, index=True)

    document_type = fields.Selection([
        ('invoice', 'Factura'),
        ('receipt', 'Recibo'),
        ('contract', 'Contrato'),
        ('report', 'Reporte'),
        ('certificate', 'Certificado'),
        ('legal', 'Legal'),
        ('tax', 'Tributario'),
        ('hr', 'Recursos Humanos'),
        ('other', 'Otro'),
    ], string='Tipo de Documento', required=True, index=True, tracking=True)

    category_id = fields.Many2one('l10n_co.document.category', 'Categoría', tracking=True)

    # Archivo
    file = fields.Binary('Archivo', required=True, attachment=True)
    filename = fields.Char('Nombre de Archivo')
    file_size = fields.Integer('Tamaño', compute='_compute_file_size')
    file_type = fields.Char('Tipo de Archivo', compute='_compute_file_type')

    # Metadatos
    document_date = fields.Date('Fecha del Documento', required=True, default=fields.Date.today, tracking=True)
    partner_id = fields.Many2one('res.partner', 'Contacto', tracking=True)

    # Relaciones con otros modelos
    invoice_id = fields.Many2one('account.move', 'Factura Relacionada')
    payable_id = fields.Many2one('l10n_co.accounts.payable', 'Cuenta por Pagar Relacionada')
    asset_id = fields.Many2one('l10n_co.fixed.asset', 'Activo Relacionado')

    # Control de versiones
    version = fields.Integer('Versión', default=1, readonly=True)
    parent_document_id = fields.Many2one('l10n_co.document.management', 'Documento Padre')
    child_ids = fields.One2many('l10n_co.document.management', 'parent_document_id', 'Versiones')
    is_latest_version = fields.Boolean('Es Última Versión', default=True, compute='_compute_is_latest', store=True)

    # Estado y aprobación
    state = fields.Selection([
        ('draft', 'Borrador'),
        ('pending', 'Pendiente Aprobación'),
        ('approved', 'Aprobado'),
        ('rejected', 'Rechazado'),
        ('archived', 'Archivado'),
    ], string='Estado', default='draft', required=True, tracking=True)

    approved_by_id = fields.Many2one('res.users', 'Aprobado Por', readonly=True)
    approval_date = fields.Datetime('Fecha de Aprobación', readonly=True)

    # Retención y acceso
    retention_period = fields.Selection([
        ('1year', '1 Año'),
        ('2years', '2 Años'),
        ('5years', '5 Años'),
        ('10years', '10 Años'),
        ('permanent', 'Permanente'),
    ], string='Período de Retención', default='5years')

    expiry_date = fields.Date('Fecha de Expiración')

    access_level = fields.Selection([
        ('public', 'Público'),
        ('internal', 'Interno'),
        ('confidential', 'Confidencial'),
        ('restricted', 'Restringido'),
    ], string='Nivel de Acceso', default='internal', required=True, tracking=True)

    # Firma digital
    is_signed = fields.Boolean('Firmado Digitalmente', default=False)
    signature = fields.Text('Firma Digital')
    signer_id = fields.Many2one('res.users', 'Firmado Por')
    signature_date = fields.Datetime('Fecha de Firma')

    # Búsqueda y tags
    tag_ids = fields.Many2many('l10n_co.document.tag', string='Etiquetas')
    description = fields.Text('Descripción')
    keywords = fields.Char('Palabras Clave')

    # Control
    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)
    user_id = fields.Many2one('res.users', 'Creado Por', default=lambda self: self.env.user, readonly=True)

    notes = fields.Text('Notas')

    @api.model
    def create(self, vals):
        if not vals.get('code'):
            vals['code'] = self.env['ir.sequence'].next_by_code('l10n_co.document.management') or 'DOC'
        return super().create(vals)

    @api.depends('file')
    def _compute_file_size(self):
        for doc in self:
            if doc.file:
                # Aproximación del tamaño en bytes (base64 aumenta ~33%)
                doc.file_size = len(doc.file) * 3 // 4
            else:
                doc.file_size = 0

    @api.depends('filename')
    def _compute_file_type(self):
        for doc in self:
            if doc.filename:
                doc.file_type = doc.filename.split('.')[-1].upper() if '.' in doc.filename else 'Unknown'
            else:
                doc.file_type = 'Unknown'

    @api.depends('parent_document_id', 'child_ids')
    def _compute_is_latest(self):
        for doc in self:
            # Si tiene versiones hijas, no es la última versión
            doc.is_latest_version = not bool(doc.child_ids)

    def action_create_new_version(self):
        """Crear nueva versión del documento"""
        self.ensure_one()

        # Marcar actual como no-última-versión
        self.is_latest_version = False

        # Crear nueva versión
        new_version = self.copy({
            'version': self.version + 1,
            'parent_document_id': self.parent_document_id.id if self.parent_document_id else self.id,
            'is_latest_version': True,
            'state': 'draft',
        })

        return {
            'name': 'Nueva Versión',
            'type': 'ir.actions.act_window',
            'res_model': 'l10n_co.document.management',
            'view_mode': 'form',
            'res_id': new_version.id,
            'target': 'current',
        }

    def action_submit_approval(self):
        """Enviar para aprobación"""
        self.write({'state': 'pending'})
        return True

    def action_approve(self):
        """Aprobar documento"""
        self.write({
            'state': 'approved',
            'approved_by_id': self.env.user.id,
            'approval_date': fields.Datetime.now(),
        })
        return True

    def action_reject(self):
        """Rechazar documento"""
        self.write({'state': 'rejected'})
        return True

    def action_sign_document(self):
        """Firmar documento digitalmente"""
        self.ensure_one()

        # Generar firma simple (en producción usar PKI real)
        data = f"{self.id}|{self.name}|{self.env.user.id}|{fields.Datetime.now()}"
        signature = hashlib.sha256(data.encode()).hexdigest()

        self.write({
            'is_signed': True,
            'signature': signature,
            'signer_id': self.env.user.id,
            'signature_date': fields.Datetime.now(),
        })
        return True

    def action_archive_document(self):
        """Archivar documento"""
        self.write({'state': 'archived'})
        return True


class DocumentCategory(models.Model):
    """Categorías de documentos"""
    _name = 'l10n_co.document.category'
    _description = 'Categoría de Documento'
    _order = 'name'

    name = fields.Char('Nombre', required=True)
    code = fields.Char('Código', required=True)
    parent_id = fields.Many2one('l10n_co.document.category', 'Categoría Padre')
    child_ids = fields.One2many('l10n_co.document.category', 'parent_id', 'Subcategorías')

    retention_period = fields.Selection([
        ('1year', '1 Año'),
        ('2years', '2 Años'),
        ('5years', '5 Años'),
        ('10years', '10 Años'),
        ('permanent', 'Permanente'),
    ], string='Período de Retención por Defecto', default='5years')

    description = fields.Text('Descripción')
    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company)

    _sql_constraints = [
        ('code_unique', 'unique(code, company_id)', 'El código de la categoría debe ser único por compañía!')
    ]


class DocumentTag(models.Model):
    """Etiquetas para documentos"""
    _name = 'l10n_co.document.tag'
    _description = 'Etiqueta de Documento'
    _order = 'name'

    name = fields.Char('Nombre', required=True)
    color = fields.Integer('Color')
    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company)


class DocumentWorkflow(models.Model):
    """Flujos de trabajo para documentos"""
    _name = 'l10n_co.document.workflow'
    _description = 'Flujo de Trabajo de Documentos'
    _order = 'sequence'

    name = fields.Char('Nombre', required=True)
    sequence = fields.Integer('Secuencia', default=10)
    document_type = fields.Selection([
        ('invoice', 'Factura'),
        ('receipt', 'Recibo'),
        ('contract', 'Contrato'),
        ('report', 'Reporte'),
        ('certificate', 'Certificado'),
        ('legal', 'Legal'),
        ('tax', 'Tributario'),
        ('hr', 'Recursos Humanos'),
        ('other', 'Otro'),
    ], string='Tipo de Documento', required=True)

    step_ids = fields.One2many('l10n_co.document.workflow.step', 'workflow_id', 'Pasos')

    active = fields.Boolean('Activo', default=True)
    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company)


class DocumentWorkflowStep(models.Model):
    """Pasos del flujo de trabajo"""
    _name = 'l10n_co.document.workflow.step'
    _description = 'Paso del Flujo de Trabajo'
    _order = 'sequence'

    workflow_id = fields.Many2one('l10n_co.document.workflow', 'Flujo de Trabajo', required=True, ondelete='cascade')
    sequence = fields.Integer('Secuencia', default=10)
    name = fields.Char('Nombre', required=True)

    approver_id = fields.Many2one('res.users', 'Aprobador')
    approver_group_id = fields.Many2one('res.groups', 'Grupo Aprobador')

    is_mandatory = fields.Boolean('Es Obligatorio', default=True)
    company_id = fields.Many2one('res.company', related='workflow_id.company_id', store=True)
