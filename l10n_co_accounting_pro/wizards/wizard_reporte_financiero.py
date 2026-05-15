# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class WizardReporteFinanciero(models.TransientModel):
    """
    Asistente para generar reportes financieros colombianos
    """
    _name = 'l10n_co.wizard.reporte.financiero'
    _description = 'Asistente de Reportes Financieros'

    # Tipo de reporte
    report_type = fields.Selection([
        ('balance', 'Balance General'),
        ('pnl', 'Estado de Resultados'),
        ('cash_flow', 'Flujo de Efectivo'),
        ('equity', 'Cambios en el Patrimonio'),
        ('trial_balance', 'Balance de Prueba'),
        ('ledger', 'Libro Mayor'),
        ('journal', 'Libro Diario'),
    ], string='Tipo de Reporte', required=True, default='balance')

    # Periodo
    date_from = fields.Date(string='Desde', required=True,
                           default=lambda self: fields.Date.today().replace(month=1, day=1))
    date_to = fields.Date(string='Hasta', required=True,
                         default=fields.Date.today)

    # Filtros
    company_id = fields.Many2one('res.company', string='Compañía',
                                 required=True, default=lambda self: self.env.company)

    # Nivel de detalle
    detail_level = fields.Selection([
        ('class', 'Clase'),
        ('group', 'Grupo'),
        ('account', 'Cuenta'),
        ('subaccount', 'Subcuenta'),
        ('detailed', 'Detallado'),
    ], string='Nivel de Detalle', default='subaccount')

    # Opciones
    show_zero_balance = fields.Boolean(string='Mostrar Cuentas con Saldo Cero', default=False)
    show_movements = fields.Boolean(string='Mostrar Movimientos', default=True)
    comparative = fields.Boolean(string='Comparativo con Año Anterior', default=False)

    # Formato de salida
    output_format = fields.Selection([
        ('pdf', 'PDF'),
        ('xlsx', 'Excel'),
        ('csv', 'CSV'),
    ], string='Formato', default='pdf', required=True)

    def action_generate_report(self):
        """Generar reporte seleccionado"""
        self.ensure_one()

        # Determinar qué reporte generar
        if self.report_type == 'balance':
            return self._generate_balance_general()
        elif self.report_type == 'pnl':
            return self._generate_estado_resultados()
        elif self.report_type == 'cash_flow':
            return self._generate_flujo_efectivo()
        elif self.report_type == 'equity':
            return self._generate_cambios_patrimonio()
        elif self.report_type == 'trial_balance':
            return self._generate_balance_prueba()
        elif self.report_type == 'ledger':
            return self._generate_libro_mayor()
        elif self.report_type == 'journal':
            return self._generate_libro_diario()

    def _generate_balance_general(self):
        """Generar Balance General"""
        return self.env.ref('l10n_co_accounting_pro.action_report_balance_general').report_action(self)

    def _generate_estado_resultados(self):
        """Generar Estado de Resultados"""
        return self.env.ref('l10n_co_accounting_pro.action_report_estado_resultados').report_action(self)

    def _generate_flujo_efectivo(self):
        """Generar Flujo de Efectivo"""
        return self.env.ref('l10n_co_accounting_pro.action_report_flujo_efectivo').report_action(self)

    def _generate_cambios_patrimonio(self):
        """Generar Cambios en el Patrimonio"""
        return self.env.ref('l10n_co_accounting_pro.action_report_cambios_patrimonio').report_action(self)

    def _generate_balance_prueba(self):
        """Generar Balance de Prueba"""
        return self.env.ref('l10n_co_accounting_pro.action_report_balance_prueba').report_action(self)

    def _generate_libro_mayor(self):
        """Generar Libro Mayor"""
        return self.env.ref('l10n_co_accounting_pro.action_report_libro_mayor').report_action(self)

    def _generate_libro_diario(self):
        """Generar Libro Diario"""
        return self.env.ref('l10n_co_accounting_pro.action_report_libro_diario').report_action(self)
