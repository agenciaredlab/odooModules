# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError
import hashlib
import base64
from datetime import datetime


class ElectronicPayroll(models.Model):
    """
    Nómina Electrónica DIAN
    Cumplimiento Resolución 000013 de 2021
    """
    _name = 'l10n_co.electronic.payroll'
    _description = 'Nómina Electrónica DIAN'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Número', required=True, copy=False)
    employee_id = fields.Many2one('hr.employee', string='Empleado', required=True, tracking=True)
    partner_id = fields.Many2one('res.partner', related='employee_id.address_home_id', store=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)

    # Periodo
    date_from = fields.Date(string='Desde', required=True, tracking=True)
    date_to = fields.Date(string='Hasta', required=True, tracking=True)
    payment_date = fields.Date(string='Fecha de Pago', required=True)

    # Estado
    state = fields.Selection([
        ('draft', 'Borrador'),
        ('generated', 'XML Generado'),
        ('sent', 'Enviado a DIAN'),
        ('accepted', 'Aceptado'),
        ('rejected', 'Rechazado'),
    ], string='Estado', default='draft', tracking=True)

    # Tipo de nómina
    payroll_type = fields.Selection([
        ('102', 'Nómina Individual'),
        ('103', 'Nómina Individual de Ajuste - Reemplazar'),
        ('104', 'Nómina Individual de Ajuste - Eliminar'),
    ], string='Tipo', default='102', required=True)

    # Devengados
    salary = fields.Monetary(string='Salario Base')
    overtime = fields.Monetary(string='Horas Extras')
    bonuses = fields.Monetary(string='Bonificaciones')
    commissions = fields.Monetary(string='Comisiones')
    other_income = fields.Monetary(string='Otros Ingresos')
    total_accrued = fields.Monetary(string='Total Devengado', compute='_compute_totals', store=True)

    # Deducciones
    health = fields.Monetary(string='Salud')
    pension = fields.Monetary(string='Pensión')
    solidarity_fund = fields.Monetary(string='Fondo de Solidaridad')
    withholding = fields.Monetary(string='Retención en la Fuente')
    other_deductions = fields.Monetary(string='Otras Deducciones')
    total_deductions = fields.Monetary(string='Total Deducciones', compute='_compute_totals', store=True)

    # Neto
    net_payment = fields.Monetary(string='Neto a Pagar', compute='_compute_totals', store=True)

    currency_id = fields.Many2one('res.currency', default=lambda self: self.env.company.currency_id)

    # XML
    xml_file = fields.Binary(string='Archivo XML', attachment=True)
    xml_filename = fields.Char(string='Nombre XML')
    xml_content = fields.Text(string='Contenido XML')

    # CUNE (Código Único de Nómina Electrónica)
    cune = fields.Char(string='CUNE', copy=False, readonly=True)

    # Respuesta DIAN
    dian_response = fields.Text(string='Respuesta DIAN')
    sent_date = fields.Datetime(string='Fecha Envío')

    @api.depends('salary', 'overtime', 'bonuses', 'commissions', 'other_income',
                 'health', 'pension', 'solidarity_fund', 'withholding', 'other_deductions')
    def _compute_totals(self):
        for payroll in self:
            payroll.total_accrued = (
                payroll.salary +
                payroll.overtime +
                payroll.bonuses +
                payroll.commissions +
                payroll.other_income
            )

            payroll.total_deductions = (
                payroll.health +
                payroll.pension +
                payroll.solidarity_fund +
                payroll.withholding +
                payroll.other_deductions
            )

            payroll.net_payment = payroll.total_accrued - payroll.total_deductions

    def generate_xml(self):
        """Generar XML de nómina electrónica"""
        self.ensure_one()

        xml_content = self._build_xml_payroll()
        self.xml_content = xml_content
        self.xml_filename = f"ne{self.name.replace('/', '_')}.xml"
        self.xml_file = base64.b64encode(xml_content.encode('utf-8'))

        # Generar CUNE
        self._generate_cune()

        self.state = 'generated'
        self.message_post(body=_('XML de nómina generado correctamente'))

    def _build_xml_payroll(self):
        """Construir XML según formato DIAN"""
        employee = self.employee_id
        company = self.company_id

        xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<NominaIndividual xmlns="dian:gov:co:facturaelectronica:NominaIndividual"
                  xmlns:ext="urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2"
                  xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">

    <Numero>{self.name}</Numero>
    <TipoNota>{self.payroll_type}</TipoNota>
    <FechaGen>{self.payment_date}</FechaGen>

    <Empleador>
        <NIT>{company.vat}</NIT>
        <RazonSocial>{company.name}</RazonSocial>
        <Direccion>{company.street or ''}</Direccion>
        <Ciudad>{company.city or ''}</Ciudad>
    </Empleador>

    <Trabajador>
        <TipoDocumento>{employee.identification_id or '13'}</TipoDocumento>
        <NumeroDocumento>{employee.identification_id or ''}</NumeroDocumento>
        <PrimerApellido>{employee.lastname or ''}</PrimerApellido>
        <PrimerNombre>{employee.firstname or ''}</PrimerNombre>
    </Trabajador>

    <Periodo>
        <FechaInicio>{self.date_from}</FechaInicio>
        <FechaFin>{self.date_to}</FechaFin>
    </Periodo>

    <Devengados>
        <Basico>{self.salary:.2f}</Basico>
        <HorasExtras>{self.overtime:.2f}</HorasExtras>
        <Bonificaciones>{self.bonuses:.2f}</Bonificaciones>
        <Comisiones>{self.commissions:.2f}</Comisiones>
        <OtrosConceptos>{self.other_income:.2f}</OtrosConceptos>
    </Devengados>

    <Deducciones>
        <Salud>{self.health:.2f}</Salud>
        <Pension>{self.pension:.2f}</Pension>
        <FondoSolidaridad>{self.solidarity_fund:.2f}</FondoSolidaridad>
        <Retencion>{self.withholding:.2f}</Retencion>
        <OtrasDeducciones>{self.other_deductions:.2f}</OtrasDeducciones>
    </Deducciones>

    <Total>{self.net_payment:.2f}</Total>
    <CUNE>{self.cune or ''}</CUNE>

</NominaIndividual>'''

        return xml

    def _generate_cune(self):
        """Generar CUNE (similar a CUFE pero para nómina)"""
        cune_string = (
            f"{self.name}"
            f"{self.payment_date}"
            f"{self.total_accrued:.2f}"
            f"{self.total_deductions:.2f}"
            f"{self.net_payment:.2f}"
            f"{self.company_id.vat}"
            f"{self.employee_id.identification_id}"
        )

        cune_hash = hashlib.sha384(cune_string.encode('utf-8')).hexdigest()
        self.cune = cune_hash

    def send_to_dian(self):
        """Enviar nómina electrónica a DIAN"""
        self.ensure_one()

        if self.state != 'generated':
            raise UserError(_('Primero debe generar el XML'))

        # Aquí iría la integración real con DIAN
        # Similar a la de facturación electrónica

        self.sent_date = fields.Datetime.now()
        self.state = 'sent'
        self.message_post(body=_('Nómina enviada a DIAN'))


class BankReconciliation(models.Model):
    """
    Conciliación Bancaria
    """
    _name = 'l10n_co.bank.reconciliation'
    _description = 'Conciliación Bancaria'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Número', required=True, copy=False, default='Nuevo')
    journal_id = fields.Many2one('account.journal', string='Banco', required=True,
                                 domain="[('type', '=', 'bank')]", tracking=True)
    date = fields.Date(string='Fecha de Conciliación', required=True, default=fields.Date.today, tracking=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)

    # Saldos
    balance_per_books = fields.Monetary(string='Saldo según Libros')
    balance_per_bank = fields.Monetary(string='Saldo según Banco', required=True)

    # Partidas
    outstanding_checks = fields.Monetary(string='Cheques Pendientes', compute='_compute_items', store=True)
    deposits_in_transit = fields.Monetary(string='Consignaciones en Tránsito', compute='_compute_items', store=True)
    bank_errors = fields.Monetary(string='Errores del Banco', compute='_compute_items', store=True)
    book_errors = fields.Monetary(string='Errores en Libros', compute='_compute_items', store=True)

    # Diferencia
    difference = fields.Monetary(string='Diferencia', compute='_compute_difference', store=True)
    is_balanced = fields.Boolean(string='Conciliado', compute='_compute_difference', store=True)

    currency_id = fields.Many2one('res.currency', related='journal_id.currency_id')

    # Líneas
    line_ids = fields.One2many('l10n_co.bank.reconciliation.line', 'reconciliation_id', string='Partidas')

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('balanced', 'Conciliado'),
        ('approved', 'Aprobado'),
    ], string='Estado', default='draft', tracking=True)

    @api.depends('line_ids', 'line_ids.amount')
    def _compute_items(self):
        for rec in self:
            rec.outstanding_checks = sum(rec.line_ids.filtered(lambda l: l.item_type == 'check').mapped('amount'))
            rec.deposits_in_transit = sum(rec.line_ids.filtered(lambda l: l.item_type == 'deposit').mapped('amount'))
            rec.bank_errors = sum(rec.line_ids.filtered(lambda l: l.item_type == 'bank_error').mapped('amount'))
            rec.book_errors = sum(rec.line_ids.filtered(lambda l: l.item_type == 'book_error').mapped('amount'))

    @api.depends('balance_per_books', 'balance_per_bank', 'outstanding_checks',
                 'deposits_in_transit', 'bank_errors', 'book_errors')
    def _compute_difference(self):
        for rec in self:
            adjusted_balance = (
                rec.balance_per_books +
                rec.deposits_in_transit -
                rec.outstanding_checks +
                rec.book_errors
            )
            rec.difference = abs(adjusted_balance - rec.balance_per_bank)
            rec.is_balanced = rec.difference < 0.01  # Tolerancia de 1 centavo

    def action_approve(self):
        """Aprobar conciliación"""
        if not self.is_balanced:
            raise UserError(_('No se puede aprobar una conciliación que no está balanceada'))
        self.state = 'approved'


class BankReconciliationLine(models.Model):
    """Líneas de partidas de conciliación"""
    _name = 'l10n_co.bank.reconciliation.line'
    _description = 'Partida de Conciliación'

    reconciliation_id = fields.Many2one('l10n_co.bank.reconciliation', string='Conciliación',
                                       required=True, ondelete='cascade')

    item_type = fields.Selection([
        ('check', 'Cheque Pendiente'),
        ('deposit', 'Consignación en Tránsito'),
        ('bank_error', 'Error del Banco'),
        ('book_error', 'Error en Libros'),
    ], string='Tipo', required=True)

    date = fields.Date(string='Fecha', required=True)
    reference = fields.Char(string='Referencia')
    description = fields.Char(string='Descripción', required=True)
    amount = fields.Monetary(string='Valor', required=True)

    currency_id = fields.Many2one('res.currency', related='reconciliation_id.currency_id')


class AccountingClosure(models.Model):
    """
    Cierre Contable Mensual/Anual
    """
    _name = 'l10n_co.accounting.closure'
    _description = 'Cierre Contable'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Nombre', required=True)
    closure_type = fields.Selection([
        ('monthly', 'Cierre Mensual'),
        ('annual', 'Cierre Anual'),
    ], string='Tipo de Cierre', required=True, default='monthly', tracking=True)

    year = fields.Integer(string='Año', required=True, default=lambda self: fields.Date.today().year)
    month = fields.Selection([
        ('1', 'Enero'), ('2', 'Febrero'), ('3', 'Marzo'), ('4', 'Abril'),
        ('5', 'Mayo'), ('6', 'Junio'), ('7', 'Julio'), ('8', 'Agosto'),
        ('9', 'Septiembre'), ('10', 'Octubre'), ('11', 'Noviembre'), ('12', 'Diciembre'),
    ], string='Mes')

    date_from = fields.Date(string='Desde', required=True)
    date_to = fields.Date(string='Hasta', required=True)
    closure_date = fields.Date(string='Fecha de Cierre', default=fields.Date.today)

    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('processing', 'Procesando'),
        ('closed', 'Cerrado'),
        ('reopened', 'Reabierto'),
    ], string='Estado', default='draft', tracking=True)

    # Asientos generados
    closure_move_id = fields.Many2one('account.move', string='Asiento de Cierre', readonly=True)
    income_summary_move_id = fields.Many2one('account.move', string='Asiento Resumen de Ingresos', readonly=True)

    # Resultados
    total_income = fields.Monetary(string='Total Ingresos', compute='_compute_results', store=True)
    total_expenses = fields.Monetary(string='Total Gastos', compute='_compute_results', store=True)
    net_result = fields.Monetary(string='Resultado del Periodo', compute='_compute_results', store=True)

    currency_id = fields.Many2one('res.currency', default=lambda self: self.env.company.currency_id)

    @api.depends('date_from', 'date_to')
    def _compute_results(self):
        for closure in self:
            if closure.date_from and closure.date_to:
                # Calcular ingresos
                income_lines = self.env['account.move.line'].search([
                    ('account_id.account_type', '=', 'income'),
                    ('date', '>=', closure.date_from),
                    ('date', '<=', closure.date_to),
                    ('move_id.state', '=', 'posted'),
                ])
                closure.total_income = sum(income_lines.mapped('credit')) - sum(income_lines.mapped('debit'))

                # Calcular gastos
                expense_lines = self.env['account.move.line'].search([
                    ('account_id.account_type', 'in', ['expense', 'cost']),
                    ('date', '>=', closure.date_from),
                    ('date', '<=', closure.date_to),
                    ('move_id.state', '=', 'posted'),
                ])
                closure.total_expenses = sum(expense_lines.mapped('debit')) - sum(expense_lines.mapped('credit'))

                closure.net_result = closure.total_income - closure.total_expenses

    def action_process_closure(self):
        """Procesar cierre contable"""
        self.ensure_one()

        if self.state != 'draft':
            raise UserError(_('Solo se pueden procesar cierres en borrador'))

        self.state = 'processing'

        # Generar asiento de cierre de cuentas de resultado
        self._generate_closure_entries()

        self.state = 'closed'
        self.message_post(body=_('Cierre contable procesado exitosamente'))

    def _generate_closure_entries(self):
        """Generar asientos de cierre"""
        # Buscar cuentas de resultado
        income_accounts = self.env['account.account'].search([
            ('account_type', '=', 'income'),
            ('company_id', '=', self.company_id.id)
        ])

        expense_accounts = self.env['account.account'].search([
            ('account_type', 'in', ['expense', 'cost']),
            ('company_id', '=', self.company_id.id)
        ])

        # Crear asiento de cierre
        move_vals = {
            'date': self.closure_date,
            'journal_id': self._get_closure_journal().id,
            'ref': f'Cierre {self.name}',
            'line_ids': []
        }

        # Cerrar cuentas de ingreso
        for account in income_accounts:
            balance = self._get_account_balance(account, self.date_from, self.date_to)
            if balance != 0:
                move_vals['line_ids'].append((0, 0, {
                    'account_id': account.id,
                    'debit': balance if balance > 0 else 0,
                    'credit': abs(balance) if balance < 0 else 0,
                }))

        # Cerrar cuentas de gasto
        for account in expense_accounts:
            balance = self._get_account_balance(account, self.date_from, self.date_to)
            if balance != 0:
                move_vals['line_ids'].append((0, 0, {
                    'account_id': account.id,
                    'debit': abs(balance) if balance < 0 else 0,
                    'credit': balance if balance > 0 else 0,
                }))

        # Crear contrapartida en cuenta de resultados
        result_account = self._get_result_account()
        move_vals['line_ids'].append((0, 0, {
            'account_id': result_account.id,
            'debit': self.net_result if self.net_result < 0 else 0,
            'credit': self.net_result if self.net_result > 0 else 0,
        }))

        # Crear el asiento
        closure_move = self.env['account.move'].create(move_vals)
        closure_move.action_post()

        self.closure_move_id = closure_move.id

    def _get_account_balance(self, account, date_from, date_to):
        """Obtener saldo de una cuenta en un periodo"""
        lines = self.env['account.move.line'].search([
            ('account_id', '=', account.id),
            ('date', '>=', date_from),
            ('date', '<=', date_to),
            ('move_id.state', '=', 'posted'),
        ])
        return sum(lines.mapped('debit')) - sum(lines.mapped('credit'))

    def _get_closure_journal(self):
        """Obtener diario de cierre"""
        journal = self.env['account.journal'].search([
            ('type', '=', 'general'),
            ('company_id', '=', self.company_id.id),
        ], limit=1)
        if not journal:
            raise UserError(_('No se encontró un diario de tipo General'))
        return journal

    def _get_result_account(self):
        """Obtener cuenta de resultados del ejercicio"""
        account = self.env['account.account'].search([
            ('code', '=', '36'),  # Resultado del ejercicio según PUC
            ('company_id', '=', self.company_id.id),
        ], limit=1)
        if not account:
            raise UserError(_('No se encontró la cuenta de Resultados del Ejercicio (36)'))
        return account

    def action_reopen(self):
        """Reabrir cierre contable"""
        if self.state != 'closed':
            raise UserError(_('Solo se pueden reabrir cierres cerrados'))

        # Revertir asiento de cierre
        if self.closure_move_id:
            self.closure_move_id.button_draft()
            self.closure_move_id.button_cancel()

        self.state = 'reopened'
