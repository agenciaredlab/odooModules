# 🚀 GUÍA DE INSTALACIÓN RÁPIDA

## Módulo: Contabilidad Colombiana Pro para Odoo 17

---

## ⚡ INSTALACIÓN EN 5 PASOS

### PASO 1: Copiar el módulo a Odoo

```bash
# Ir al directorio de addons de Odoo
cd /ruta/a/tu/odoo/addons

# Copiar el módulo
cp -r /home/user/Redlabprojects/l10n_co_accounting_pro .

# Verificar que se copió correctamente
ls -la l10n_co_accounting_pro/
```

### PASO 2: Instalar dependencias Python

```bash
# Instalar librerías necesarias
pip3 install lxml requests

# Si usas virtualenv de Odoo:
source /ruta/odoo/venv/bin/activate
pip install lxml requests
```

### PASO 3: Dar permisos correctos

```bash
# Asignar permisos al usuario de Odoo
sudo chown -R odoo:odoo /ruta/odoo/addons/l10n_co_accounting_pro
sudo chmod -R 755 /ruta/odoo/addons/l10n_co_accounting_pro
```

### PASO 4: Reiniciar Odoo

```bash
# Opción A: Si usas systemd
sudo systemctl restart odoo

# Opción B: Si ejecutas Odoo manualmente
# Detener el proceso actual y ejecutar:
/ruta/odoo/odoo-bin -c /ruta/odoo.conf
```

### PASO 5: Instalar desde la interfaz de Odoo

1. Abrir navegador: `http://tu-servidor:8069`
2. Ir a **Aplicaciones**
3. Click en "Actualizar lista de aplicaciones"
4. Buscar: **"Contabilidad Colombiana Pro"**
5. Click en **INSTALAR**

---

## 🎯 CONFIGURACIÓN INICIAL (POST-INSTALACIÓN)

### Ejecutar Asistente de Configuración

1. **Ir a:** Contabilidad Colombiana → Configuración → Asistente de Configuración

2. **PASO 1 - Información Empresa:**
   - Razón Social: `Mi Empresa S.A.S.`
   - NIT: `900123456-1`
   - Dirección, Ciudad, Teléfono
   - Régimen Tributario: `Régimen Común`
   - ☑ Agente de Retención (si aplica)

3. **PASO 2 - Configuración DIAN:**
   - ☑ Usar Facturación Electrónica
   - Resolución DIAN: `18764000000123`
   - Prefijo: `FVCO`
   - Numeración: `1` a `10000`
   - Ambiente: `Pruebas` (para empezar)
   - Software ID: (obtenido de DIAN)
   - Software Security Code: (obtenido de DIAN)
   - Test Set ID: `01`

4. **PASO 3 - Plan Único de Cuentas:**
   - Versión PUC: `Decreto 2650/1993 - Comerciantes`
   - ☑ Cargar PUC Estándar

5. **PASO 4 - Impuestos y Retenciones:**
   - ☑ Crear impuestos por defecto (IVA 19%, 5%, 0%, ICA)
   - ☑ Crear retenciones (Fuente, IVA, ICA)
   - Valor UVT: `47065` (actualizar según año)

6. **Click en FINALIZAR** ✅

---

## ✅ VERIFICACIÓN DE INSTALACIÓN

### Verificar que el menú aparece:

```
Odoo Dashboard
  └─ 📊 Contabilidad Colombiana
      ├─ Configuración
      ├─ Plan Único de Cuentas (PUC)
      ├─ Facturación Electrónica
      ├─ Retenciones
      ├─ Reportes
      └─ Maestros
```

### Verificar modelos creados:

```bash
# Desde shell de Odoo
./odoo-bin shell -c /ruta/odoo.conf

# En el shell Python:
>>> env['l10n_co.puc.class'].search_count([])
# Debe retornar 9 (las 9 clases del PUC)

>>> env['l10n_co.dian.config'].search_count([])
# Debe retornar 1 (configuración DIAN creada)
```

---

## 🔧 SOLUCIÓN DE PROBLEMAS

### Problema: El módulo no aparece en la lista

**Solución:**
```bash
# Actualizar lista de módulos con -u flag
/ruta/odoo/odoo-bin -c /ruta/odoo.conf -u all -d nombre_base_datos --stop-after-init
```

### Problema: Error al instalar

**Revisar logs:**
```bash
tail -f /var/log/odoo/odoo-server.log
```

**Errores comunes:**
- `ModuleNotFoundError: lxml` → Instalar: `pip install lxml`
- `Permission denied` → Dar permisos: `sudo chown -R odoo:odoo`
- `Missing dependency` → Verificar que `account`, `account_accountant` estén instalados

### Problema: No se ve el menú principal

**Solución:**
1. Asignar permisos al usuario:
   - Ir a: Configuración → Usuarios
   - Editar usuario
   - Agregar grupo: "Contabilidad Colombiana / Administrador"

---

## 📚 PRIMEROS PASOS DESPUÉS DE INSTALAR

### 1. Explorar el PUC

```
Contabilidad Colombiana → PUC → Subcuentas
- Ver la estructura completa
- Buscar cuentas: 110505 (Caja General)
- Crear auxiliares personalizados
```

### 2. Configurar Certificado Digital (para producción)

```
Contabilidad Colombiana → Configuración → Configuración DIAN
- Subir certificado .p12 o .pfx
- Ingresar contraseña
- Probar conexión con DIAN
```

### 3. Probar Facturación Electrónica (ambiente de pruebas)

```
Contabilidad Colombiana → Facturación Electrónica → Pruebas de Habilitación
- Generar 5 facturas de prueba automáticamente
- Enviar a DIAN
- Verificar aceptación
```

### 4. Crear Primera Factura Electrónica

```
Ventas → Facturas → Crear
- Seleccionar cliente
- ☑ Marcar "Factura Electrónica"
- Agregar líneas
- Validar
- Click en "Enviar a DIAN"
- ✅ Esperar respuesta
```

### 5. Generar Primer Reporte

```
Contabilidad Colombiana → Reportes → Reportes Financieros
- Tipo: Balance General
- Periodo: Año actual
- Nivel: Subcuenta
- Formato: PDF
- Generar
```

---

## 🎓 RECURSOS ADICIONALES

- **README completo:** `/home/user/Redlabprojects/l10n_co_accounting_pro/README.md`
- **Código fuente:** `/home/user/Redlabprojects/l10n_co_accounting_pro/`
- **Documentación DIAN:** https://www.dian.gov.co/impuestos/factura-electronica/

---

## 📞 SOPORTE

¿Problemas o dudas?
- Revisar logs: `/var/log/odoo/odoo-server.log`
- Verificar permisos de archivos
- Consultar README.md del módulo

---

**¡Listo! Tu módulo de Contabilidad Colombiana está instalado y funcionando.** 🚀

**Próximo paso:** Ejecutar el asistente de configuración inicial.
