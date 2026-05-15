# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
import logging

_logger = logging.getLogger(__name__)


class JudicialCollection(models.Model):
    """Gestión de Cobro Jurídico"""
    _name = 'l10n_co.judicial.collection'
    _description = 'Cobro Jurídico'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_submitted desc'

    name = fields.Char('Número de Caso', required=True, copy=False, default='Nuevo', tracking=True)
    
    partner_id = fields.Many2one('res.partner', 'Deudor', required=True, tracking=True)
    invoice_ids = fields.Many2many('account.move', string='Facturas en Cobro')
    
    state = fields.Selection([
        ('draft', 'Borrador'),
        ('submitted', 'Radicado'),
        ('in_process', 'En Proceso'),
        ('negotiation', 'En Negociación'),
        ('payment_plan', 'Plan de Pagos'),
        ('recovered', 'Recuperado'),
        ('lost', 'Pérdida'),
        ('cancelled', 'Cancelado'),
    ], string='Estado', default='draft', required=True, tracking=True)
    
    # Fechas
    date_submitted = fields.Date('Fecha Radicación', tracking=True)
    due_date = fields.Date('Fecha Vencimiento Original')
    expected_resolution_date = fields.Date('Fecha Estimada Resolución')
    resolution_date = fields.Date('Fecha Resolución Real')
    
    # Montos
    total_debt = fields.Monetary('Total Deuda', currency_field='currency_id', 
                                   compute='_compute_amounts', store=True)
    legal_costs = fields.Monetary('Costos Legales', currency_field='currency_id', default=0.0)
    recovered_amount = fields.Monetary('Monto Recuperado', currency_field='currency_id', default=0.0)
    loss_amount = fields.Monetary('Monto Pérdida', currency_field='currency_id', 
                                    compute='_compute_amounts', store=True)
    
    # Información legal
    law_firm_id = fields.Many2one('res.partner', 'Firma de Abogados',
                                    domain=[('is_company', '=', True)])
    lawyer_id = fields.Many2one('res.partner', 'Abogado Asignado')
    case_number = fields.Char('Número de Proceso Judicial')
    court = fields.Char('Juzgado/Tribunal')
    
    # Plan de pagos
    payment_plan_ids = fields.One2many('l10n_co.judicial.payment.plan', 'judicial_id', 
                                        'Plan de Pagos')
    
    # Documentos
    demand_letter = fields.Binary('Carta de Demanda')
    judgment = fields.Binary('Sentencia')
    
    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, 
                                   required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)
    
    notes = fields.Text('Observaciones')
    
    @api.model
    def create(self, vals):
        if vals.get('name', 'Nuevo') == 'Nuevo':
            vals['name'] = self.env['ir.sequence'].next_by_code('l10n_co.judicial.collection') or 'JUD'
        return super().create(vals)
    
    @api.depends('invoice_ids', 'recovered_amount')
    def _compute_amounts(self):
        for record in self:
            record.total_debt = sum(record.invoice_ids.mapped('amount_residual'))
            record.loss_amount = record.total_debt - record.recovered_amount
    
    def action_submit(self):
        """Radicar caso jurídico"""
        self.write({
            'state': 'submitted',
            'date_submitted': fields.Date.today(),
        })
        return True
    
    def action_start_negotiation(self):
        """Iniciar negociación"""
        self.write({'state': 'negotiation'})
        return True
    
    def action_create_payment_plan(self):
        """Crear plan de pagos"""
        self.write({'state': 'payment_plan'})
        return True
    
    def action_mark_recovered(self):
        """Marcar como recuperado"""
        if self.recovered_amount <= 0:
            raise ValidationError(_('Debe registrar el monto recuperado.'))
        
        self.write({
            'state': 'recovered',
            'resolution_date': fields.Date.today(),
        })
        return True
    
    def action_mark_lost(self):
        """Marcar como pérdida"""
        self.write({
            'state': 'lost',
            'resolution_date': fields.Date.today(),
        })
        
        # Crear asiento de castigo de cartera
        self._create_writeoff_entry()
        return True
    
    def _create_writeoff_entry(self):
        """Crear asiento contable de castigo de cartera"""
        # Aquí iría la lógica para crear el asiento contable
        pass


class JudicialPaymentPlan(models.Model):
    """Plan de Pagos de Cobro Jurídico"""
    _name = 'l10n_co.judicial.payment.plan'
    _description = 'Plan de Pagos Jurídico'
    _order = 'due_date'
    
    judicial_id = fields.Many2one('l10n_co.judicial.collection', 'Caso Jurídico', 
                                    required=True, ondelete='cascade')
    
    installment_number = fields.Integer('Cuota #', required=True)
    due_date = fields.Date('Fecha Vencimiento', required=True)
    amount = fields.Monetary('Monto', required=True, currency_field='currency_id')
    paid_amount = fields.Monetary('Monto Pagado', currency_field='currency_id', default=0.0)
    
    state = fields.Selection([
        ('pending', 'Pendiente'),
        ('partial', 'Parcial'),
        ('paid', 'Pagado'),
        ('overdue', 'Vencido'),
    ], string='Estado', default='pending', compute='_compute_state', store=True)
    
    payment_id = fields.Many2one('account.payment', 'Pago Registrado')
    
    company_id = fields.Many2one('res.company', related='judicial_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)
    
    @api.depends('paid_amount', 'amount', 'due_date')
    def _compute_state(self):
        today = fields.Date.today()
        for record in self:
            if record.paid_amount >= record.amount:
                record.state = 'paid'
            elif record.paid_amount > 0:
                record.state = 'partial'
            elif today > record.due_date:
                record.state = 'overdue'
            else:
                record.state = 'pending'


class AdvancedBilling(models.Model):
    """Facturación Anticipada y Programada"""
    _name = 'l10n_co.advanced.billing'
    _description = 'Facturación Anticipada'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'scheduled_date desc'
    
    name = fields.Char('Referencia', required=True, copy=False, default='Nuevo', tracking=True)
    
    partner_id = fields.Many2one('res.partner', 'Cliente', required=True, tracking=True)
    scheduled_date = fields.Date('Fecha Programada', required=True, tracking=True)
    
    billing_type = fields.Selection([
        ('advance', 'Anticipo'),
        ('milestone', 'Por Hito'),
        ('progressive', 'Facturación Progresiva'),
        ('retention', 'Factura con Retención de Garantía'),
    ], string='Tipo de Facturación', required=True, default='advance')
    
    state = fields.Selection([
        ('draft', 'Borrador'),
        ('scheduled', 'Programada'),
        ('generated', 'Generada'),
        ('cancelled', 'Cancelada'),
    ], string='Estado', default='draft', tracking=True)
    
    # Proyecto relacionado
    project_id = fields.Many2one('l10n_co.accounting.project', 'Proyecto')
    
    # Configuración de facturación
    percentage = fields.Float('Porcentaje a Facturar', default=100.0)
    total_amount = fields.Monetary('Monto Total Proyecto', currency_field='currency_id')
    amount_to_bill = fields.Monetary('Monto a Facturar', currency_field='currency_id',
                                       compute='_compute_amount_to_bill', store=True)
    
    # Líneas de productos/servicios
    line_ids = fields.One2many('l10n_co.advanced.billing.line', 'billing_id', 'Líneas')
    
    # Factura generada
    invoice_id = fields.Many2one('account.move', 'Factura Generada', readonly=True)
    
    # Hitos (para facturación por hitos)
    milestone_ids = fields.One2many('l10n_co.billing.milestone', 'billing_id', 'Hitos')
    
    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)
    
    notes = fields.Text('Notas')
    
    @api.model
    def create(self, vals):
        if vals.get('name', 'Nuevo') == 'Nuevo':
            vals['name'] = self.env['ir.sequence'].next_by_code('l10n_co.advanced.billing') or 'ADVB'
        return super().create(vals)
    
    @api.depends('total_amount', 'percentage')
    def _compute_amount_to_bill(self):
        for record in self:
            record.amount_to_bill = record.total_amount * (record.percentage / 100)
    
    def action_schedule(self):
        """Programar facturación"""
        self.write({'state': 'scheduled'})
        return True
    
    def action_generate_invoice(self):
        """Generar factura"""
        self.ensure_one()
        
        if self.state != 'scheduled':
            raise ValidationError(_('La facturación debe estar programada.'))
        
        # Crear factura
        invoice_vals = {
            'move_type': 'out_invoice',
            'partner_id': self.partner_id.id,
            'invoice_date': fields.Date.today(),
            'invoice_origin': self.name,
            'invoice_line_ids': [],
        }
        
        # Agregar líneas
        for line in self.line_ids:
            invoice_vals['invoice_line_ids'].append((0, 0, {
                'product_id': line.product_id.id,
                'name': line.description,
                'quantity': line.quantity,
                'price_unit': line.price_unit,
            }))
        
        invoice = self.env['account.move'].create(invoice_vals)
        
        self.write({
            'state': 'generated',
            'invoice_id': invoice.id,
        })
        
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'view_mode': 'form',
            'res_id': invoice.id,
        }
    
    @api.model
    def _cron_generate_scheduled_invoices(self):
        """CRON para generar facturas programadas"""
        today = fields.Date.today()
        
        scheduled_billings = self.search([
            ('state', '=', 'scheduled'),
            ('scheduled_date', '<=', today),
        ])
        
        for billing in scheduled_billings:
            billing.action_generate_invoice()
        
        return True


class AdvancedBillingLine(models.Model):
    """Líneas de facturación anticipada"""
    _name = 'l10n_co.advanced.billing.line'
    _description = 'Línea de Facturación Anticipada'
    
    billing_id = fields.Many2one('l10n_co.advanced.billing', 'Facturación', 
                                   required=True, ondelete='cascade')
    
    product_id = fields.Many2one('product.product', 'Producto/Servicio', required=True)
    description = fields.Text('Descripción')
    quantity = fields.Float('Cantidad', default=1.0)
    price_unit = fields.Monetary('Precio Unitario', currency_field='currency_id')
    subtotal = fields.Monetary('Subtotal', currency_field='currency_id',
                                 compute='_compute_subtotal', store=True)
    
    company_id = fields.Many2one('res.company', related='billing_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)
    
    @api.depends('quantity', 'price_unit')
    def _compute_subtotal(self):
        for line in self:
            line.subtotal = line.quantity * line.price_unit


class BillingMilestone(models.Model):
    """Hitos de Facturación"""
    _name = 'l10n_co.billing.milestone'
    _description = 'Hito de Facturación'
    _order = 'due_date'
    
    billing_id = fields.Many2one('l10n_co.advanced.billing', 'Facturación', 
                                   required=True, ondelete='cascade')
    
    name = fields.Char('Nombre del Hito', required=True)
    description = fields.Text('Descripción')
    due_date = fields.Date('Fecha Prevista', required=True)
    percentage = fields.Float('Porcentaje', required=True)
    amount = fields.Monetary('Monto', currency_field='currency_id', required=True)
    
    state = fields.Selection([
        ('pending', 'Pendiente'),
        ('completed', 'Completado'),
        ('invoiced', 'Facturado'),
    ], string='Estado', default='pending')
    
    completion_date = fields.Date('Fecha Completado')
    invoice_id = fields.Many2one('account.move', 'Factura Generada')
    
    company_id = fields.Many2one('res.company', related='billing_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)
    
    def action_complete(self):
        """Marcar hito como completado"""
        self.write({
            'state': 'completed',
            'completion_date': fields.Date.today(),
        })
        return True


class InsuranceManagement(models.Model):
    """Gestión de Seguros Empresariales"""
    _name = 'l10n_co.insurance.management'
    _description = 'Gestión de Seguros'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'expiration_date'
    
    name = fields.Char('Número de Póliza', required=True, tracking=True)
    
    insurance_type = fields.Selection([
        ('fire', 'Incendio y Terremoto'),
        ('liability', 'Responsabilidad Civil'),
        ('vehicle', 'Vehículos'),
        ('equipment', 'Equipo y Maquinaria'),
        ('life', 'Vida Grupo'),
        ('health', 'Salud'),
        ('professional', 'Responsabilidad Profesional'),
        ('cyber', 'Ciberseguridad'),
        ('cargo', 'Transporte de Mercancías'),
        ('other', 'Otro'),
    ], string='Tipo de Seguro', required=True, tracking=True)
    
    state = fields.Selection([
        ('draft', 'Borrador'),
        ('active', 'Vigente'),
        ('expired', 'Vencida'),
        ('cancelled', 'Cancelada'),
        ('claim', 'En Reclamación'),
    ], string='Estado', default='draft', tracking=True)
    
    # Aseguradora
    insurance_company_id = fields.Many2one('res.partner', 'Aseguradora', required=True,
                                            domain=[('is_company', '=', True)])
    broker_id = fields.Many2one('res.partner', 'Corredor de Seguros')
    
    # Fechas
    start_date = fields.Date('Fecha Inicio', required=True, tracking=True)
    expiration_date = fields.Date('Fecha Vencimiento', required=True, tracking=True)
    days_to_expire = fields.Integer('Días para Vencer', compute='_compute_days_to_expire')
    
    # Cobertura
    coverage_amount = fields.Monetary('Valor Asegurado', currency_field='currency_id', required=True)
    deductible = fields.Monetary('Deducible', currency_field='currency_id')
    premium_amount = fields.Monetary('Prima Anual', currency_field='currency_id', required=True)
    payment_frequency = fields.Selection([
        ('monthly', 'Mensual'),
        ('quarterly', 'Trimestral'),
        ('semiannual', 'Semestral'),
        ('annual', 'Anual'),
    ], string='Frecuencia de Pago', default='annual')
    
    # Activos asegurados
    asset_ids = fields.Many2many('l10n_co.fixed.asset', string='Activos Asegurados')
    
    # Reclamaciones
    claim_ids = fields.One2many('l10n_co.insurance.claim', 'insurance_id', 'Reclamaciones')
    claim_count = fields.Integer('Número de Reclamaciones', compute='_compute_claim_count')
    
    # Documentos
    policy_document = fields.Binary('Póliza')
    certificate = fields.Binary('Certificado')
    
    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)
    
    notes = fields.Text('Observaciones')
    
    @api.depends('expiration_date')
    def _compute_days_to_expire(self):
        today = fields.Date.today()
        for record in self:
            if record.expiration_date:
                delta = record.expiration_date - today
                record.days_to_expire = delta.days
            else:
                record.days_to_expire = 0
    
    @api.depends('claim_ids')
    def _compute_claim_count(self):
        for record in self:
            record.claim_count = len(record.claim_ids)
    
    def action_renew(self):
        """Renovar póliza"""
        # Crear nueva póliza con datos de la actual
        new_vals = {
            'insurance_type': self.insurance_type,
            'insurance_company_id': self.insurance_company_id.id,
            'broker_id': self.broker_id.id,
            'start_date': self.expiration_date + timedelta(days=1),
            'expiration_date': self.expiration_date + relativedelta(years=1),
            'coverage_amount': self.coverage_amount,
            'deductible': self.deductible,
            'premium_amount': self.premium_amount,
            'payment_frequency': self.payment_frequency,
        }
        
        new_insurance = self.create(new_vals)
        
        # Marcar la actual como vencida
        self.write({'state': 'expired'})
        
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'l10n_co.insurance.management',
            'view_mode': 'form',
            'res_id': new_insurance.id,
        }
    
    @api.model
    def _cron_check_expiring_policies(self):
        """CRON para alertar pólizas por vencer"""
        today = fields.Date.today()
        expiration_date = today + timedelta(days=30)
        
        expiring_policies = self.search([
            ('state', '=', 'active'),
            ('expiration_date', '<=', expiration_date),
        ])
        
        # Crear alertas
        for policy in expiring_policies:
            self.env['l10n_co.alert.notification'].create({
                'alert_type': 'insurance_expiration',
                'title': f'Póliza {policy.name} por vencer',
                'description': f'La póliza vence el {policy.expiration_date}',
                'priority': 'high',
                'related_model': 'l10n_co.insurance.management',
                'related_id': policy.id,
            })
        
        return True


class InsuranceClaim(models.Model):
    """Reclamaciones de Seguros"""
    _name = 'l10n_co.insurance.claim'
    _description = 'Reclamación de Seguro'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'claim_date desc'
    
    name = fields.Char('Número de Reclamación', required=True, copy=False, default='Nuevo')
    
    insurance_id = fields.Many2one('l10n_co.insurance.management', 'Póliza', required=True)
    
    state = fields.Selection([
        ('draft', 'Borrador'),
        ('submitted', 'Presentada'),
        ('under_review', 'En Revisión'),
        ('approved', 'Aprobada'),
        ('rejected', 'Rechazada'),
        ('paid', 'Pagada'),
    ], string='Estado', default='draft', tracking=True)
    
    claim_date = fields.Date('Fecha Siniestro', required=True)
    submission_date = fields.Date('Fecha Presentación')
    resolution_date = fields.Date('Fecha Resolución')
    
    claim_type = fields.Char('Tipo de Siniestro')
    description = fields.Text('Descripción del Siniestro', required=True)
    
    # Montos
    claimed_amount = fields.Monetary('Monto Reclamado', currency_field='currency_id', required=True)
    approved_amount = fields.Monetary('Monto Aprobado', currency_field='currency_id')
    paid_amount = fields.Monetary('Monto Pagado', currency_field='currency_id')
    
    # Documentos
    police_report = fields.Binary('Reporte Policial')
    photos = fields.Binary('Fotografías')
    invoices = fields.Binary('Facturas de Daños')
    
    company_id = fields.Many2one('res.company', related='insurance_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)
    
    notes = fields.Text('Observaciones')
    
    @api.model
    def create(self, vals):
        if vals.get('name', 'Nuevo') == 'Nuevo':
            vals['name'] = self.env['ir.sequence'].next_by_code('l10n_co.insurance.claim') or 'CLM'
        return super().create(vals)
    
    def action_submit(self):
        """Presentar reclamación"""
        self.write({
            'state': 'submitted',
            'submission_date': fields.Date.today(),
        })
        return True


class ABCAnalysis(models.Model):
    """Análisis ABC de Clientes y Productos"""
    _name = 'l10n_co.abc.analysis'
    _description = 'Análisis ABC'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc'
    
    name = fields.Char('Nombre del Análisis', required=True)
    date = fields.Date('Fecha', required=True, default=fields.Date.today)
    date_from = fields.Date('Desde', required=True)
    date_to = fields.Date('Hasta', required=True)
    
    analysis_type = fields.Selection([
        ('customer', 'Clientes'),
        ('product', 'Productos'),
        ('supplier', 'Proveedores'),
    ], string='Tipo de Análisis', required=True, default='customer')
    
    state = fields.Selection([
        ('draft', 'Borrador'),
        ('calculated', 'Calculado'),
    ], string='Estado', default='draft')
    
    # Criterios ABC
    criterion = fields.Selection([
        ('revenue', 'Ingresos'),
        ('quantity', 'Cantidad'),
        ('profit', 'Utilidad'),
    ], string='Criterio', required=True, default='revenue')
    
    # Porcentajes ABC
    class_a_percentage = fields.Float('Clase A (%)', default=80.0, 
                                       help='% del valor total para clase A')
    class_b_percentage = fields.Float('Clase B (%)', default=15.0,
                                       help='% del valor total para clase B')
    class_c_percentage = fields.Float('Clase C (%)', default=5.0,
                                       help='% del valor total para clase C')
    
    # Resultados
    line_ids = fields.One2many('l10n_co.abc.analysis.line', 'analysis_id', 'Resultados')
    
    # Estadísticas
    total_value = fields.Monetary('Valor Total', currency_field='currency_id',
                                    compute='_compute_statistics', store=True)
    class_a_count = fields.Integer('Cantidad Clase A', compute='_compute_statistics', store=True)
    class_b_count = fields.Integer('Cantidad Clase B', compute='_compute_statistics', store=True)
    class_c_count = fields.Integer('Cantidad Clase C', compute='_compute_statistics', store=True)
    
    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)
    
    @api.depends('line_ids.abc_class', 'line_ids.value')
    def _compute_statistics(self):
        for record in self:
            record.total_value = sum(record.line_ids.mapped('value'))
            record.class_a_count = len(record.line_ids.filtered(lambda l: l.abc_class == 'A'))
            record.class_b_count = len(record.line_ids.filtered(lambda l: l.abc_class == 'B'))
            record.class_c_count = len(record.line_ids.filtered(lambda l: l.abc_class == 'C'))
    
    def action_calculate(self):
        """Calcular análisis ABC"""
        self.ensure_one()
        
        # Limpiar líneas existentes
        self.line_ids.unlink()
        
        if self.analysis_type == 'customer':
            self._calculate_customer_abc()
        elif self.analysis_type == 'product':
            self._calculate_product_abc()
        
        # Calcular clasificación ABC
        self._classify_abc()
        
        self.state = 'calculated'
        return True
    
    def _calculate_customer_abc(self):
        """Calcular ABC de clientes"""
        # Obtener facturas del período
        invoices = self.env['account.move'].search([
            ('move_type', '=', 'out_invoice'),
            ('state', '=', 'posted'),
            ('invoice_date', '>=', self.date_from),
            ('invoice_date', '<=', self.date_to),
        ])
        
        # Agrupar por cliente
        customers = {}
        for invoice in invoices:
            partner = invoice.partner_id
            if partner.id not in customers:
                customers[partner.id] = {
                    'partner': partner,
                    'revenue': 0.0,
                    'quantity': 0,
                }
            customers[partner.id]['revenue'] += invoice.amount_total
            customers[partner.id]['quantity'] += 1
        
        # Crear líneas
        for customer_data in customers.values():
            value = customer_data['revenue'] if self.criterion == 'revenue' else customer_data['quantity']
            
            self.env['l10n_co.abc.analysis.line'].create({
                'analysis_id': self.id,
                'partner_id': customer_data['partner'].id,
                'value': value,
                'quantity': customer_data['quantity'],
            })
    
    def _calculate_product_abc(self):
        """Calcular ABC de productos"""
        # Obtener líneas de facturas del período
        invoice_lines = self.env['account.move.line'].search([
            ('parent_state', '=', 'posted'),
            ('move_id.move_type', '=', 'out_invoice'),
            ('move_id.invoice_date', '>=', self.date_from),
            ('move_id.invoice_date', '<=', self.date_to),
            ('product_id', '!=', False),
        ])
        
        # Agrupar por producto
        products = {}
        for line in invoice_lines:
            product = line.product_id
            if product.id not in products:
                products[product.id] = {
                    'product': product,
                    'revenue': 0.0,
                    'quantity': 0.0,
                    'profit': 0.0,
                }
            products[product.id]['revenue'] += line.price_subtotal
            products[product.id]['quantity'] += line.quantity
            products[product.id]['profit'] += (line.price_subtotal - (line.quantity * product.standard_price))
        
        # Crear líneas
        for product_data in products.values():
            if self.criterion == 'revenue':
                value = product_data['revenue']
            elif self.criterion == 'quantity':
                value = product_data['quantity']
            else:  # profit
                value = product_data['profit']
            
            self.env['l10n_co.abc.analysis.line'].create({
                'analysis_id': self.id,
                'product_id': product_data['product'].id,
                'value': value,
                'quantity': product_data['quantity'],
            })
    
    def _classify_abc(self):
        """Clasificar elementos en A, B, C"""
        # Ordenar líneas por valor descendente
        sorted_lines = self.line_ids.sorted('value', reverse=True)
        
        total_value = sum(sorted_lines.mapped('value'))
        accumulated = 0.0
        
        for line in sorted_lines:
            accumulated += line.value
            percentage = (accumulated / total_value * 100) if total_value > 0 else 0
            
            if percentage <= self.class_a_percentage:
                line.abc_class = 'A'
            elif percentage <= (self.class_a_percentage + self.class_b_percentage):
                line.abc_class = 'B'
            else:
                line.abc_class = 'C'


class ABCAnalysisLine(models.Model):
    """Líneas de Análisis ABC"""
    _name = 'l10n_co.abc.analysis.line'
    _description = 'Línea de Análisis ABC'
    _order = 'value desc'
    
    analysis_id = fields.Many2one('l10n_co.abc.analysis', 'Análisis', required=True, ondelete='cascade')
    
    partner_id = fields.Many2one('res.partner', 'Cliente/Proveedor')
    product_id = fields.Many2one('product.product', 'Producto')
    
    value = fields.Monetary('Valor', required=True, currency_field='currency_id')
    quantity = fields.Float('Cantidad')
    
    abc_class = fields.Selection([
        ('A', 'Clase A'),
        ('B', 'Clase B'),
        ('C', 'Clase C'),
    ], string='Clasificación ABC')
    
    percentage = fields.Float('% del Total', compute='_compute_percentage')
    cumulative_percentage = fields.Float('% Acumulado', compute='_compute_cumulative_percentage')
    
    company_id = fields.Many2one('res.company', related='analysis_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)
    
    @api.depends('value', 'analysis_id.total_value')
    def _compute_percentage(self):
        for line in self:
            if line.analysis_id.total_value > 0:
                line.percentage = (line.value / line.analysis_id.total_value) * 100
            else:
                line.percentage = 0.0
    
    @api.depends('value', 'analysis_id.line_ids.value')
    def _compute_cumulative_percentage(self):
        for line in self:
            sorted_lines = line.analysis_id.line_ids.sorted('value', reverse=True)
            total = line.analysis_id.total_value
            accumulated = 0.0
            
            for sorted_line in sorted_lines:
                accumulated += sorted_line.value
                if sorted_line.id == line.id:
                    line.cumulative_percentage = (accumulated / total * 100) if total > 0 else 0
                    break
