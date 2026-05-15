# -*- coding: utf-8 -*-

from . import models
from . import wizards

from odoo import api, SUPERUSER_ID


def post_init_hook(cr, registry):
    """
    Hook ejecutado después de la instalación del módulo.
    Configura datos iniciales y ejecuta el asistente de configuración.
    """
    env = api.Environment(cr, SUPERUSER_ID, {})

    # Configurar company principal con datos colombianos
    company = env.company
    if company:
        company.write({
            'country_id': env.ref('base.co').id,
            'currency_id': env.ref('base.COP').id,
        })

    # Crear configuración DIAN por defecto
    dian_config = env['l10n_co.dian.config'].search([], limit=1)
    if not dian_config:
        env['l10n_co.dian.config'].create({
            'name': 'Configuración DIAN Principal',
            'company_id': company.id,
            'environment': 'test',
            'test_set_id': '01',
        })
