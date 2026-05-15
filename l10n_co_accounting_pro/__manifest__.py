# -*- coding: utf-8 -*-
{
    'name': 'Contabilidad Colombiana Pro - NIIF & DIAN',
    'version': '17.0.2.0.0',
    'category': 'Accounting/Localizations/Account Charts',
    'summary': 'Módulo completo de contabilidad colombiana con PUC, Facturación Electrónica DIAN, Reportes Avanzados y UX Mejorada',
    'description': """
Contabilidad Colombiana Profesional
=====================================

Módulo completo para cumplir con la normativa contable y tributaria colombiana:

Características principales:
-----------------------------
* **Plan Único de Cuentas (PUC)** completo para comerciantes según Decreto 2650/1993
* **Facturación Electrónica DIAN** con formato UBL 2.1 y Anexo Técnico 1.9
* **Estados Financieros NIIF**: Balance General, Estado de Resultados, Flujo de Efectivo, Cambios en Patrimonio
* **Dashboards Financieros Interactivos** con KPIs en tiempo real
* **Reportes Personalizados** con generador visual intuitivo
* **Exportación de Datos** en CSV, Excel, JSON y XML
* **Análisis Rápido** de ventas, gastos, rentabilidad y cartera
* **Información Exógena** (Medios Magnéticos) automatizada
* **Comprobantes Contables** con plantillas predefinidas
* **Retenciones en la Fuente** automáticas según tabla DIAN
* **IVA, ICA y otros impuestos** colombianos
* **Multi-empresa** con configuración independiente
* **Asistentes de Configuración** paso a paso (Inicial, DIAN, Importación Masiva)
* **Importación Masiva** de clientes, proveedores, productos y cuentas

Cumplimiento Normativo:
-----------------------
* Resolución DIAN 000165 de 2023 (Facturación Electrónica)
* Decreto 2650 de 1993 (PUC)
* Ley 1314 de 2009 (NIIF)
* Estatuto Tributario Nacional

Integración DIAN:
-----------------
* Validación previa de documentos electrónicos
* Envío automático a DIAN
* Gestión de respuestas (ApplicationResponse)
* Soporte para eventos: Anulación, Rechazo, Reclamo
* CUDE (Código Único de Documento Electrónico)

Interfaz Intuitiva:
-------------------
* Diseño moderno y fácil de usar
* Búsqueda rápida de cuentas PUC
* Creación rápida de comprobantes
* Dashboards con indicadores contables
* Alertas y validaciones automáticas

    """,
    'author': 'RedLab Projects',
    'website': 'https://www.redlabprojects.com',
    'license': 'LGPL-3',
    'depends': [
        'account',
        'account_accountant',
        'l10n_co',
        'base',
        'web',
        'mail',
    ],
    'data': [
        # Seguridad
        'security/security.xml',
        'security/ir.model.access.csv',

        # Datos base
        'data/account_types.xml',
        'data/puc_data.xml',
        'data/tax_data.xml',
        'data/retention_data.xml',
        'data/voucher_types.xml',
        'data/dian_config.xml',

        # Vistas
        'views/menus.xml',
        'views/account_puc_views.xml',
        'views/account_move_views.xml',
        'views/invoice_electronic_views.xml',
        'views/dian_config_views.xml',
        'views/res_company_views.xml',
        'views/res_partner_views.xml',
        'views/account_tax_views.xml',
        'views/dashboard_views.xml',
        'views/advanced_reporting_views.xml',
        'views/ux_wizards_views.xml',

        # Wizards
        'wizards/wizard_config_inicial_views.xml',
        'wizards/wizard_info_exogena_views.xml',
        'wizards/wizard_dian_test_views.xml',
        'wizards/wizard_reporte_financiero_views.xml',

        # Reportes
        'reports/report_templates.xml',
        'reports/report_balance_general.xml',
        'reports/report_estado_resultados.xml',
        'reports/report_flujo_efectivo.xml',
        'reports/report_cambios_patrimonio.xml',
        'reports/report_informacion_exogena.xml',
        'reports/report_libro_diario.xml',
        'reports/report_libro_mayor.xml',
        'reports/report_balance_prueba.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'l10n_co_accounting_pro/static/src/css/dashboard.css',
            'l10n_co_accounting_pro/static/src/css/advanced_ux.css',
            'l10n_co_accounting_pro/static/src/js/dashboard.js',
        ],
    },
    'demo': [
        'data/demo_data.xml',
    ],
    'images': [
        'static/description/banner.png',
        'static/description/icon.png',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
    'post_init_hook': 'post_init_hook',
}
