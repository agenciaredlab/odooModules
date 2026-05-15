# 🎯 Guía de Instalación Rápida - Para No Programadores

## 👋 Bienvenido

Esta guía está diseñada para personas **SIN conocimientos de programación**. 
Sigue los pasos exactamente como se indican y tendrás el módulo funcionando en minutos.

---

## 📋 Antes de Empezar

### ✅ Verifica que tengas:

1. ⬜ Odoo 17.0 instalado y funcionando
2. ⬜ Acceso al panel de administración de Odoo
3. ⬜ Conexión a Internet
4. ⬜ 10 minutos de tiempo

### ❓ ¿No tienes Odoo instalado?

Si no tienes Odoo instalado, necesitas que alguien con conocimientos técnicos te ayude a instalarlo primero.
O puedes contratar un servicio de hosting que incluya Odoo preinstalado.

---

## 🚀 Método 1: Instalación Desde Odoo (El Más Fácil) ⭐

### Paso 1: Entrar a Odoo

1. Abre tu navegador web (Chrome, Firefox, Edge, Safari)
2. Ve a la dirección de tu Odoo (ejemplo: `https://tuempresa.odoo.com`)
3. Inicia sesión con tu usuario y contraseña de administrador

### Paso 2: Ir a Aplicaciones

1. En el menú superior, haz clic en **"Aplicaciones"**
   ```
   [Inicio] [Tablero] [Aplicaciones] ← Aquí
   ```

2. Si no ves el menú, haz clic en las **tres rayitas** ☰ en la esquina superior izquierda

### Paso 3: Actualizar Lista de Aplicaciones

1. En la página de Aplicaciones, haz clic en el botón:
   ```
   📄 Actualizar Lista de Aplicaciones
   ```

2. Te pedirá confirmación, haz clic en **"Actualizar"**

3. Espera unos segundos mientras carga...

### Paso 4: Buscar el Módulo

1. En la barra de búsqueda escribe:
   ```
   Contabilidad Colombiana
   ```

2. Deberías ver una aplicación que dice:
   ```
   📊 Contabilidad Colombiana Pro
   Módulo completo de contabilidad para Colombia
   ```

### Paso 5: Instalar

1. Haz clic en el botón **"Instalar"** o **"Activar"**

2. Espera mientras se instala (puede tomar 1-2 minutos)

3. ✅ **¡Listo!** El módulo está instalado

---

## 🖥️ Método 2: Subir ZIP Manualmente

### Paso 1: Descargar el Módulo

1. Ve a: https://github.com/agenciaredlab/Redlabprojects

2. Haz clic en el botón verde **"Code"**

3. Selecciona **"Download ZIP"**

4. Guarda el archivo en tu computadora (se llamará `Redlabprojects-main.zip`)

### Paso 2: Extraer el ZIP

1. Ve a la carpeta donde descargaste el archivo

2. Haz clic derecho sobre `Redlabprojects-main.zip`

3. Selecciona **"Extraer aquí"** o **"Extract here"**

4. Se creará una carpeta llamada `Redlabprojects-main`

5. Dentro de esa carpeta, busca la carpeta: `l10n_co_accounting_pro`

### Paso 3: Subir a Odoo

⚠️ **NOTA:** Este método requiere acceso técnico al servidor. 

Si no tienes acceso al servidor, pide ayuda a:
- Tu proveedor de hosting
- El administrador de sistemas de tu empresa
- Un técnico que configure Odoo

**Instrucciones para el técnico:**

```bash
# Copiar el módulo a la carpeta de addons
cp -r l10n_co_accounting_pro /opt/odoo/addons/

# Cambiar permisos
chown -R odoo:odoo /opt/odoo/addons/l10n_co_accounting_pro

# Reiniciar Odoo
sudo systemctl restart odoo
```

Luego sigue el **Método 1** desde el **Paso 2**.

---

## 🐳 Instalación con Docker (Para VPS)

**¿Usas Docker?** → [Ver Guía Completa Docker](INSTALACION_DOCKER.md)

---

## ⚙️ Configuración Inicial (Después de Instalar)

### Paso 1: Configurar tu Empresa

1. Ve a: **Ajustes** → **Compañías** → **Tu Compañía**

2. Completa los siguientes campos:

| Campo | Ejemplo |
|-------|---------|
| **NIT** | 900123456 (sin dígito de verificación) |
| **Razón Social** | MI EMPRESA S.A.S. |
| **Dirección** | Calle 123 #45-67 |
| **Ciudad** | Bogotá |
| **Departamento** | Cundinamarca |
| **Teléfono** | +57 1 234 5678 |
| **Email** | contacto@miempresa.com |

3. Haz clic en **"Guardar"** 💾

### Paso 2: Configurar Responsabilidades Fiscales

1. En la misma página de tu compañía, busca:
   ```
   Responsabilidades Fiscales
   ```

2. Marca las que apliquen a tu empresa:
   - ☑️ Gran Contribuyente (si aplica)
   - ☑️ Autorretenedor (si aplica)
   - ☑️ Régimen Simple (si aplica)
   - ☑️ Responsable de IVA (si aplica)

3. Haz clic en **"Guardar"** 💾

### Paso 3: Configurar DIAN (Facturación Electrónica)

⚠️ **Importante:** Para esto necesitas tener:
- Certificado digital de la DIAN (.pfx o .p12)
- Resolución de facturación aprobada

**Si NO tienes estos documentos**, pide ayuda a:
- Tu contador
- Un proveedor tecnológico de DIAN
- Agencia Red Lab (contacto@redlab.com.co)

**Si SÍ tienes los documentos:**

1. Ve a: **Contabilidad** → **Configuración** → **DIAN**

2. Completa:

| Campo | Dónde conseguirlo |
|-------|-------------------|
| **URL DIAN** | Tu proveedor tecnológico te la da |
| **Certificado Digital** | Archivo .pfx de la DIAN |
| **Contraseña del Certificado** | La que creaste al generar el certificado |
| **Resolución** | Número de resolución de la DIAN |
| **Prefijo** | Ej: SETP, FV, etc. |
| **Numeración** | Rango autorizado (Ej: 1 a 5000) |

3. Haz clic en **"Guardar"** 💾

4. Haz clic en **"Probar Conexión"** para verificar

---

## 🎉 ¡Listo para Usar!

### Ahora puedes:

✅ Crear facturas electrónicas
✅ Registrar movimientos contables
✅ Ver el Plan Único de Cuentas (PUC)
✅ Generar reportes
✅ Gestionar cartera de clientes
✅ Calcular retenciones
✅ Y mucho más...

---

## 📱 ¿Dónde encuentro las funciones?

### Menú Principal

Cuando hagas clic en **"Contabilidad"** verás:

```
📊 CONTABILIDAD
├── 📄 Facturas
│   ├── Facturas de Clientes
│   ├── Facturas de Proveedores
│   └── Facturación Electrónica
├── 📚 Contabilidad
│   ├── Asientos Contables
│   ├── Plan de Cuentas (PUC)
│   └── Libros Auxiliares
├── 📊 Reportes
│   ├── Balance de Comprobación
│   ├── Estado de Resultados
│   ├── Balance General
│   └── Cartera de Clientes
├── 💰 Gestión Comercial
│   ├── Facturación Recurrente
│   ├── Comisiones
│   ├── Análisis de Rentabilidad
│   └── Proyecciones de Ventas
└── ⚙️ Configuración
    ├── DIAN
    ├── Retenciones
    └── Centros de Costos
```

---

## ❓ Preguntas Frecuentes

### ❓ ¿El módulo es gratis?

✅ **Sí**, el módulo es de código abierto y gratuito.

### ❓ ¿Necesito saber programar?

✅ **No**, está diseñado para ser usado sin conocimientos de programación.

### ❓ ¿Funciona en cualquier versión de Odoo?

⚠️ **Solo en Odoo 17.0**. Si tienes otra versión, no funcionará.

### ❓ ¿Qué pasa si algo sale mal?

📧 Escribe a: contacto@redlab.com.co
🐛 O reporta el error en: https://github.com/agenciaredlab/Redlabprojects/issues

### ❓ ¿Necesito internet para que funcione?

✅ **No después de instalado**. Solo necesitas internet para:
- Instalarlo
- Enviar facturas electrónicas a la DIAN
- Actualizar el módulo

### ❓ ¿Incluye soporte técnico?

El módulo es gratuito y no incluye soporte técnico garantizado.
Sin embargo, puedes:
- Reportar errores en GitHub
- Contratar soporte técnico con Agencia Red Lab
- Pedir ayuda en los foros de Odoo

---

## 🆘 Problemas Comunes y Soluciones

### ❌ "No encuentro el módulo en Aplicaciones"

**Solución:**
1. Verifica que hayas hecho clic en "Actualizar Lista de Aplicaciones"
2. Espera 1 minuto y recarga la página
3. Busca escribiendo "Colombia" o "Contabilidad"

### ❌ "Error al instalar el módulo"

**Soluciones:**
1. Verifica que estés usando Odoo 17.0 (no 16, ni 18)
2. Reinicia Odoo
3. Contacta a tu proveedor de hosting

### ❌ "No puedo configurar la DIAN"

**Soluciones:**
1. Verifica que tengas el certificado digital .pfx
2. Verifica que tengas la resolución de facturación
3. Contacta a tu contador
4. Contacta a tu proveedor tecnológico de DIAN

### ❌ "No veo el menú de Contabilidad"

**Soluciones:**
1. Verifica que hayas instalado el módulo
2. Cierra sesión y vuelve a entrar
3. Verifica que tu usuario tenga permisos de Contabilidad

---

## 📞 Contacto y Soporte

### 🌐 Web
https://redlab.com.co

### 📧 Email
contacto@redlab.com.co

### 🐛 Reportar Errores
https://github.com/agenciaredlab/Redlabprojects/issues

### 💬 Comunidad
https://github.com/agenciaredlab/Redlabprojects/discussions

---

## 📚 Más Documentación

- **[📖 Instalación Técnica](INSTALACION.md)** - Para desarrolladores
- **[🐳 Instalación Docker](INSTALACION_DOCKER.md)** - Para VPS
- **[⚙️ Configuración DIAN](CONFIGURACION_DIAN.md)** - Facturación electrónica
- **[👤 Manual de Usuario](MANUAL_USUARIO.md)** - Cómo usar el módulo
- **[❓ FAQ](FAQ.md)** - Más preguntas frecuentes

---

## ⭐ ¿Te fue útil esta guía?

Si esta guía te ayudó, considera:

1. ⭐ Dar una estrella en GitHub
2. 💬 Dejar un comentario
3. 🔄 Compartir con otros usuarios

---

**¡Gracias por usar Contabilidad Colombiana Pro! 🇨🇴**

**Desarrollado por Agencia Red Lab**
