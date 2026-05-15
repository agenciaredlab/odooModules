# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta


class AccountingProject(models.Model):
    """Proyectos Contables con Presupuesto y Facturación"""
    _name = 'l10n_co.accounting.project'
    _description = 'Proyecto Contable'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_start desc'
    
    name = fields.Char('Nombre del Proyecto', required=True, tracking=True)
    code = fields.Char('Código', required=True, copy=False, tracking=True)
    
    partner_id = fields.Many2one('res.partner', 'Cliente', required=True, tracking=True)
    
    state = fields.Selection([
        ('draft', 'Borrador'),
        ('confirmed', 'Confirmado'),
        ('in_progress', 'En Progreso'),
        ('completed', 'Completado'),
        ('invoiced', 'Facturado'),
        ('closed', 'Cerrado'),
        ('cancelled', 'Cancelado'),
    ], string='Estado', default='draft', required=True, tracking=True)
    
    # Fechas
    date_start = fields.Date('Fecha Inicio', required=True, tracking=True)
    date_end = fields.Date('Fecha Fin Estimada', required=True)
    date_completed = fields.Date('Fecha Completado')
    
    # Presupuesto
    budget_amount = fields.Monetary('Presupuesto Total', currency_field='currency_id', required=True)
    budget_hours = fields.Float('Horas Presupuestadas')
    
    # Costos reales
    actual_cost = fields.Monetary('Costo Real', currency_field='currency_id',
                                    compute='_compute_actuals', store=True)
    actual_hours = fields.Float('Horas Reales', compute='_compute_actuals', store=True)
    
    # Facturación
    invoiced_amount = fields.Monetary('Monto Facturado', currency_field='currency_id',
                                        compute='_compute_invoicing', store=True)
    invoice_ids = fields.Many2many('account.move', string='Facturas')
    
    # Rentabilidad
    profit = fields.Monetary('Utilidad', currency_field='currency_id',
                              compute='_compute_profitability', store=True)
    profit_margin = fields.Float('Margen %', compute='_compute_profitability', store=True)
    
    # Equipo
    manager_id = fields.Many2one('res.users', 'Gerente del Proyecto', tracking=True)
    team_ids = fields.Many2many('res.users', string='Equipo')
    
    # Tareas
    task_ids = fields.One2many('l10n_co.project.task', 'project_id', 'Tareas')
    task_count = fields.Integer('Número de Tareas', compute='_compute_task_count')
    
    # Gastos
    expense_ids = fields.One2many('l10n_co.project.expense', 'project_id', 'Gastos')
    
    # Centro de costos
    cost_center_id = fields.Many2one('l10n_co.cost.center', 'Centro de Costos')
    
    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)
    
    notes = fields.Text('Descripción')
    
    @api.depends('expense_ids.amount', 'task_ids.actual_hours')
    def _compute_actuals(self):
        for project in self:
            project.actual_cost = sum(project.expense_ids.mapped('amount'))
            project.actual_hours = sum(project.task_ids.mapped('actual_hours'))
    
    @api.depends('invoice_ids.amount_total')
    def _compute_invoicing(self):
        for project in self:
            project.invoiced_amount = sum(project.invoice_ids.filtered(
                lambda i: i.state == 'posted'
            ).mapped('amount_total'))
    
    @api.depends('invoiced_amount', 'actual_cost')
    def _compute_profitability(self):
        for project in self:
            project.profit = project.invoiced_amount - project.actual_cost
            if project.invoiced_amount > 0:
                project.profit_margin = (project.profit / project.invoiced_amount) * 100
            else:
                project.profit_margin = 0.0
    
    @api.depends('task_ids')
    def _compute_task_count(self):
        for project in self:
            project.task_count = len(project.task_ids)
    
    def action_confirm(self):
        """Confirmar proyecto"""
        self.write({'state': 'confirmed'})
        return True
    
    def action_start(self):
        """Iniciar proyecto"""
        self.write({'state': 'in_progress'})
        return True
    
    def action_complete(self):
        """Completar proyecto"""
        self.write({
            'state': 'completed',
            'date_completed': fields.Date.today(),
        })
        return True


class ProjectTask(models.Model):
    """Tareas de Proyecto"""
    _name = 'l10n_co.project.task'
    _description = 'Tarea de Proyecto'
    _order = 'priority desc, date_deadline'
    
    project_id = fields.Many2one('l10n_co.accounting.project', 'Proyecto', 
                                   required=True, ondelete='cascade')
    
    name = fields.Char('Nombre de la Tarea', required=True)
    description = fields.Text('Descripción')
    
    state = fields.Selection([
        ('todo', 'Por Hacer'),
        ('in_progress', 'En Progreso'),
        ('review', 'En Revisión'),
        ('done', 'Completada'),
        ('cancelled', 'Cancelada'),
    ], string='Estado', default='todo')
    
    priority = fields.Selection([
        ('0', 'Baja'),
        ('1', 'Normal'),
        ('2', 'Alta'),
        ('3', 'Urgente'),
    ], string='Prioridad', default='1')
    
    assigned_to = fields.Many2one('res.users', 'Asignado a')
    
    date_deadline = fields.Date('Fecha Límite')
    estimated_hours = fields.Float('Horas Estimadas')
    actual_hours = fields.Float('Horas Reales')
    
    company_id = fields.Many2one('res.company', related='project_id.company_id', store=True)


class ProjectExpense(models.Model):
    """Gastos de Proyecto"""
    _name = 'l10n_co.project.expense'
    _description = 'Gasto de Proyecto'
    _order = 'date desc'
    
    project_id = fields.Many2one('l10n_co.accounting.project', 'Proyecto',
                                   required=True, ondelete='cascade')
    
    name = fields.Char('Descripción', required=True)
    date = fields.Date('Fecha', required=True, default=fields.Date.today)
    
    expense_type = fields.Selection([
        ('material', 'Materiales'),
        ('labor', 'Mano de Obra'),
        ('service', 'Servicios'),
        ('transport', 'Transporte'),
        ('other', 'Otros'),
    ], string='Tipo de Gasto', required=True, default='other')
    
    amount = fields.Monetary('Monto', required=True, currency_field='currency_id')
    
    invoice_id = fields.Many2one('account.move', 'Factura de Proveedor')
    
    company_id = fields.Many2one('res.company', related='project_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)


class ContractManagement(models.Model):
    """Gestión de Contratos con Clientes y Proveedores"""
    _name = 'l10n_co.contract.management'
    _description = 'Gestión de Contratos'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_start desc'
    
    name = fields.Char('Número de Contrato', required=True, copy=False, default='Nuevo', tracking=True)
    
    contract_type = fields.Selection([
        ('customer', 'Cliente'),
        ('supplier', 'Proveedor'),
        ('service', 'Prestación de Servicios'),
        ('lease', 'Arrendamiento'),
        ('labor', 'Laboral'),
        ('confidentiality', 'Confidencialidad (NDA)'),
        ('other', 'Otro'),
    ], string='Tipo de Contrato', required=True, default='customer', tracking=True)
    
    partner_id = fields.Many2one('res.partner', 'Contraparte', required=True, tracking=True)
    
    state = fields.Selection([
        ('draft', 'Borrador'),
        ('sent', 'Enviado'),
        ('negotiation', 'En Negociación'),
        ('approved', 'Aprobado'),
        ('active', 'Vigente'),
        ('suspended', 'Suspendido'),
        ('terminated', 'Terminado'),
        ('expired', 'Vencido'),
    ], string='Estado', default='draft', required=True, tracking=True)
    
    # Fechas
    date_start = fields.Date('Fecha Inicio', required=True, tracking=True)
    date_end = fields.Date('Fecha Fin', tracking=True)
    is_indefinite = fields.Boolean('Duración Indefinida')
    days_to_expire = fields.Integer('Días para Vencer', compute='_compute_days_to_expire')
    
    # Renovación automática
    auto_renew = fields.Boolean('Renovación Automática')
    renewal_notice_days = fields.Integer('Días de Aviso para Renovación', default=30)
    
    # Valor del contrato
    contract_value = fields.Monetary('Valor del Contrato', currency_field='currency_id', tracking=True)
    payment_terms = fields.Selection([
        ('advance', 'Anticipo'),
        ('milestone', 'Por Hitos'),
        ('monthly', 'Mensual'),
        ('delivery', 'Contra Entrega'),
    ], string='Términos de Pago', default='monthly')
    
    # Documentos
    contract_document = fields.Binary('Documento del Contrato')
    signed_document = fields.Binary('Contrato Firmado')
    amendments = fields.Binary('Otrosíes/Adendas')
    
    # Responsables
    responsible_id = fields.Many2one('res.users', 'Responsable Interno', tracking=True)
    legal_reviewer_id = fields.Many2one('res.users', 'Revisor Legal')
    
    # Penalizaciones y garantías
    has_penalties = fields.Boolean('Tiene Penalizaciones')
    penalty_amount = fields.Monetary('Monto Penalización por Incumplimiento', currency_field='currency_id')
    
    has_guarantee = fields.Boolean('Requiere Garantía')
    guarantee_type = fields.Selection([
        ('performance', 'Cumplimiento'),
        ('advance_payment', 'Buen Manejo del Anticipo'),
        ('warranty', 'Calidad'),
        ('payment', 'Pago'),
    ], string='Tipo de Garantía')
    guarantee_percentage = fields.Float('Porcentaje de Garantía')
    
    # Proyectos relacionados
    project_ids = fields.Many2many('l10n_co.accounting.project', string='Proyectos Asociados')
    
    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)
    
    notes = fields.Text('Observaciones')
    
    @api.model
    def create(self, vals):
        if vals.get('name', 'Nuevo') == 'Nuevo':
            vals['name'] = self.env['ir.sequence'].next_by_code('l10n_co.contract.management') or 'CONT'
        return super().create(vals)
    
    @api.depends('date_end', 'is_indefinite')
    def _compute_days_to_expire(self):
        today = fields.Date.today()
        for contract in self:
            if contract.is_indefinite or not contract.date_end:
                contract.days_to_expire = 9999
            else:
                delta = contract.date_end - today
                contract.days_to_expire = delta.days
    
    def action_activate(self):
        """Activar contrato"""
        self.write({'state': 'active'})
        return True
    
    def action_renew(self):
        """Renovar contrato"""
        # Crear nuevo contrato basado en el actual
        new_vals = {
            'contract_type': self.contract_type,
            'partner_id': self.partner_id.id,
            'date_start': self.date_end + timedelta(days=1),
            'date_end': self.date_end + relativedelta(years=1) if self.date_end else False,
            'is_indefinite': self.is_indefinite,
            'contract_value': self.contract_value,
            'payment_terms': self.payment_terms,
            'auto_renew': self.auto_renew,
        }
        
        new_contract = self.create(new_vals)
        
        # Marcar el actual como terminado
        self.write({'state': 'terminated'})
        
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'l10n_co.contract.management',
            'view_mode': 'form',
            'res_id': new_contract.id,
        }
    
    @api.model
    def _cron_check_expiring_contracts(self):
        """CRON para alertar contratos por vencer"""
        today = fields.Date.today()
        
        # Buscar contratos que vencen en los próximos 30 días
        expiring_contracts = self.search([
            ('state', '=', 'active'),
            ('is_indefinite', '=', False),
            ('date_end', '!=', False),
        ])
        
        for contract in expiring_contracts:
            if 0 < contract.days_to_expire <= contract.renewal_notice_days:
                # Crear alerta
                self.env['l10n_co.alert.notification'].create({
                    'alert_type': 'contract_expiration',
                    'title': f'Contrato {contract.name} por vencer',
                    'description': f'El contrato vence el {contract.date_end}',
                    'priority': 'high',
                    'related_model': 'l10n_co.contract.management',
                    'related_id': contract.id,
                })
                
                # Auto-renovar si está configurado
                if contract.auto_renew and contract.days_to_expire <= 10:
                    contract.action_renew()
        
        return True


class TravelExpenseManagement(models.Model):
    """Control de Viáticos y Gastos de Viaje"""
    _name = 'l10n_co.travel.expense'
    _description = 'Viáticos y Gastos de Viaje'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_start desc'
    
    name = fields.Char('Referencia', required=True, copy=False, default='Nuevo', tracking=True)
    
    employee_id = fields.Many2one('res.users', 'Empleado', required=True, tracking=True)
    
    state = fields.Selection([
        ('draft', 'Borrador'),
        ('submitted', 'Presentado'),
        ('approved', 'Aprobado'),
        ('paid', 'Pagado'),
        ('rejected', 'Rechazado'),
    ], string='Estado', default='draft', required=True, tracking=True)
    
    # Información del viaje
    destination = fields.Char('Destino', required=True)
    purpose = fields.Text('Propósito del Viaje', required=True)
    
    date_start = fields.Date('Fecha Inicio', required=True, tracking=True)
    date_end = fields.Date('Fecha Fin', required=True, tracking=True)
    days_count = fields.Integer('Días', compute='_compute_days_count')
    
    # Presupuesto
    advance_amount = fields.Monetary('Anticipo Solicitado', currency_field='currency_id')
    advance_paid = fields.Boolean('Anticipo Pagado')
    
    # Gastos
    expense_line_ids = fields.One2many('l10n_co.travel.expense.line', 'travel_expense_id', 
                                        'Líneas de Gastos')
    
    # Totales
    total_expenses = fields.Monetary('Total Gastos', currency_field='currency_id',
                                       compute='_compute_totals', store=True)
    reimbursement_amount = fields.Monetary('Monto a Reembolsar', currency_field='currency_id',
                                             compute='_compute_totals', store=True)
    
    # Aprobadores
    approver_id = fields.Many2one('res.users', 'Aprobador')
    approval_date = fields.Date('Fecha Aprobación')
    
    # Proyecto relacionado
    project_id = fields.Many2one('l10n_co.accounting.project', 'Proyecto')
    cost_center_id = fields.Many2one('l10n_co.cost.center', 'Centro de Costos')
    
    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)
    
    notes = fields.Text('Observaciones')
    
    @api.model
    def create(self, vals):
        if vals.get('name', 'Nuevo') == 'Nuevo':
            vals['name'] = self.env['ir.sequence'].next_by_code('l10n_co.travel.expense') or 'VIAJE'
        return super().create(vals)
    
    @api.depends('date_start', 'date_end')
    def _compute_days_count(self):
        for record in self:
            if record.date_start and record.date_end:
                delta = record.date_end - record.date_start
                record.days_count = delta.days + 1
            else:
                record.days_count = 0
    
    @api.depends('expense_line_ids.amount', 'advance_amount')
    def _compute_totals(self):
        for record in self:
            record.total_expenses = sum(record.expense_line_ids.mapped('amount'))
            record.reimbursement_amount = record.total_expenses - record.advance_amount
    
    def action_submit(self):
        """Presentar para aprobación"""
        self.write({'state': 'submitted'})
        return True
    
    def action_approve(self):
        """Aprobar gastos"""
        self.write({
            'state': 'approved',
            'approval_date': fields.Date.today(),
        })
        return True
    
    def action_reject(self):
        """Rechazar gastos"""
        self.write({'state': 'rejected'})
        return True


class TravelExpenseLine(models.Model):
    """Líneas de Gastos de Viaje"""
    _name = 'l10n_co.travel.expense.line'
    _description = 'Línea de Gasto de Viaje'
    _order = 'date desc'
    
    travel_expense_id = fields.Many2one('l10n_co.travel.expense', 'Viaje', 
                                         required=True, ondelete='cascade')
    
    date = fields.Date('Fecha', required=True)
    
    expense_type = fields.Selection([
        ('transport', 'Transporte'),
        ('accommodation', 'Alojamiento'),
        ('food', 'Alimentación'),
        ('fuel', 'Combustible'),
        ('parking', 'Parqueadero'),
        ('tolls', 'Peajes'),
        ('other', 'Otros'),
    ], string='Tipo de Gasto', required=True, default='other')
    
    description = fields.Char('Descripción', required=True)
    amount = fields.Monetary('Monto', required=True, currency_field='currency_id')
    
    # Soporte
    receipt = fields.Binary('Factura/Recibo')
    
    company_id = fields.Many2one('res.company', related='travel_expense_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)


class CreditCardReconciliation(models.Model):
    """Conciliación de Tarjetas de Crédito Corporativas"""
    _name = 'l10n_co.credit.card.reconciliation'
    _description = 'Conciliación de Tarjetas de Crédito'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'period desc'
    
    name = fields.Char('Referencia', compute='_compute_name', store=True)
    period = fields.Char('Período', required=True, tracking=True)
    
    card_holder_id = fields.Many2one('res.users', 'Titular de la Tarjeta', required=True)
    credit_card_number = fields.Char('Últimos 4 Dígitos', size=4, required=True)
    
    state = fields.Selection([
        ('draft', 'Borrador'),
        ('reconciled', 'Conciliado'),
        ('posted', 'Contabilizado'),
    ], string='Estado', default='draft', tracking=True)
    
    statement_date = fields.Date('Fecha del Extracto', required=True)
    
    # Líneas
    line_ids = fields.One2many('l10n_co.credit.card.line', 'reconciliation_id', 'Transacciones')
    
    # Totales
    total_charges = fields.Monetary('Total Cargos', currency_field='currency_id',
                                      compute='_compute_totals', store=True)
    total_reconciled = fields.Monetary('Total Conciliado', currency_field='currency_id',
                                         compute='_compute_totals', store=True)
    difference = fields.Monetary('Diferencia', currency_field='currency_id',
                                   compute='_compute_totals', store=True)
    
    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)
    
    @api.depends('period', 'card_holder_id')
    def _compute_name(self):
        for record in self:
            record.name = f'Tarjeta {record.card_holder_id.name} - {record.period}'
    
    @api.depends('line_ids.amount', 'line_ids.state')
    def _compute_totals(self):
        for record in self:
            record.total_charges = sum(record.line_ids.mapped('amount'))
            record.total_reconciled = sum(record.line_ids.filtered(
                lambda l: l.state == 'reconciled'
            ).mapped('amount'))
            record.difference = record.total_charges - record.total_reconciled


class CreditCardLine(models.Model):
    """Líneas de Transacciones de Tarjeta de Crédito"""
    _name = 'l10n_co.credit.card.line'
    _description = 'Transacción de Tarjeta'
    _order = 'transaction_date desc'
    
    reconciliation_id = fields.Many2one('l10n_co.credit.card.reconciliation', 'Conciliación',
                                         required=True, ondelete='cascade')
    
    transaction_date = fields.Date('Fecha Transacción', required=True)
    description = fields.Char('Descripción', required=True)
    merchant = fields.Char('Comercio')
    
    amount = fields.Monetary('Monto', required=True, currency_field='currency_id')
    
    category = fields.Selection([
        ('transport', 'Transporte'),
        ('accommodation', 'Alojamiento'),
        ('food', 'Alimentación'),
        ('supplies', 'Suministros'),
        ('software', 'Software/Suscripciones'),
        ('entertainment', 'Entretenimiento Cliente'),
        ('other', 'Otros'),
    ], string='Categoría')
    
    state = fields.Selection([
        ('pending', 'Pendiente'),
        ('reconciled', 'Conciliado'),
        ('rejected', 'Rechazado'),
    ], string='Estado', default='pending')
    
    # Soporte
    receipt = fields.Binary('Factura')
    
    # Contabilización
    expense_account_id = fields.Many2one('l10n_co.puc.account', 'Cuenta de Gasto')
    cost_center_id = fields.Many2one('l10n_co.cost.center', 'Centro de Costos')
    
    company_id = fields.Many2one('res.company', related='reconciliation_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)
