# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
import base64
import csv
import io
from datetime import datetime, timedelta


class DeferredTaxNIIF(models.Model):
    """Impuestos Diferidos NIIF - Diferencias Temporarias y Permanentes"""
    _name = 'l10n_co.deferred.tax.niif'
    _description = 'Impuesto Diferido NIIF'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'period desc'

    name = fields.Char('Referencia', compute='_compute_name', store=True)
    period = fields.Char('Período', required=True, tracking=True)
    year = fields.Integer('Año', required=True, default=lambda self: fields.Date.today().year)

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('calculated', 'Calculado'),
        ('posted', 'Contabilizado'),
    ], string='Estado', default='draft', required=True, tracking=True)

    # Tasas impositivas
    current_tax_rate = fields.Float('Tasa Impuesto Actual (%)', required=True, default=35.0,
                                     help='Tasa del impuesto de renta vigente')
    future_tax_rate = fields.Float('Tasa Impuesto Futura (%)', default=35.0,
                                    help='Tasa esperada cuando se revierta la diferencia')

    # Totales
    total_temporary_taxable = fields.Monetary('Total Diferencias Temporarias Imponibles',
                                               currency_field='currency_id',
                                               compute='_compute_totals', store=True)
    total_temporary_deductible = fields.Monetary('Total Diferencias Temporarias Deducibles',
                                                  currency_field='currency_id',
                                                  compute='_compute_totals', store=True)
    total_permanent = fields.Monetary('Total Diferencias Permanentes',
                                       currency_field='currency_id',
                                       compute='_compute_totals', store=True)

    # Impuestos diferidos
    deferred_tax_liability = fields.Monetary('Pasivo por Impuesto Diferido',
                                              currency_field='currency_id',
                                              compute='_compute_deferred_taxes', store=True)
    deferred_tax_asset = fields.Monetary('Activo por Impuesto Diferido',
                                          currency_field='currency_id',
                                          compute='_compute_deferred_taxes', store=True)

    # Líneas de diferencias
    difference_line_ids = fields.One2many('l10n_co.deferred.tax.difference', 'deferred_tax_id',
                                           'Diferencias Temporarias y Permanentes')

    # Asiento contable
    move_id = fields.Many2one('account.move', 'Asiento Contable', readonly=True)

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    notes = fields.Text('Notas')

    @api.depends('period', 'year')
    def _compute_name(self):
        for record in self:
            record.name = f'Impuesto Diferido {record.period}-{record.year}'

    @api.depends('difference_line_ids.amount', 'difference_line_ids.difference_type')
    def _compute_totals(self):
        for record in self:
            taxable_lines = record.difference_line_ids.filtered(lambda l: l.difference_nature == 'temporary_taxable')
            deductible_lines = record.difference_line_ids.filtered(lambda l: l.difference_nature == 'temporary_deductible')
            permanent_lines = record.difference_line_ids.filtered(lambda l: l.difference_nature == 'permanent')

            record.total_temporary_taxable = sum(taxable_lines.mapped('amount'))
            record.total_temporary_deductible = sum(deductible_lines.mapped('amount'))
            record.total_permanent = sum(permanent_lines.mapped('amount'))

    @api.depends('total_temporary_taxable', 'total_temporary_deductible', 'future_tax_rate')
    def _compute_deferred_taxes(self):
        for record in self:
            rate = record.future_tax_rate / 100
            record.deferred_tax_liability = record.total_temporary_taxable * rate
            record.deferred_tax_asset = record.total_temporary_deductible * rate

    def action_calculate_differences(self):
        """Calcular diferencias temporarias automáticamente"""
        self.ensure_one()

        # Aquí se implementaría la lógica para detectar diferencias automáticamente
        # Por ejemplo, comparando depreciación fiscal vs contable de activos fijos

        # Ejemplo: Diferencias por depreciación de activos fijos
        assets = self.env['l10n_co.fixed.asset'].search([
            ('company_id', '=', self.company_id.id),
            ('state', '=', 'active'),
        ])

        for asset in assets:
            diff_amount = asset.depreciation_difference
            if abs(diff_amount) > 0:
                self.env['l10n_co.deferred.tax.difference'].create({
                    'deferred_tax_id': self.id,
                    'description': f'Diferencia depreciación - {asset.name}',
                    'difference_type': 'depreciation',
                    'difference_nature': 'temporary_taxable' if diff_amount > 0 else 'temporary_deductible',
                    'amount': abs(diff_amount),
                    'reversal_expected': True,
                })

        self.state = 'calculated'
        return True

    def action_post(self):
        """Contabilizar impuestos diferidos"""
        self.ensure_one()

        if self.state != 'calculated':
            raise ValidationError(_('Debe calcular las diferencias primero.'))

        # Cuentas (configurar en la compañía)
        deferred_tax_asset_account = self.env['account.account'].search([
            ('code', '=like', '171%'),  # Impuesto diferido débito
            ('company_id', '=', self.company_id.id)
        ], limit=1)

        deferred_tax_liability_account = self.env['account.account'].search([
            ('code', '=like', '2725%'),  # Impuesto diferido crédito
            ('company_id', '=', self.company_id.id)
        ], limit=1)

        tax_expense_account = self.env['account.account'].search([
            ('code', '=like', '5405%'),  # Gasto impuesto de renta
            ('company_id', '=', self.company_id.id)
        ], limit=1)

        if not deferred_tax_asset_account or not deferred_tax_liability_account or not tax_expense_account:
            raise ValidationError(_('Configure las cuentas de impuestos diferidos en el PUC.'))

        # Crear asiento
        move_vals = {
            'date': fields.Date.today(),
            'journal_id': self.env['account.journal'].search([
                ('type', '=', 'general'),
                ('company_id', '=', self.company_id.id)
            ], limit=1).id,
            'ref': f'Impuesto Diferido {self.period}',
            'line_ids': []
        }

        # Activo por impuesto diferido (si hay diferencias deducibles)
        if self.deferred_tax_asset > 0:
            move_vals['line_ids'].append((0, 0, {
                'account_id': deferred_tax_asset_account.id,
                'name': f'Impuesto Diferido Débito {self.period}',
                'debit': self.deferred_tax_asset,
                'credit': 0.0,
            }))
            move_vals['line_ids'].append((0, 0, {
                'account_id': tax_expense_account.id,
                'name': f'Gasto por impuesto diferido {self.period}',
                'debit': 0.0,
                'credit': self.deferred_tax_asset,
            }))

        # Pasivo por impuesto diferido (si hay diferencias imponibles)
        if self.deferred_tax_liability > 0:
            move_vals['line_ids'].append((0, 0, {
                'account_id': tax_expense_account.id,
                'name': f'Gasto por impuesto diferido {self.period}',
                'debit': self.deferred_tax_liability,
                'credit': 0.0,
            }))
            move_vals['line_ids'].append((0, 0, {
                'account_id': deferred_tax_liability_account.id,
                'name': f'Impuesto Diferido Crédito {self.period}',
                'debit': 0.0,
                'credit': self.deferred_tax_liability,
            }))

        if move_vals['line_ids']:
            move = self.env['account.move'].create(move_vals)
            move.action_post()

            self.write({
                'state': 'posted',
                'move_id': move.id,
            })

        return True


class DeferredTaxDifference(models.Model):
    """Diferencias temporarias y permanentes"""
    _name = 'l10n_co.deferred.tax.difference'
    _description = 'Diferencia Temporaria/Permanente'
    _order = 'sequence, id'

    deferred_tax_id = fields.Many2one('l10n_co.deferred.tax.niif', 'Impuesto Diferido',
                                       required=True, ondelete='cascade')
    sequence = fields.Integer('Secuencia', default=10)

    description = fields.Char('Descripción', required=True)

    difference_type = fields.Selection([
        ('depreciation', 'Depreciación'),
        ('provision', 'Provisión'),
        ('valuation', 'Valorización'),
        ('revenue_recognition', 'Reconocimiento de Ingresos'),
        ('expense_recognition', 'Reconocimiento de Gastos'),
        ('leasing', 'Arrendamientos'),
        ('pension', 'Pensiones'),
        ('other', 'Otro'),
    ], string='Tipo de Diferencia', required=True)

    difference_nature = fields.Selection([
        ('temporary_taxable', 'Temporaria Imponible'),
        ('temporary_deductible', 'Temporaria Deducible'),
        ('permanent', 'Permanente'),
    ], string='Naturaleza', required=True)

    amount = fields.Monetary('Monto', required=True, currency_field='currency_id')

    reversal_expected = fields.Boolean('Se Espera Reversión', default=True,
                                        help='Las diferencias temporarias se revierten, las permanentes no')
    reversal_period = fields.Char('Período Estimado de Reversión')

    company_id = fields.Many2one('res.company', related='deferred_tax_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)


class BankStatementImport(models.Model):
    """Importación Automática de Extractos Bancarios"""
    _name = 'l10n_co.bank.statement.import'
    _description = 'Importación de Extracto Bancario'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'import_date desc'

    name = fields.Char('Referencia', required=True, default='Nuevo')
    import_date = fields.Datetime('Fecha de Importación', required=True, default=fields.Datetime.now, tracking=True)

    bank_account_id = fields.Many2one('res.partner.bank', 'Cuenta Bancaria', required=True, tracking=True)
    statement_date = fields.Date('Fecha del Extracto', required=True, tracking=True)

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('imported', 'Importado'),
        ('reconciled', 'Conciliado'),
        ('posted', 'Contabilizado'),
    ], string='Estado', default='draft', required=True, tracking=True)

    # Archivo importado
    file = fields.Binary('Archivo del Extracto', required=True, attachment=True)
    filename = fields.Char('Nombre de Archivo')
    file_format = fields.Selection([
        ('csv', 'CSV'),
        ('excel', 'Excel'),
        ('txt', 'TXT'),
        ('xml', 'XML'),
        ('mt940', 'MT940 (Swift)'),
    ], string='Formato', default='csv', required=True)

    # Saldos
    opening_balance = fields.Monetary('Saldo Inicial', currency_field='currency_id')
    closing_balance = fields.Monetary('Saldo Final', currency_field='currency_id')
    total_debits = fields.Monetary('Total Débitos', currency_field='currency_id',
                                    compute='_compute_totals', store=True)
    total_credits = fields.Monetary('Total Créditos', currency_field='currency_id',
                                     compute='_compute_totals', store=True)

    # Líneas importadas
    line_ids = fields.One2many('l10n_co.bank.statement.import.line', 'import_id', 'Movimientos Importados')

    # Reconciliación
    reconciliation_ids = fields.One2many('l10n_co.bank.statement.reconciliation', 'import_id',
                                          'Conciliaciones')

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    notes = fields.Text('Notas')

    @api.model
    def create(self, vals):
        if vals.get('name', 'Nuevo') == 'Nuevo':
            vals['name'] = self.env['ir.sequence'].next_by_code('l10n_co.bank.statement.import') or 'EXT'
        return super().create(vals)

    @api.depends('line_ids.debit', 'line_ids.credit')
    def _compute_totals(self):
        for record in self:
            record.total_debits = sum(record.line_ids.mapped('debit'))
            record.total_credits = sum(record.line_ids.mapped('credit'))

    def action_import_file(self):
        """Importar archivo de extracto bancario"""
        self.ensure_one()

        if not self.file:
            raise ValidationError(_('Debe cargar un archivo de extracto bancario.'))

        # Limpiar líneas existentes
        self.line_ids.unlink()

        # Decodificar archivo
        file_content = base64.b64decode(self.file)

        if self.file_format == 'csv':
            self._import_csv(file_content)
        elif self.file_format == 'txt':
            self._import_txt(file_content)
        elif self.file_format == 'mt940':
            self._import_mt940(file_content)
        else:
            raise ValidationError(_('Formato de archivo no soportado aún.'))

        self.state = 'imported'
        return True

    def _import_csv(self, file_content):
        """Importar archivo CSV"""
        csv_data = io.StringIO(file_content.decode('utf-8'))
        reader = csv.DictReader(csv_data)

        for row in reader:
            # Adaptar según el formato del banco
            # Ejemplo genérico:
            self.env['l10n_co.bank.statement.import.line'].create({
                'import_id': self.id,
                'date': row.get('Fecha') or fields.Date.today(),
                'description': row.get('Descripcion') or row.get('Concepto') or '',
                'reference': row.get('Referencia') or '',
                'debit': float(row.get('Debito') or row.get('Retiro') or 0),
                'credit': float(row.get('Credito') or row.get('Deposito') or 0),
            })

    def _import_txt(self, file_content):
        """Importar archivo TXT (formato personalizado por banco)"""
        # Implementar según formato específico del banco
        lines = file_content.decode('latin-1').split('\n')

        for line in lines:
            if not line.strip():
                continue

            # Parsear línea según formato
            # Ejemplo simplificado:
            parts = line.split('|')
            if len(parts) >= 4:
                self.env['l10n_co.bank.statement.import.line'].create({
                    'import_id': self.id,
                    'date': parts[0],
                    'description': parts[1],
                    'debit': float(parts[2]) if parts[2] else 0,
                    'credit': float(parts[3]) if parts[3] else 0,
                })

    def _import_mt940(self, file_content):
        """Importar formato MT940 (Swift)"""
        # Implementar parser MT940
        raise UserError(_('Formato MT940 en desarrollo. Use CSV o TXT por ahora.'))

    def action_auto_reconcile(self):
        """Conciliar automáticamente con asientos contables"""
        self.ensure_one()

        for line in self.line_ids.filtered(lambda l: l.state == 'draft'):
            # Buscar asientos contables que coincidan
            domain = [
                ('company_id', '=', self.company_id.id),
                ('parent_state', '=', 'posted'),
                ('account_id.code', '=like', '1110%'),  # Cuentas de bancos
            ]

            # Buscar por monto
            if line.debit > 0:
                domain.append(('debit', '=', line.debit))
            elif line.credit > 0:
                domain.append(('credit', '=', line.credit))

            matching_moves = self.env['account.move.line'].search(domain, limit=5)

            if matching_moves:
                # Crear propuesta de conciliación
                self.env['l10n_co.bank.statement.reconciliation'].create({
                    'import_id': self.id,
                    'statement_line_id': line.id,
                    'move_line_id': matching_moves[0].id,
                    'match_score': 100,  # Score de coincidencia
                })
                line.state = 'matched'

        return True


class BankStatementImportLine(models.Model):
    """Líneas de extracto bancario importado"""
    _name = 'l10n_co.bank.statement.import.line'
    _description = 'Línea de Extracto Bancario'
    _order = 'date, sequence'

    import_id = fields.Many2one('l10n_co.bank.statement.import', 'Importación', required=True, ondelete='cascade')
    sequence = fields.Integer('Secuencia', default=10)

    date = fields.Date('Fecha', required=True)
    description = fields.Char('Descripción', required=True)
    reference = fields.Char('Referencia')

    debit = fields.Monetary('Débito', currency_field='currency_id', default=0.0)
    credit = fields.Monetary('Crédito', currency_field='currency_id', default=0.0)

    state = fields.Selection([
        ('draft', 'Pendiente'),
        ('matched', 'Encontrado'),
        ('reconciled', 'Conciliado'),
    ], string='Estado', default='draft')

    company_id = fields.Many2one('res.company', related='import_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)


class BankStatementReconciliation(models.Model):
    """Conciliación de líneas de extracto con movimientos contables"""
    _name = 'l10n_co.bank.statement.reconciliation'
    _description = 'Conciliación Bancaria Automática'

    import_id = fields.Many2one('l10n_co.bank.statement.import', 'Importación', required=True, ondelete='cascade')
    statement_line_id = fields.Many2one('l10n_co.bank.statement.import.line', 'Línea Extracto', required=True)
    move_line_id = fields.Many2one('account.move.line', 'Movimiento Contable', required=True)

    match_score = fields.Integer('Score de Coincidencia', help='100 = coincidencia perfecta')

    state = fields.Selection([
        ('suggested', 'Sugerido'),
        ('confirmed', 'Confirmado'),
        ('rejected', 'Rechazado'),
    ], string='Estado', default='suggested')

    company_id = fields.Many2one('res.company', related='import_id.company_id', store=True)


class AlertNotificationSystem(models.Model):
    """Sistema de Alertas y Notificaciones Automáticas"""
    _name = 'l10n_co.alert.notification'
    _description = 'Alerta y Notificación'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'alert_date desc, priority desc'

    name = fields.Char('Asunto', required=True, tracking=True)

    alert_type = fields.Selection([
        ('due_date', 'Vencimiento'),
        ('overdue', 'Vencido'),
        ('budget_exceeded', 'Presupuesto Excedido'),
        ('low_balance', 'Saldo Bajo'),
        ('pending_approval', 'Pendiente Aprobación'),
        ('tax_deadline', 'Fecha Límite Tributaria'),
        ('document_expiry', 'Documento por Vencer'),
        ('payment_reminder', 'Recordatorio de Pago'),
        ('collection_reminder', 'Recordatorio de Cobro'),
        ('reconciliation_needed', 'Requiere Conciliación'),
        ('other', 'Otro'),
    ], string='Tipo de Alerta', required=True, index=True)

    priority = fields.Selection([
        ('0', 'Baja'),
        ('1', 'Normal'),
        ('2', 'Alta'),
        ('3', 'Urgente'),
    ], string='Prioridad', default='1', required=True, index=True)

    alert_date = fields.Datetime('Fecha de Alerta', required=True, default=fields.Datetime.now, index=True)
    due_date = fields.Date('Fecha de Vencimiento')

    state = fields.Selection([
        ('pending', 'Pendiente'),
        ('notified', 'Notificado'),
        ('read', 'Leído'),
        ('dismissed', 'Descartado'),
        ('resolved', 'Resuelto'),
    ], string='Estado', default='pending', required=True, tracking=True, index=True)

    # Destinatarios
    user_ids = fields.Many2many('res.users', string='Usuarios a Notificar')
    send_email = fields.Boolean('Enviar Email', default=True)
    send_internal_message = fields.Boolean('Mensaje Interno', default=True)

    # Relación con modelos
    model_name = fields.Char('Modelo Relacionado')
    res_id = fields.Integer('ID del Registro')

    # Detalles
    description = fields.Text('Descripción')
    action_required = fields.Text('Acción Requerida')

    # Auto-generación
    is_recurring = fields.Boolean('Es Recurrente', default=False)
    recurrence_interval = fields.Integer('Intervalo (días)', default=1)
    next_occurrence = fields.Date('Próxima Ocurrencia')

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)

    def action_notify_users(self):
        """Enviar notificaciones a usuarios"""
        for alert in self:
            if alert.send_internal_message:
                # Crear actividad para cada usuario
                for user in alert.user_ids:
                    alert.activity_schedule(
                        'mail.mail_activity_data_todo',
                        user_id=user.id,
                        summary=alert.name,
                        note=alert.description or alert.action_required,
                    )

            if alert.send_email:
                # Enviar email
                template = self.env.ref('l10n_co_accounting_pro.email_template_alert_notification',
                                         raise_if_not_found=False)
                if template:
                    for user in alert.user_ids:
                        template.send_mail(alert.id, force_send=True)

            alert.state = 'notified'

        return True

    def action_mark_read(self):
        """Marcar como leído"""
        self.write({'state': 'read'})
        return True

    def action_dismiss(self):
        """Descartar alerta"""
        self.write({'state': 'dismissed'})
        return True

    def action_resolve(self):
        """Resolver alerta"""
        self.write({'state': 'resolved'})
        return True

    @api.model
    def _cron_generate_alerts(self):
        """Cron para generar alertas automáticas"""
        today = fields.Date.today()

        # Alertas de vencimiento de cuentas por cobrar
        overdue_receivables = self.env['l10n_co.cartera.clientes'].search([
            ('state', '=', 'overdue'),
            ('amount_residual', '>', 0),
        ])

        for receivable in overdue_receivables:
            existing_alert = self.search([
                ('model_name', '=', 'l10n_co.cartera.clientes'),
                ('res_id', '=', receivable.id),
                ('state', 'in', ['pending', 'notified']),
            ], limit=1)

            if not existing_alert:
                self.create({
                    'name': f'Cartera Vencida - {receivable.partner_id.name}',
                    'alert_type': 'overdue',
                    'priority': '2',
                    'model_name': 'l10n_co.cartera.clientes',
                    'res_id': receivable.id,
                    'description': f'Cliente: {receivable.partner_id.name}\n'
                                    f'Monto: ${receivable.amount_residual:,.2f}\n'
                                    f'Días vencidos: {receivable.days_overdue}',
                    'user_ids': [(6, 0, self.env.ref('l10n_co_accounting_pro.group_l10n_co_accounting_manager').users.ids)],
                })

        # Alertas de declaraciones tributarias próximas
        tax_declarations = self.env['l10n_co.tax.declaration'].search([
            ('due_date', '>=', today),
            ('due_date', '<=', today + timedelta(days=7)),
            ('state', '=', 'calculated'),
        ])

        for declaration in tax_declarations:
            self.create({
                'name': f'Declaración {declaration.declaration_type} por Vencer',
                'alert_type': 'tax_deadline',
                'priority': '3',
                'due_date': declaration.due_date,
                'model_name': 'l10n_co.tax.declaration',
                'res_id': declaration.id,
                'description': f'Vence el {declaration.due_date}\nMonto: ${declaration.total_to_pay:,.2f}',
                'user_ids': [(6, 0, self.env.ref('l10n_co_accounting_pro.group_l10n_co_accounting_accountant').users.ids)],
            })

        return True
