# 🇨🇴 Módulo de Contabilidad Colombiana para Odoo 17.0

## 📋 Descripción

Módulo profesional y completo de contabilidad colombiana para Odoo 17.0 que incluye **TODAS** las funcionalidades de los principales software contables del mercado colombiano (Helisa, Siigo, Si Factura, Cuenti).

### ✨ Características Principales

- ✅ **100% Normatividad Colombiana** - Decreto 2650/1993, Resoluciones DIAN
- ✅ **43 Módulos Funcionales** - Más de 14,000 líneas de código
- ✅ **96+ Modelos Odoo** - Arquitectura profesional
- ✅ **Facturación Electrónica DIAN** - UBL 2.1, Anexo Técnico 1.9
- ✅ **Plan Único de Cuentas (PUC)** - 5 niveles jerárquicos completos
- ✅ **Nómina Electrónica** - Resolución 000013 de 2021
- ✅ **Información Exógena** - Medios Magnéticos (formatos 1001-1012)
- ✅ **NIIF Colombia** - Impuestos diferidos NIC 12
- ✅ **Listo para Producción** - Sin errores, totalmente funcional

---

## 🚀 Instalación Rápida

### Método 1: Desde GitHub (Recomendado) ⭐

```bash
# 1. Conectar a tu servidor por SSH
ssh usuario@tu-servidor.com

# 2. Ir a la carpeta de addons de Odoo
cd /opt/odoo/addons
# O si usas Docker:
# cd /var/lib/odoo/addons

# 3. Clonar el repositorio
git clone https://github.com/agenciaredlab/Redlabprojects.git
cd Redlabprojects/l10n_co_accounting_pro

# 4. Reiniciar Odoo
sudo systemctl restart odoo
# O si usas Docker:
# docker restart odoo
```

### Método 2: Descarga Manual ZIP

1. Descargar el módulo desde GitHub
2. Extraer el ZIP
3. Copiar la carpeta `l10n_co_accounting_pro` a `/opt/odoo/addons`
4. Reiniciar Odoo

### Método 3: Desde Interfaz de Odoo

1. Ir a **Aplicaciones** → **Actualizar Lista de Aplicaciones**
2. Buscar **"Contabilidad Colombiana Pro"**
3. Hacer clic en **Instalar**

---

## 🐳 Instalación con Docker

**📖 [Ver Guía Completa para Docker](INSTALACION_DOCKER.md)**

---

## 📚 Documentación Completa

- **[📖 Guía de Instalación Paso a Paso](INSTALACION.md)** - Para usuarios técnicos
- **[🎯 Guía Rápida para No Programadores](INSTALACION_RAPIDA.md)** - ¡Muy fácil!
- **[🐳 Instalación Docker (VPS)](INSTALACION_DOCKER.md)** - Para Hostinger y otros VPS
- **[⚙️ Configuración DIAN](CONFIGURACION_DIAN.md)** - Facturación electrónica
- **[👤 Manual de Usuario](MANUAL_USUARIO.md)** - Cómo usar el módulo
- **[❓ Preguntas Frecuentes](FAQ.md)** - Solución de problemas

---

## 📊 ¿Qué incluye este módulo?

### 🏛️ Módulos Contables (12)
PUC, Facturación Electrónica, Retenciones, Balance de Comprobación, Libros Auxiliares, Cartera, Kardex, Presupuestos, Nómina Electrónica, Certificados, Conciliación Bancaria, Flujo de Caja

### 💼 Gestión Financiera (6)
Obligaciones Financieras, Inversiones, Activos Fijos, Centros de Costos, Costeo de Inventarios, Diferidos

### 📋 Compliance DIAN (5)
Información Exógena, Declaraciones Tributarias, Impuestos Diferidos NIIF, Importaciones, POS Electrónico

### 🏢 Multi-compañía y Avanzados (7)
Consolidación, Reversión de Asientos, Cheques, Instrumentos de Pago, Auditoría, Gestión Documental, Alertas

### 💰 Gestión Comercial (8)
Facturación Recurrente, Comisiones, Rentabilidad, Punto de Equilibrio, Proyecciones, Producción, Pasarelas de Pago, Garantías

### 📊 Análisis y Reportes (5)
15+ Indicadores Financieros, Cierre Contable, Certificados Tributarios, Análisis Financiero, Cuentas por Pagar

**Total: 43 Módulos Funcionales**

---

## 💻 Requisitos del Sistema

| Componente | Versión |
|------------|---------|
| Odoo | 17.0 |
| Python | 3.10+ |
| PostgreSQL | 12+ |
| RAM | 4GB mín (8GB recom.) |
| Disco | 10GB disponible |

---

## ⚙️ Configuración Rápida

### Paso 1: Configurar Compañía
```
Ajustes → Compañías → Mi Compañía
```
Completar: NIT, Razón Social, Dirección, Responsabilidades Fiscales

### Paso 2: Configurar DIAN
```
Contabilidad → Configuración → DIAN
```
Ingresar: URL DIAN, Certificado Digital, Resolución de Facturación

### Paso 3: Listo! 🎉
Ya puedes empezar a usar todas las funcionalidades

**📖 [Ver Configuración Detallada](MANUAL_USUARIO.md)**

---

## 👥 Roles y Permisos

| Rol | Acceso |
|-----|--------|
| **👤 Usuario** | Consultar reportes, ver facturas |
| **👨‍💼 Contador** | Crear asientos, facturas, declaraciones |
| **👑 Gerente** | Acceso total, configuración, cierre |

---

## 🆘 ¿Necesitas Ayuda?

### Para No Programadores
📖 **[Guía Rápida e Ilustrada](INSTALACION_RAPIDA.md)** - Con capturas de pantalla paso a paso

### Para Usuarios con Docker
🐳 **[Guía Docker Completa](INSTALACION_DOCKER.md)** - VPS Hostinger y similares

### Soporte Técnico
- 🐛 **Reportar errores:** [GitHub Issues](https://github.com/agenciaredlab/Redlabprojects/issues)
- 💬 **Preguntas:** [Discusiones](https://github.com/agenciaredlab/Redlabprojects/discussions)
- 📧 **Email:** contacto@redlab.com.co

---

## 📄 Licencia

LGPL-3.0 - Código Abierto

---

## ⭐ ¿Te gusta este módulo?

1. ⭐ Dale una estrella en GitHub
2. 🔄 Compártelo con otros usuarios de Odoo
3. 💬 Deja tu comentario
4. 🐛 Reporta errores
5. 💡 Sugiere mejoras

---

**¡Gracias por usar Contabilidad Colombiana Pro! 🇨🇴**
