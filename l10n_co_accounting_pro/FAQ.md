# ❓ Preguntas Frecuentes (FAQ)

## 📋 General

### ❓ ¿El módulo es gratis?

✅ **Sí**, es completamente gratuito y de código abierto bajo licencia LGPL-3.0.

### ❓ ¿Funciona en Odoo 16 o 18?

❌ **No**, este módulo está diseñado específicamente para **Odoo 17.0**. No es compatible con versiones anteriores ni posteriores.

### ❓ ¿Necesito saber programar para usarlo?

✅ **No**, el módulo está diseñado para ser usado sin conocimientos de programación.
📖 Ver: [Guía para No Programadores](INSTALACION_RAPIDA.md)

### ❓ ¿Incluye soporte técnico?

⚠️ El módulo es gratuito y **no incluye soporte técnico garantizado**.

**Opciones de soporte:**
- 🐛 Reportar errores en [GitHub Issues](https://github.com/agenciaredlab/Redlabprojects/issues) (gratis)
- 💬 Preguntar en [Discussions](https://github.com/agenciaredlab/Redlabprojects/discussions) (gratis)
- 💼 Contratar soporte profesional con Agencia Red Lab (contacto@redlab.com.co)

---

## 🚀 Instalación

### ❓ ¿Cómo instalo el módulo?

**Depende de tu configuración:**

- **Odoo en servidor normal** → [Guía de Instalación](INSTALACION.md)
- **Odoo en Docker/VPS** → [Guía Docker](INSTALACION_DOCKER.md)
- **No sé programar** → [Guía Rápida](INSTALACION_RAPIDA.md)

### ❓ "No encuentro el módulo en Aplicaciones"

**Soluciones:**

1. ✅ Actualizar lista de aplicaciones:
   ```
   Aplicaciones → Actualizar Lista de Aplicaciones
   ```

2. ✅ Verificar que el módulo esté en la carpeta addons:
   ```bash
   ls /opt/odoo/addons/l10n_co_accounting_pro
   ```

3. ✅ Reiniciar Odoo:
   ```bash
   sudo systemctl restart odoo
   # O en Docker:
   docker restart nombre-contenedor
   ```

4. ✅ Buscar con diferentes términos:
   - "Contabilidad Colombiana"
   - "Colombia"
   - "l10n_co"

### ❓ "Error al instalar: dependencias faltantes"

**Causa:** Faltan módulos base de Odoo.

**Solución:**

1. Verificar que Odoo 17.0 esté completo:
   ```bash
   # Verificar versión
   odoo --version
   ```

2. Instalar módulos base:
   - `account` - Contabilidad
   - `account_accountant` - Contabilidad Avanzada
   - `l10n_co` - Localización Colombiana Base

3. Si el error persiste, reinstalar Odoo 17.0

---

## 🐳 Docker

### ❓ ¿Cómo instalo en Docker?

📖 **[Ver Guía Completa Docker](INSTALACION_DOCKER.md)**

**Resumen rápido:**

```bash
# Descargar script
wget https://raw.githubusercontent.com/agenciaredlab/Redlabprojects/main/l10n_co_accounting_pro/docker-install.sh
chmod +x docker-install.sh

# Instalar
./docker-install.sh install

# Reiniciar
./docker-install.sh restart
```

### ❓ ¿Por qué Nano desaparece al reiniciar el contenedor?

**Causa:** Los contenedores Docker son efímeros. Al reiniciar, vuelven al estado original.

**Soluciones:**

1. **Usar Vi** (ya instalado):
   ```bash
   vi archivo.txt
   ```

2. **Script automático para instalar Nano:**
   ```bash
   ./docker-install.sh nano
   ```

3. **Editar archivos desde el host:**
   ```bash
   docker cp contenedor:/ruta/archivo.py ./archivo.py
   nano archivo.py
   docker cp ./archivo.py contenedor:/ruta/archivo.py
   ```

4. **Instalación permanente:**
   📖 Ver: [Guía Docker - Instalar Nano Permanentemente](INSTALACION_DOCKER.md#problema-espec%C3%ADfico-instalar-nano-en-docker)

### ❓ ¿Dónde está la carpeta de addons en Docker?

**Rutas comunes:**

- `/mnt/extra-addons` (más común)
- `/var/lib/odoo/addons`
- `/opt/odoo/addons`
- `/usr/lib/python3/dist-packages/odoo/addons`

**Cómo encontrarla:**

```bash
# Método 1
docker inspect nombre-contenedor | grep addons

# Método 2
docker exec nombre-contenedor printenv ADDONS_PATH

# Método 3 (entrar al contenedor)
docker exec -it nombre-contenedor bash
echo $ADDONS_PATH
```

---

## ⚙️ Configuración

### ❓ ¿Cómo configuro la facturación electrónica DIAN?

📖 **[Ver Guía Completa DIAN](CONFIGURACION_DIAN.md)**

**Requisitos previos:**

1. ✅ Certificado digital de la DIAN (.pfx o .p12)
2. ✅ Resolución de facturación aprobada
3. ✅ Proveedor tecnológico habilitado

**Configuración básica:**

```
Contabilidad → Configuración → DIAN

Completar:
- URL DIAN (proveedor tecnológico)
- Certificado Digital
- Contraseña del certificado
- Resolución de facturación
- Prefijo y numeración
```

### ❓ ¿Qué es el PUC?

**PUC** = Plan Único de Cuentas

Es el catálogo de cuentas contables estándar en Colombia, definido por el Decreto 2650/1993.

**El módulo incluye:**
- ✅ PUC completo con 5 niveles
- ✅ Todas las cuentas del decreto
- ✅ Posibilidad de crear cuentas auxiliares

### ❓ ¿Cómo asigno permisos a usuarios?

**Hay 3 roles:**

1. **👤 Usuario** - Solo consultar
2. **👨‍💼 Contador** - Crear y modificar
3. **👑 Gerente** - Acceso total

**Asignar roles:**

```
Ajustes → Usuarios → [Seleccionar Usuario]
→ Pestaña "Derechos de Acceso"
→ Contabilidad Colombiana Pro
→ Seleccionar Rol
→ Guardar
```

---

## 🐛 Errores Comunes

### ❌ "ModuleNotFoundError: No module named 'l10n_co_accounting_pro'"

**Causa:** El módulo no está en la carpeta de addons o Odoo no lo encuentra.

**Soluciones:**

1. Verificar que el módulo esté en addons:
   ```bash
   ls /opt/odoo/addons/l10n_co_accounting_pro/__manifest__.py
   ```

2. Verificar permisos:
   ```bash
   sudo chown -R odoo:odoo /opt/odoo/addons/l10n_co_accounting_pro
   ```

3. Agregar ruta en configuración de Odoo:
   ```bash
   # Editar /etc/odoo/odoo.conf
   addons_path = /opt/odoo/addons,/ruta/al/modulo
   ```

4. Reiniciar Odoo:
   ```bash
   sudo systemctl restart odoo
   ```

### ❌ "Error loading module: Invalid XML"

**Causa:** Archivo XML corrupto o mal formateado.

**Solución:**

1. Descargar nuevamente el módulo:
   ```bash
   cd /opt/odoo/addons
   rm -rf l10n_co_accounting_pro
   git clone https://github.com/agenciaredlab/Redlabprojects.git
   cd Redlabprojects/l10n_co_accounting_pro
   ```

2. Reiniciar Odoo

### ❌ "Permission denied"

**Causa:** Odoo no tiene permisos para leer el módulo.

**Solución:**

```bash
sudo chown -R odoo:odoo /opt/odoo/addons/l10n_co_accounting_pro
sudo chmod -R 755 /opt/odoo/addons/l10n_co_accounting_pro
sudo systemctl restart odoo
```

### ❌ "Database postgres doesn't exist"

**Causa:** Error de base de datos.

**Solución:**

Este error es de PostgreSQL, no del módulo. Verifica que PostgreSQL esté corriendo:

```bash
sudo systemctl status postgresql
sudo systemctl start postgresql
```

---

## 💼 Funcionalidades

### ❓ ¿El módulo calcula retenciones automáticamente?

✅ **Sí**, calcula automáticamente:

- Retención en la Fuente (Renta)
- Retención de IVA
- Retención de ICA
- Retención de Timbre (si aplica)

Basándose en:
- UVT (Unidad de Valor Tributario)
- Conceptos de retención configurados
- Base sujeta a retención

### ❓ ¿Puedo generar certificados de retención?

✅ **Sí**, el módulo incluye:

- Certificado de Ingresos y Retenciones
- Certificado Formato 220 DIAN
- Generación individual o masiva
- Exportación a PDF

### ❓ ¿Soporta nómina electrónica?

✅ **Sí**, incluye:

- Generación de XML de nómina
- CUNE (Código Único de Nómina Electrónica)
- Resolución 000013 de 2021
- Integración con DIAN

### ❓ ¿Puedo hacer consolidación de varias empresas?

✅ **Sí**, el módulo soporta:

- Multi-compañía
- Consolidación financiera
- 3 métodos: Total, Proporcional, Participación
- Eliminaciones intercompañía
- Estados financieros consolidados

### ❓ ¿Incluye análisis de rentabilidad?

✅ **Sí**, incluye análisis por:

- Producto
- Categoría de producto
- Cliente
- Vendedor
- Región
- Línea de negocio

Con cálculo automático de:
- Ingresos
- Costos
- Utilidad
- Margen de utilidad %

---

## 🔄 Actualizaciones

### ❓ ¿Cómo actualizo el módulo?

**Método 1: Con Git**

```bash
cd /opt/odoo/addons/Redlabprojects
git pull origin main
sudo systemctl restart odoo
```

**Método 2: Docker**

```bash
./docker-install.sh update
./docker-install.sh restart
```

**Método 3: Manual**

1. Descargar nueva versión de GitHub
2. Reemplazar carpeta `l10n_co_accounting_pro`
3. Reiniciar Odoo
4. En Odoo: Aplicaciones → Buscar módulo → Actualizar

### ❓ ¿Cómo sé qué versión tengo?

**Método 1: En Odoo**

```
Aplicaciones → Buscar "Contabilidad Colombiana"
→ Ver número de versión
```

**Método 2: Ver __manifest__.py**

```bash
cat /opt/odoo/addons/l10n_co_accounting_pro/__manifest__.py | grep version
```

---

## 💰 Comercial

### ❓ ¿Puedo usar este módulo comercialmente?

✅ **Sí**, la licencia LGPL-3.0 permite uso comercial.

**Debes:**
- Mantener la licencia
- Compartir modificaciones bajo la misma licencia
- Dar crédito a los autores originales

### ❓ ¿Puedo modificar el módulo?

✅ **Sí**, puedes modificarlo libremente.

**Requisitos:**
- Documentar los cambios
- Compartir el código modificado si distribuyes
- Mantener la licencia LGPL-3.0

### ❓ ¿Puedo revender el módulo?

✅ **Sí**, pero:

- Debes incluir el código fuente
- Debes mencionar que es código abierto
- No puedes cambiar la licencia
- Debes dar crédito a los autores originales

### ❓ ¿Ofrecen servicios de personalización?

✅ **Sí**, Agencia Red Lab ofrece:

- Personalización del módulo
- Nuevas funcionalidades
- Soporte técnico
- Capacitación
- Instalación y configuración

📧 **Contacto:** contacto@redlab.com.co

---

## 🌐 Compatibilidad

### ❓ ¿Funciona con Odoo Community?

✅ **Sí**, compatible con Odoo Community Edition 17.0

### ❓ ¿Funciona con Odoo Enterprise?

✅ **Sí**, compatible con Odoo Enterprise Edition 17.0

### ❓ ¿Funciona en Windows?

⚠️ **Sí, pero no recomendado**.

Odoo funciona mejor en Linux. Si usas Windows:
- Usar Docker Desktop
- Usar WSL2 (Windows Subsystem for Linux)
- Considerar usar un VPS Linux

### ❓ ¿Funciona en la nube?

✅ **Sí**, funciona en:

- Odoo.sh (servicio oficial de Odoo)
- AWS, Google Cloud, Azure
- VPS (Hostinger, DigitalOcean, Linode, etc.)
- Cualquier servidor con Odoo 17.0

---

## 📞 Soporte

### ❓ ¿Dónde puedo obtener ayuda?

**Soporte Gratuito:**
- 🐛 [GitHub Issues](https://github.com/agenciaredlab/Redlabprojects/issues) - Reportar errores
- 💬 [GitHub Discussions](https://github.com/agenciaredlab/Redlabprojects/discussions) - Preguntas
- 📚 [Documentación](https://github.com/agenciaredlab/Redlabprojects) - Guías y tutoriales

**Soporte Profesional:**
- 📧 Email: contacto@redlab.com.co
- 🌐 Web: https://redlab.com.co

### ❓ ¿Cómo reporto un error?

1. Ve a: https://github.com/agenciaredlab/Redlabprojects/issues
2. Haz clic en "New Issue"
3. Describe el error incluyendo:
   - Versión de Odoo
   - Pasos para reproducirlo
   - Mensaje de error
   - Capturas de pantalla
   - Logs (si aplica)

### ❓ ¿Cuánto tardan en responder?

⚠️ El soporte gratuito es **basado en la comunidad** y no tiene tiempos garantizados.

Para soporte con SLA (tiempos garantizados), contrata soporte profesional.

---

## 📚 Más Información

- **[📖 Instalación General](INSTALACION.md)**
- **[🎯 Guía Rápida](INSTALACION_RAPIDA.md)**
- **[🐳 Instalación Docker](INSTALACION_DOCKER.md)**
- **[⚙️ Configuración DIAN](CONFIGURACION_DIAN.md)**
- **[👤 Manual de Usuario](MANUAL_USUARIO.md)**
- **[📂 README](README.md)**

---

**¿Tu pregunta no está aquí?** 💬 Pregunta en [Discussions](https://github.com/agenciaredlab/Redlabprojects/discussions)

**¡Gracias por usar Contabilidad Colombiana Pro! 🇨🇴**
