# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime
from dateutil.relativedelta import relativedelta


class FinancialInvestment(models.Model):
    """Inversiones Financieras - CDT, Bonos, Acciones, Portafolio"""
    _name = 'l10n_co.financial.investment'
    _description = 'Inversión Financiera'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'investment_date desc'

    name = fields.Char('Número de Inversión', required=True, copy=False, default='Nuevo', tracking=True)

    investment_type = fields.Selection([
        ('cdt', 'CDT (Certificado de Depósito a Término)'),
        ('bond', 'Bono'),
        ('stock', 'Acción'),
        ('fund', 'Fondo de Inversión'),
        ('fiduciary', 'Encargo Fiduciario'),
        ('treasury', 'Título TES'),
        ('other', 'Otro'),
    ], string='Tipo de Inversión', required=True, default='cdt', tracking=True)

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('active', 'Activa'),
        ('matured', 'Vencida'),
        ('liquidated', 'Liquidada'),
        ('cancelled', 'Cancelada'),
    ], string='Estado', default='draft', required=True, tracking=True)

    # Información básica
    financial_entity_id = fields.Many2one('res.partner', 'Entidad Financiera', required=True,
                                           domain="[('is_company', '=', True)]", tracking=True)
    investment_date = fields.Date('Fecha de Inversión', required=True, default=fields.Date.today, tracking=True)
    maturity_date = fields.Date('Fecha de Vencimiento', required=True, tracking=True)
    days_to_maturity = fields.Integer('Días hasta Vencimiento', compute='_compute_days_to_maturity')

    # Valores
    principal_amount = fields.Monetary('Monto Principal', required=True, currency_field='currency_id', tracking=True)
    interest_rate = fields.Float('Tasa de Interés Anual (%)', required=True, digits=(5, 2), tracking=True)
    interest_type = fields.Selection([
        ('fixed', 'Fija'),
        ('variable', 'Variable'),
    ], string='Tipo de Tasa', default='fixed', required=True)

    # Capitalización
    capitalization = fields.Selection([
        ('simple', 'Interés Simple'),
        ('compound', 'Interés Compuesto'),
    ], string='Capitalización', default='simple', required=True)

    payment_frequency = fields.Selection([
        ('maturity', 'Al Vencimiento'),
        ('monthly', 'Mensual'),
        ('quarterly', 'Trimestral'),
        ('semiannual', 'Semestral'),
        ('annual', 'Anual'),
    ], string='Frecuencia de Pago', default='maturity', required=True)

    # Rendimientos
    expected_return = fields.Monetary('Rendimiento Esperado', currency_field='currency_id',
                                       compute='_compute_expected_return', store=True)
    accrued_interest = fields.Monetary('Intereses Causados', currency_field='currency_id',
                                        compute='_compute_accrued_interest', store=True)
    realized_return = fields.Monetary('Rendimiento Realizado', currency_field='currency_id',
                                       compute='_compute_realized_return', store=True)

    # Para acciones
    quantity = fields.Float('Cantidad de Acciones/Títulos', default=1.0)
    unit_price = fields.Monetary('Precio Unitario', currency_field='currency_id')
    current_market_value = fields.Monetary('Valor de Mercado Actual', currency_field='currency_id')

    # Renovación automática
    auto_renew = fields.Boolean('Renovación Automática', default=False)
    times_renewed = fields.Integer('Veces Renovada', default=0, readonly=True)

    # Líneas de rendimientos
    return_line_ids = fields.One2many('l10n_co.financial.investment.return', 'investment_id',
                                       'Rendimientos Recibidos')

    # Contabilización
    move_id = fields.Many2one('account.move', 'Asiento de Inversión', readonly=True)
    liquidation_move_id = fields.Many2one('account.move', 'Asiento de Liquidación', readonly=True)

    # Cuentas contables
    investment_account_id = fields.Many2one('account.account', 'Cuenta de Inversión')
    income_account_id = fields.Many2one('account.account', 'Cuenta de Rendimientos')

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    notes = fields.Text('Notas')

    @api.model
    def create(self, vals):
        if vals.get('name', 'Nuevo') == 'Nuevo':
            vals['name'] = self.env['ir.sequence'].next_by_code('l10n_co.financial.investment') or 'INV'
        return super().create(vals)

    @api.depends('maturity_date')
    def _compute_days_to_maturity(self):
        today = fields.Date.today()
        for record in self:
            if record.maturity_date:
                delta = record.maturity_date - today
                record.days_to_maturity = delta.days
            else:
                record.days_to_maturity = 0

    @api.depends('principal_amount', 'interest_rate', 'investment_date', 'maturity_date', 'capitalization')
    def _compute_expected_return(self):
        for record in self:
            if not record.principal_amount or not record.interest_rate or not record.maturity_date:
                record.expected_return = 0
                continue

            days = (record.maturity_date - record.investment_date).days
            rate = record.interest_rate / 100

            if record.capitalization == 'simple':
                # Interés Simple: I = P * r * t
                record.expected_return = record.principal_amount * rate * (days / 360)
            else:
                # Interés Compuesto: A = P(1 + r/n)^(nt)
                n = 1  # Compuesto anualmente por defecto
                t = days / 360
                record.expected_return = record.principal_amount * (pow(1 + rate / n, n * t) - 1)

    @api.depends('investment_date')
    def _compute_accrued_interest(self):
        today = fields.Date.today()
        for record in self:
            if record.state not in ['active', 'matured']:
                record.accrued_interest = 0
                continue

            days_elapsed = (min(today, record.maturity_date) - record.investment_date).days
            total_days = (record.maturity_date - record.investment_date).days

            if total_days > 0 and record.expected_return > 0:
                record.accrued_interest = record.expected_return * (days_elapsed / total_days)
            else:
                record.accrued_interest = 0

    @api.depends('return_line_ids.amount')
    def _compute_realized_return(self):
        for record in self:
            record.realized_return = sum(record.return_line_ids.mapped('amount'))

    def action_activate(self):
        """Activar inversión y crear asiento contable"""
        self.ensure_one()

        if not self.investment_account_id or not self.income_account_id:
            raise ValidationError(_('Configure las cuentas contables para la inversión.'))

        # Crear asiento de inversión
        move_vals = {
            'date': self.investment_date,
            'journal_id': self.env['account.journal'].search([
                ('type', '=', 'general'),
                ('company_id', '=', self.company_id.id)
            ], limit=1).id,
            'ref': f'Inversión {self.name}',
            'line_ids': [
                (0, 0, {
                    'account_id': self.investment_account_id.id,
                    'name': f'Inversión {self.investment_type} - {self.financial_entity_id.name}',
                    'debit': self.principal_amount,
                    'credit': 0.0,
                }),
                (0, 0, {
                    'account_id': self.company_id.bank_account_id.id if self.company_id.bank_account_id else self.env['account.account'].search([('code', '=like', '1110%')], limit=1).id,
                    'name': f'Salida por inversión {self.name}',
                    'debit': 0.0,
                    'credit': self.principal_amount,
                }),
            ]
        }

        move = self.env['account.move'].create(move_vals)
        move.action_post()

        self.write({
            'state': 'active',
            'move_id': move.id,
        })

        return True

    def action_liquidate(self):
        """Liquidar inversión al vencimiento"""
        self.ensure_one()

        # Crear asiento de liquidación
        total_received = self.principal_amount + self.expected_return

        move_vals = {
            'date': fields.Date.today(),
            'journal_id': self.env['account.journal'].search([
                ('type', '=', 'general'),
                ('company_id', '=', self.company_id.id)
            ], limit=1).id,
            'ref': f'Liquidación Inversión {self.name}',
            'line_ids': [
                (0, 0, {
                    'account_id': self.company_id.bank_account_id.id if self.company_id.bank_account_id else self.env['account.account'].search([('code', '=like', '1110%')], limit=1).id,
                    'name': f'Liquidación inversión {self.name}',
                    'debit': total_received,
                    'credit': 0.0,
                }),
                (0, 0, {
                    'account_id': self.investment_account_id.id,
                    'name': f'Retiro inversión principal',
                    'debit': 0.0,
                    'credit': self.principal_amount,
                }),
                (0, 0, {
                    'account_id': self.income_account_id.id,
                    'name': f'Rendimientos financieros {self.name}',
                    'debit': 0.0,
                    'credit': self.expected_return,
                }),
            ]
        }

        move = self.env['account.move'].create(move_vals)
        move.action_post()

        self.write({
            'state': 'liquidated',
            'liquidation_move_id': move.id,
        })

        return True


class FinancialInvestmentReturn(models.Model):
    """Rendimientos recibidos de inversiones"""
    _name = 'l10n_co.financial.investment.return'
    _description = 'Rendimiento de Inversión'
    _order = 'payment_date desc'

    investment_id = fields.Many2one('l10n_co.financial.investment', 'Inversión', required=True, ondelete='cascade')
    payment_date = fields.Date('Fecha de Pago', required=True, default=fields.Date.today)
    amount = fields.Monetary('Monto', required=True, currency_field='currency_id')

    move_id = fields.Many2one('account.move', 'Asiento Contable', readonly=True)

    company_id = fields.Many2one('res.company', related='investment_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    notes = fields.Text('Notas')


class JournalEntryReversal(models.Model):
    """Reversión y Corrección de Asientos Contables"""
    _name = 'l10n_co.journal.entry.reversal'
    _description = 'Reversión de Asiento Contable'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'reversal_date desc'

    name = fields.Char('Referencia', required=True, default='Nuevo')

    original_move_id = fields.Many2one('account.move', 'Asiento Original', required=True,
                                        domain="[('state', '=', 'posted')]", tracking=True)
    reversal_move_id = fields.Many2one('account.move', 'Asiento de Reversión', readonly=True)

    reversal_type = fields.Selection([
        ('full', 'Reversión Total'),
        ('partial', 'Reversión Parcial'),
        ('correction', 'Corrección'),
    ], string='Tipo de Reversión', required=True, default='full', tracking=True)

    reversal_reason = fields.Selection([
        ('error', 'Error en Captura'),
        ('duplicate', 'Duplicado'),
        ('wrong_amount', 'Monto Incorrecto'),
        ('wrong_account', 'Cuenta Incorrecta'),
        ('wrong_period', 'Período Incorrecto'),
        ('other', 'Otro'),
    ], string='Motivo', required=True, tracking=True)

    reversal_date = fields.Date('Fecha de Reversión', required=True, default=fields.Date.today, tracking=True)

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('done', 'Reversado'),
        ('cancelled', 'Cancelado'),
    ], string='Estado', default='draft', required=True, tracking=True)

    # Para reversión parcial
    partial_line_ids = fields.One2many('l10n_co.journal.entry.reversal.line', 'reversal_id',
                                        'Líneas a Reversar')

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)

    description = fields.Text('Descripción del Motivo', required=True)
    notes = fields.Text('Notas Adicionales')

    @api.model
    def create(self, vals):
        if vals.get('name', 'Nuevo') == 'Nuevo':
            vals['name'] = self.env['ir.sequence'].next_by_code('l10n_co.journal.entry.reversal') or 'REV'
        return super().create(vals)

    def action_reverse(self):
        """Ejecutar reversión del asiento"""
        self.ensure_one()

        if not self.original_move_id:
            raise ValidationError(_('Debe seleccionar un asiento original.'))

        if self.original_move_id.state != 'posted':
            raise ValidationError(_('Solo se pueden reversar asientos contabilizados.'))

        # Crear asiento de reversión
        reversal_vals = {
            'date': self.reversal_date,
            'journal_id': self.original_move_id.journal_id.id,
            'ref': f'Reversión de {self.original_move_id.name} - {self.reversal_reason}',
            'line_ids': []
        }

        # Si es reversión total, invertir todas las líneas
        if self.reversal_type == 'full':
            for line in self.original_move_id.line_ids:
                reversal_vals['line_ids'].append((0, 0, {
                    'account_id': line.account_id.id,
                    'name': f'REV: {line.name}',
                    'debit': line.credit,  # Invertir débito y crédito
                    'credit': line.debit,
                    'partner_id': line.partner_id.id if line.partner_id else False,
                    'cost_center_id': line.cost_center_id.id if hasattr(line, 'cost_center_id') and line.cost_center_id else False,
                }))

        # Si es reversión parcial
        elif self.reversal_type == 'partial':
            for partial_line in self.partial_line_ids:
                reversal_vals['line_ids'].append((0, 0, {
                    'account_id': partial_line.account_id.id,
                    'name': f'REV PARCIAL: {partial_line.name}',
                    'debit': partial_line.credit,
                    'credit': partial_line.debit,
                    'partner_id': partial_line.partner_id.id if partial_line.partner_id else False,
                }))

        # Crear y contabilizar
        reversal_move = self.env['account.move'].create(reversal_vals)
        reversal_move.action_post()

        self.write({
            'state': 'done',
            'reversal_move_id': reversal_move.id,
        })

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Reversión Exitosa'),
                'message': f'Asiento {reversal_move.name} creado exitosamente.',
                'type': 'success',
                'sticky': False,
            }
        }


class JournalEntryReversalLine(models.Model):
    """Líneas para reversión parcial"""
    _name = 'l10n_co.journal.entry.reversal.line'
    _description = 'Línea de Reversión Parcial'

    reversal_id = fields.Many2one('l10n_co.journal.entry.reversal', 'Reversión', required=True, ondelete='cascade')

    account_id = fields.Many2one('account.account', 'Cuenta', required=True)
    name = fields.Char('Descripción', required=True)
    debit = fields.Monetary('Débito', currency_field='currency_id')
    credit = fields.Monetary('Crédito', currency_field='currency_id')
    partner_id = fields.Many2one('res.partner', 'Contacto')

    company_id = fields.Many2one('res.company', related='reversal_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)


class CheckManagement(models.Model):
    """Gestión de Cheques - Emitidos y Recibidos"""
    _name = 'l10n_co.check.management'
    _description = 'Gestión de Cheques'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'issue_date desc, check_number'

    name = fields.Char('Número de Cheque', required=True, tracking=True)
    check_number = fields.Char('Número Impreso', required=True, tracking=True)

    check_type = fields.Selection([
        ('issued', 'Cheque Emitido'),
        ('received', 'Cheque Recibido'),
        ('postdated', 'Cheque Posfechado'),
    ], string='Tipo', required=True, default='issued', tracking=True)

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('issued', 'Emitido'),
        ('delivered', 'Entregado'),
        ('deposited', 'Consignado'),
        ('cleared', 'Cobrado'),
        ('bounced', 'Rebotado'),
        ('cancelled', 'Anulado'),
    ], string='Estado', default='draft', required=True, tracking=True)

    # Información del cheque
    bank_id = fields.Many2one('res.partner', 'Banco', required=True,
                               domain="[('is_company', '=', True)]", tracking=True)
    bank_account_id = fields.Many2one('res.partner.bank', 'Cuenta Bancaria', tracking=True)

    issue_date = fields.Date('Fecha de Emisión', required=True, default=fields.Date.today, tracking=True)
    due_date = fields.Date('Fecha de Pago/Cobro', tracking=True)

    amount = fields.Monetary('Monto', required=True, currency_field='currency_id', tracking=True)
    beneficiary_id = fields.Many2one('res.partner', 'Beneficiario', required=True, tracking=True)

    # Para cheques posfechados
    is_postdated = fields.Boolean('Es Posfechado', default=False)

    # Para cheques recibidos
    drawer = fields.Char('Girador', help='Quien emite el cheque recibido')
    drawer_bank = fields.Char('Banco del Girador')

    # Información adicional
    concept = fields.Char('Concepto')
    invoice_ids = fields.Many2many('account.move', string='Facturas Relacionadas')

    # Contabilización
    move_id = fields.Many2one('account.move', 'Asiento Contable', readonly=True)

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    notes = fields.Text('Notas')

    _sql_constraints = [
        ('check_number_unique', 'unique(check_number, bank_id, company_id)',
         'El número de cheque debe ser único por banco!')
    ]

    def action_issue(self):
        """Emitir cheque"""
        self.write({'state': 'issued'})
        return True

    def action_deliver(self):
        """Entregar cheque al beneficiario"""
        self.write({'state': 'delivered'})
        return True

    def action_deposit(self):
        """Consignar cheque recibido"""
        self.write({'state': 'deposited'})
        return True

    def action_clear(self):
        """Marcar como cobrado"""
        self.write({'state': 'cleared'})
        return True

    def action_bounce(self):
        """Marcar como rebotado"""
        self.write({'state': 'bounced'})
        return True

    def action_print_check(self):
        """Imprimir cheque con formato"""
        self.ensure_one()
        return self.env.ref('l10n_co_accounting_pro.action_report_check').report_action(self)


class PaymentInstrument(models.Model):
    """Títulos Valores - Letras de Cambio, Pagarés"""
    _name = 'l10n_co.payment.instrument'
    _description = 'Título Valor'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'issue_date desc'

    name = fields.Char('Número', required=True, copy=False, default='Nuevo', tracking=True)

    instrument_type = fields.Selection([
        ('promissory_note', 'Pagaré'),
        ('bill_of_exchange', 'Letra de Cambio'),
        ('credit_note', 'Nota de Crédito'),
    ], string='Tipo de Título', required=True, default='promissory_note', tracking=True)

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('issued', 'Emitido'),
        ('endorsed', 'Endosado'),
        ('collected', 'Cobrado'),
        ('protested', 'Protestado'),
        ('cancelled', 'Anulado'),
    ], string='Estado', default='draft', required=True, tracking=True)

    # Partes involucradas
    drawer_id = fields.Many2one('res.partner', 'Girador/Emisor', required=True, tracking=True)
    drawee_id = fields.Many2one('res.partner', 'Girado/Deudor', required=True, tracking=True)
    payee_id = fields.Many2one('res.partner', 'Beneficiario/Tenedor', required=True, tracking=True)

    # Fechas y valores
    issue_date = fields.Date('Fecha de Emisión', required=True, default=fields.Date.today, tracking=True)
    maturity_date = fields.Date('Fecha de Vencimiento', required=True, tracking=True)

    principal_amount = fields.Monetary('Monto Principal', required=True, currency_field='currency_id', tracking=True)
    interest_rate = fields.Float('Tasa de Interés (%)', default=0.0)
    total_amount = fields.Monetary('Monto Total', currency_field='currency_id',
                                    compute='_compute_total_amount', store=True)

    # Ubicación del documento
    location = fields.Selection([
        ('portfolio', 'En Cartera'),
        ('bank', 'En Banco para Cobro'),
        ('lawyer', 'En Cobranza Jurídica'),
        ('collected', 'Cobrado'),
    ], string='Ubicación', default='portfolio')

    # Endosos
    endorsement_ids = fields.One2many('l10n_co.payment.instrument.endorsement', 'instrument_id', 'Endosos')

    company_id = fields.Many2one('res.company', 'Compañía', default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

    notes = fields.Text('Notas')

    @api.model
    def create(self, vals):
        if vals.get('name', 'Nuevo') == 'Nuevo':
            vals['name'] = self.env['ir.sequence'].next_by_code('l10n_co.payment.instrument') or 'TV'
        return super().create(vals)

    @api.depends('principal_amount', 'interest_rate', 'issue_date', 'maturity_date')
    def _compute_total_amount(self):
        for record in self:
            if record.interest_rate > 0 and record.maturity_date and record.issue_date:
                days = (record.maturity_date - record.issue_date).days
                interest = record.principal_amount * (record.interest_rate / 100) * (days / 360)
                record.total_amount = record.principal_amount + interest
            else:
                record.total_amount = record.principal_amount

    def action_endorse(self):
        """Endosar título valor"""
        self.ensure_one()
        return {
            'name': 'Endosar Título',
            'type': 'ir.actions.act_window',
            'res_model': 'l10n_co.payment.instrument.endorsement',
            'view_mode': 'form',
            'context': {
                'default_instrument_id': self.id,
                'default_endorser_id': self.payee_id.id,
            },
            'target': 'new',
        }


class PaymentInstrumentEndorsement(models.Model):
    """Endosos de títulos valores"""
    _name = 'l10n_co.payment.instrument.endorsement'
    _description = 'Endoso de Título Valor'
    _order = 'endorsement_date desc'

    instrument_id = fields.Many2one('l10n_co.payment.instrument', 'Título Valor',
                                     required=True, ondelete='cascade')
    endorsement_date = fields.Date('Fecha de Endoso', required=True, default=fields.Date.today)

    endorser_id = fields.Many2one('res.partner', 'Endosante', required=True,
                                   help='Quien entrega el título')
    endorsee_id = fields.Many2one('res.partner', 'Endosatario', required=True,
                                   help='Quien recibe el título')

    endorsement_type = fields.Selection([
        ('full', 'En Propiedad'),
        ('collection', 'En Procuración (cobro)'),
        ('guarantee', 'En Garantía'),
    ], string='Tipo de Endoso', required=True, default='full')

    notes = fields.Text('Notas')

    company_id = fields.Many2one('res.company', related='instrument_id.company_id', store=True)
