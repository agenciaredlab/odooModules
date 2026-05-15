# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError


class AccountPUCClass(models.Model):
    """
    Clases del Plan Único de Cuentas Colombiano
    Nivel 1: 1 dígito (1-9)
    """
    _name = 'l10n_co.puc.class'
    _description = 'Clases del PUC Colombiano'
    _order = 'code'

    name = fields.Char(string='Nombre de la Clase', required=True, translate=True)
    code = fields.Char(string='Código', size=1, required=True, index=True)
    description = fields.Text(string='Descripción')
    group_ids = fields.One2many('l10n_co.puc.group', 'class_id', string='Grupos')
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', string='Compañía', default=lambda self: self.env.company)

    _sql_constraints = [
        ('code_unique', 'unique(code, company_id)', 'El código de clase debe ser único por compañía!'),
    ]

    @api.constrains('code')
    def _check_code(self):
        for record in self:
            if not record.code.isdigit() or len(record.code) != 1:
                raise ValidationError(_('El código de clase debe ser un dígito del 1 al 9'))
            if int(record.code) < 1 or int(record.code) > 9:
                raise ValidationError(_('El código de clase debe estar entre 1 y 9'))

    def name_get(self):
        result = []
        for record in self:
            name = f"{record.code} - {record.name}"
            result.append((record.id, name))
        return result


class AccountPUCGroup(models.Model):
    """
    Grupos del Plan Único de Cuentas Colombiano
    Nivel 2: 2 dígitos (10-99)
    """
    _name = 'l10n_co.puc.group'
    _description = 'Grupos del PUC Colombiano'
    _order = 'code'

    name = fields.Char(string='Nombre del Grupo', required=True, translate=True)
    code = fields.Char(string='Código', size=2, required=True, index=True)
    description = fields.Text(string='Descripción')
    class_id = fields.Many2one('l10n_co.puc.class', string='Clase', required=True, ondelete='cascade', index=True)
    account_ids = fields.One2many('l10n_co.puc.account', 'group_id', string='Cuentas')
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', string='Compañía', default=lambda self: self.env.company)

    _sql_constraints = [
        ('code_unique', 'unique(code, company_id)', 'El código de grupo debe ser único por compañía!'),
    ]

    @api.constrains('code', 'class_id')
    def _check_code(self):
        for record in self:
            if not record.code.isdigit() or len(record.code) != 2:
                raise ValidationError(_('El código de grupo debe ser de 2 dígitos'))
            if not record.code.startswith(record.class_id.code):
                raise ValidationError(_('El código de grupo debe iniciar con el código de la clase (%s)') % record.class_id.code)

    def name_get(self):
        result = []
        for record in self:
            name = f"{record.code} - {record.name}"
            result.append((record.id, name))
        return result


class AccountPUCAccount(models.Model):
    """
    Cuentas del Plan Único de Cuentas Colombiano
    Nivel 3: 4 dígitos (1001-9999)
    """
    _name = 'l10n_co.puc.account'
    _description = 'Cuentas del PUC Colombiano'
    _order = 'code'

    name = fields.Char(string='Nombre de la Cuenta', required=True, translate=True)
    code = fields.Char(string='Código', size=4, required=True, index=True)
    description = fields.Text(string='Descripción')
    group_id = fields.Many2one('l10n_co.puc.group', string='Grupo', required=True, ondelete='cascade', index=True)
    class_id = fields.Many2one('l10n_co.puc.class', related='group_id.class_id', string='Clase', store=True)
    subaccount_ids = fields.One2many('l10n_co.puc.subaccount', 'account_id', string='Subcuentas')
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', string='Compañía', default=lambda self: self.env.company)

    # Integración con account.account de Odoo
    odoo_account_id = fields.Many2one('account.account', string='Cuenta Odoo Vinculada')

    # Atributos contables
    account_type = fields.Selection([
        ('asset', 'Activo'),
        ('liability', 'Pasivo'),
        ('equity', 'Patrimonio'),
        ('income', 'Ingreso'),
        ('expense', 'Gasto'),
        ('cost', 'Costo'),
        ('memo', 'Memorando'),
    ], string='Tipo de Cuenta', compute='_compute_account_type', store=True)

    nature = fields.Selection([
        ('debit', 'Débito'),
        ('credit', 'Crédito'),
    ], string='Naturaleza', compute='_compute_nature', store=True)

    _sql_constraints = [
        ('code_unique', 'unique(code, company_id)', 'El código de cuenta debe ser único por compañía!'),
    ]

    @api.depends('code')
    def _compute_account_type(self):
        """Determina el tipo de cuenta según la clase del PUC"""
        for record in self:
            if record.code:
                first_digit = record.code[0]
                mapping = {
                    '1': 'asset',
                    '2': 'liability',
                    '3': 'equity',
                    '4': 'income',
                    '5': 'expense',
                    '6': 'cost',
                    '7': 'cost',
                    '8': 'memo',
                    '9': 'memo',
                }
                record.account_type = mapping.get(first_digit, False)

    @api.depends('account_type')
    def _compute_nature(self):
        """Determina la naturaleza de la cuenta según el tipo"""
        for record in self:
            if record.account_type in ['asset', 'expense', 'cost']:
                record.nature = 'debit'
            else:
                record.nature = 'credit'

    @api.constrains('code', 'group_id')
    def _check_code(self):
        for record in self:
            if not record.code.isdigit() or len(record.code) != 4:
                raise ValidationError(_('El código de cuenta debe ser de 4 dígitos'))
            if not record.code.startswith(record.group_id.code):
                raise ValidationError(_('El código de cuenta debe iniciar con el código del grupo (%s)') % record.group_id.code)

    def name_get(self):
        result = []
        for record in self:
            name = f"{record.code} - {record.name}"
            result.append((record.id, name))
        return result

    @api.model
    def _name_search(self, name, args=None, operator='ilike', limit=100, name_get_uid=None):
        """Permite buscar por código o nombre"""
        args = args or []
        if name:
            args = ['|', ('code', operator, name), ('name', operator, name)] + args
        return self._search(args, limit=limit, access_rights_uid=name_get_uid)


class AccountPUCSubaccount(models.Model):
    """
    Subcuentas del Plan Único de Cuentas Colombiano
    Nivel 4: 6 dígitos (100101-999999)
    """
    _name = 'l10n_co.puc.subaccount'
    _description = 'Subcuentas del PUC Colombiano'
    _order = 'code'

    name = fields.Char(string='Nombre de la Subcuenta', required=True, translate=True)
    code = fields.Char(string='Código', size=6, required=True, index=True)
    description = fields.Text(string='Descripción')
    account_id = fields.Many2one('l10n_co.puc.account', string='Cuenta', required=True, ondelete='cascade', index=True)
    group_id = fields.Many2one('l10n_co.puc.group', related='account_id.group_id', string='Grupo', store=True)
    class_id = fields.Many2one('l10n_co.puc.class', related='account_id.class_id', string='Clase', store=True)
    auxiliary_ids = fields.One2many('l10n_co.puc.auxiliary', 'subaccount_id', string='Auxiliares')
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', string='Compañía', default=lambda self: self.env.company)

    # Integración con account.account de Odoo
    odoo_account_id = fields.Many2one('account.account', string='Cuenta Odoo Vinculada')

    # Atributos heredados
    account_type = fields.Selection(related='account_id.account_type', string='Tipo de Cuenta', store=True)
    nature = fields.Selection(related='account_id.nature', string='Naturaleza', store=True)

    # Control de movimientos
    allow_moves = fields.Boolean(string='Permite Movimientos', default=True,
                                  help='Si está activo, se pueden registrar movimientos contables en esta subcuenta')

    _sql_constraints = [
        ('code_unique', 'unique(code, company_id)', 'El código de subcuenta debe ser único por compañía!'),
    ]

    @api.constrains('code', 'account_id')
    def _check_code(self):
        for record in self:
            if not record.code.isdigit() or len(record.code) != 6:
                raise ValidationError(_('El código de subcuenta debe ser de 6 dígitos'))
            if not record.code.startswith(record.account_id.code):
                raise ValidationError(_('El código de subcuenta debe iniciar con el código de la cuenta (%s)') % record.account_id.code)

    def name_get(self):
        result = []
        for record in self:
            name = f"{record.code} - {record.name}"
            result.append((record.id, name))
        return result

    @api.model
    def _name_search(self, name, args=None, operator='ilike', limit=100, name_get_uid=None):
        """Permite buscar por código o nombre"""
        args = args or []
        if name:
            args = ['|', ('code', operator, name), ('name', operator, name)] + args
        return self._search(args, limit=limit, access_rights_uid=name_get_uid)


class AccountPUCAuxiliary(models.Model):
    """
    Auxiliares del Plan Único de Cuentas Colombiano
    Nivel 5: 7+ dígitos (personalizables según necesidad de la empresa)
    """
    _name = 'l10n_co.puc.auxiliary'
    _description = 'Auxiliares del PUC Colombiano'
    _order = 'code'

    name = fields.Char(string='Nombre del Auxiliar', required=True, translate=True)
    code = fields.Char(string='Código', required=True, index=True)
    description = fields.Text(string='Descripción')
    subaccount_id = fields.Many2one('l10n_co.puc.subaccount', string='Subcuenta', required=True, ondelete='cascade', index=True)
    account_id = fields.Many2one('l10n_co.puc.account', related='subaccount_id.account_id', string='Cuenta', store=True)
    group_id = fields.Many2one('l10n_co.puc.group', related='subaccount_id.group_id', string='Grupo', store=True)
    class_id = fields.Many2one('l10n_co.puc.class', related='subaccount_id.class_id', string='Clase', store=True)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', string='Compañía', default=lambda self: self.env.company)

    # Integración con account.account de Odoo
    odoo_account_id = fields.Many2one('account.account', string='Cuenta Odoo Vinculada')

    # Atributos heredados
    account_type = fields.Selection(related='subaccount_id.account_type', string='Tipo de Cuenta', store=True)
    nature = fields.Selection(related='subaccount_id.nature', string='Naturaleza', store=True)

    _sql_constraints = [
        ('code_unique', 'unique(code, company_id)', 'El código de auxiliar debe ser único por compañía!'),
    ]

    @api.constrains('code', 'subaccount_id')
    def _check_code(self):
        for record in self:
            if not record.code.isdigit() or len(record.code) < 7:
                raise ValidationError(_('El código de auxiliar debe tener al menos 7 dígitos'))
            if not record.code.startswith(record.subaccount_id.code):
                raise ValidationError(_('El código de auxiliar debe iniciar con el código de la subcuenta (%s)') % record.subaccount_id.code)

    def name_get(self):
        result = []
        for record in self:
            name = f"{record.code} - {record.name}"
            result.append((record.id, name))
        return result

    @api.model
    def _name_search(self, name, args=None, operator='ilike', limit=100, name_get_uid=None):
        """Permite buscar por código o nombre"""
        args = args or []
        if name:
            args = ['|', ('code', operator, name), ('name', operator, name)] + args
        return self._search(args, limit=limit, access_rights_uid=name_get_uid)


class AccountAccount(models.Model):
    """
    Extensión del modelo account.account de Odoo
    para integración con el PUC colombiano
    """
    _inherit = 'account.account'

    # Relación con PUC
    puc_subaccount_id = fields.Many2one('l10n_co.puc.subaccount', string='Subcuenta PUC',
                                        domain="[('company_id', '=', company_id)]")
    puc_auxiliary_id = fields.Many2one('l10n_co.puc.auxiliary', string='Auxiliar PUC',
                                       domain="[('company_id', '=', company_id)]")
    puc_code = fields.Char(string='Código PUC', compute='_compute_puc_code', store=True)

    # Campos colombianos adicionales
    allow_third_party = fields.Boolean(string='Requiere Tercero', default=False,
                                       help='Si está activo, los movimientos deben tener un tercero asociado')
    allow_cost_center = fields.Boolean(string='Requiere Centro de Costo', default=False)

    @api.depends('puc_subaccount_id', 'puc_auxiliary_id')
    def _compute_puc_code(self):
        for record in self:
            if record.puc_auxiliary_id:
                record.puc_code = record.puc_auxiliary_id.code
            elif record.puc_subaccount_id:
                record.puc_code = record.puc_subaccount_id.code
            else:
                record.puc_code = False

    @api.onchange('puc_subaccount_id')
    def _onchange_puc_subaccount(self):
        """Auto-completar nombre y código cuando se selecciona una subcuenta PUC"""
        if self.puc_subaccount_id and not self.name:
            self.name = self.puc_subaccount_id.name
            self.code = self.puc_subaccount_id.code
