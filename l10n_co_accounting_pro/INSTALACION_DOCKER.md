# 🐳 Instalación en Docker - VPS (Hostinger y otros)

## 📋 Introducción

Esta guía es para instalar el módulo de Contabilidad Colombiana en Odoo 17.0 que corre en **Docker** en un VPS (Virtual Private Server) como Hostinger, DigitalOcean, AWS, etc.

### ✅ Antes de empezar, debes tener:

1. ⬜ Odoo 17.0 corriendo en Docker
2. ⬜ Acceso SSH al servidor
3. ⬜ Conocer el nombre de tu contenedor de Odoo
4. ⬜ 15 minutos de tiempo

---

## 🎯 Método 1: Instalación Rápida (Script Automático) ⭐

### Paso 1: Descargar el Script de Ayuda

```bash
# Conectar por SSH a tu servidor
ssh usuario@tu-servidor.com

# Descargar el script
wget https://raw.githubusercontent.com/agenciaredlab/Redlabprojects/main/l10n_co_accounting_pro/docker-install.sh

# Dar permisos de ejecución
chmod +x docker-install.sh
```

### Paso 2: Ejecutar Instalación

```bash
# Instalar el módulo
./docker-install.sh install

# El script te preguntará el nombre de tu contenedor
# Generalmente es: odoo, odoo17, odoo-web-1, etc.
```

### Paso 3: Reiniciar Odoo

```bash
# Reiniciar el contenedor
./docker-install.sh restart

# O manualmente:
docker restart nombre-contenedor-odoo
```

### Paso 4: Activar en Odoo

1. Ir a Odoo en tu navegador
2. **Aplicaciones** → **Actualizar Lista de Aplicaciones**
3. Buscar **"Contabilidad Colombiana"**
4. Hacer clic en **Instalar**

✅ **¡Listo!**

---

## 🛠️ Método 2: Instalación Manual (Paso a Paso)

### Paso 1: Conectar al Servidor

```bash
ssh usuario@tu-servidor.com
```

### Paso 2: Identificar tu Contenedor de Odoo

```bash
# Listar todos los contenedores activos
docker ps

# Busca una línea similar a:
# CONTAINER ID   IMAGE          COMMAND                  NAMES
# abc123def456   odoo:17.0      "/entrypoint.sh odoo"    odoo17
```

**Anota el NOMBRE del contenedor** (columna NAMES). 
Ejemplos comunes: `odoo`, `odoo17`, `odoo-web-1`, `odoo_web_1`

### Paso 3: Encontrar la Carpeta de Addons

```bash
# Opción A: Ver configuración del contenedor
docker inspect nombre-contenedor-odoo | grep addons

# Opción B: Entrar al contenedor y buscar
docker exec -it nombre-contenedor-odoo bash
echo $ADDONS_PATH
exit

# Usualmente la ruta es una de estas:
# /mnt/extra-addons
# /var/lib/odoo/addons
# /opt/odoo/addons
# /usr/lib/python3/dist-packages/odoo/addons
```

**Anota la ruta** de addons. La llamaremos `RUTA_ADDONS`

### Paso 4: Clonar el Módulo en el Host

```bash
# Ir a la carpeta que Docker mapea a los addons
# Generalmente está en /var/lib/docker/volumes/ o donde configuraste el volumen

# Ejemplo 1: Si usas volúmenes nombrados
cd /var/lib/docker/volumes/odoo-addons/_data

# Ejemplo 2: Si usas bind mounts
cd /opt/odoo/addons

# Ejemplo 3: Si no sabes dónde está, busca:
docker volume inspect nombre_volumen_addons

# Clonar el repositorio
git clone https://github.com/agenciaredlab/Redlabprojects.git
```

### Paso 5: Copiar el Módulo al Contenedor

```bash
# Si clonaste en el host y Docker mapea la carpeta, no necesitas copiar
# Si no, copia manualmente:

docker cp Redlabprojects/l10n_co_accounting_pro nombre-contenedor-odoo:/mnt/extra-addons/
```

### Paso 6: Dar Permisos Correctos

```bash
# Entrar al contenedor
docker exec -it nombre-contenedor-odoo bash

# Dentro del contenedor, dar permisos
chown -R odoo:odoo /mnt/extra-addons/l10n_co_accounting_pro
chmod -R 755 /mnt/extra-addons/l10n_co_accounting_pro

# Salir del contenedor
exit
```

### Paso 7: Reiniciar Odoo

```bash
# Reiniciar el contenedor
docker restart nombre-contenedor-odoo

# Verificar que inició correctamente
docker logs -f nombre-contenedor-odoo
# Presiona Ctrl+C para salir de los logs
```

### Paso 8: Activar en Odoo

1. Ir a Odoo en tu navegador
2. **Aplicaciones** → **Actualizar Lista de Aplicaciones**  
3. Buscar **"Contabilidad Colombiana"**
4. Hacer clic en **Instalar**

✅ **¡Instalación completada!**

---

## 🔧 Solución de Problemas Docker

### ❌ "No encuentro la carpeta de addons"

**Solución 1: Revisar docker-compose.yml**

```bash
# Si usas docker-compose, revisa el archivo
cat docker-compose.yml | grep volumes

# Busca una línea como:
# - ./addons:/mnt/extra-addons
# Esto significa que ./addons en el host se mapea a /mnt/extra-addons en el contenedor
```

**Solución 2: Ver volúmenes del contenedor**

```bash
docker inspect nombre-contenedor-odoo | grep -A 10 "Mounts"
```

### ❌ "Permission denied" al copiar archivos

```bash
# Ejecuta con sudo
sudo docker cp ...

# O cambia permisos después
docker exec -it nombre-contenedor-odoo chown -R odoo:odoo /mnt/extra-addons
```

### ❌ "El módulo no aparece en Aplicaciones"

**Solución:**

```bash
# 1. Verifica que el módulo está en la carpeta correcta
docker exec nombre-contenedor-odoo ls -la /mnt/extra-addons/l10n_co_accounting_pro

# 2. Verifica que el archivo __manifest__.py existe
docker exec nombre-contenedor-odoo cat /mnt/extra-addons/l10n_co_accounting_pro/__manifest__.py

# 3. Reinicia Odoo en modo actualización
docker restart nombre-contenedor-odoo

# 4. Si aún no aparece, actualiza la lista de aplicaciones con --update
docker exec nombre-contenedor-odoo odoo --update=all --stop-after-init
docker restart nombre-contenedor-odoo
```

### ❌ "Error de dependencias"

```bash
# Asegúrate de que Odoo 17.0 tiene los módulos base
docker exec nombre-contenedor-odoo odoo --addons-path=/mnt/extra-addons,/usr/lib/python3/dist-packages/odoo/addons
```

---

## 📦 Problema Específico: Instalar Nano en Docker

### Por qué Nano desaparece al reiniciar

Los contenedores de Docker son **efímeros**: cada vez que reinicias, vuelven al estado original. Por eso Nano (y cualquier paquete instalado) desaparece.

### Solución 1: Instalar Nano Permanentemente (Dockerfile)

Crea un Dockerfile personalizado:

```dockerfile
# Dockerfile
FROM odoo:17.0

# Instalar nano permanentemente
USER root
RUN apt-get update && apt-get install -y nano && rm -rf /var/lib/apt/lists/*

USER odoo
```

Construir la imagen:

```bash
docker build -t mi-odoo:17.0 .
```

Actualizar docker-compose.yml:

```yaml
services:
  web:
    image: mi-odoo:17.0  # Cambiar de odoo:17.0 a mi-odoo:17.0
```

Recrear el contenedor:

```bash
docker-compose down
docker-compose up -d
```

### Solución 2: Script de Instalación Automática

Crea un script que instale nano automáticamente al iniciar:

```bash
# Crear archivo install-nano.sh
cat > install-nano.sh << 'EOF'
#!/bin/bash
docker exec -u root nombre-contenedor-odoo apt-get update
docker exec -u root nombre-contenedor-odoo apt-get install -y nano
echo "✅ Nano instalado"
EOF

chmod +x install-nano.sh

# Ejecutar cada vez que reinicies
./install-nano.sh
```

### Solución 3: Usar el Editor Vi (Ya está instalado)

Vi/Vim viene preinstalado en casi todos los contenedores Linux.

**Comandos básicos de Vi:**

```bash
# Editar archivo
vi nombre-archivo.txt

# Modo INSERTAR (para escribir):
# Presiona la tecla: i

# Escribir o editar normalmente

# Guardar y salir:
# Presiona: Esc (tecla escape)
# Escribe: :wq
# Presiona: Enter

# Salir sin guardar:
# Presiona: Esc
# Escribe: :q!
# Presiona: Enter
```

### Solución 4: Editar Archivos desde el Host

En lugar de editar dentro del contenedor, edita en el host:

```bash
# Copiar archivo del contenedor al host
docker cp nombre-contenedor:/ruta/archivo.py ./archivo.py

# Editar en el host (con nano, vim, VSCode, etc.)
nano archivo.py

# Copiar de vuelta al contenedor
docker cp ./archivo.py nombre-contenedor:/ruta/archivo.py
```

---

## 🔄 Actualizar el Módulo

### Cuando sale una nueva versión:

```bash
# 1. Ir a la carpeta del módulo en el host
cd /ruta/donde/clonaste/Redlabprojects

# 2. Actualizar desde GitHub
git pull origin main

# 3. Si copiaste manualmente, vuelve a copiar
docker cp l10n_co_accounting_pro nombre-contenedor:/mnt/extra-addons/

# 4. Reiniciar Odoo
docker restart nombre-contenedor-odoo

# 5. En Odoo:
# Aplicaciones → Actualizar Lista → Buscar módulo → Actualizar
```

---

## 🚀 Script de Helper Completo para Docker

Guarda este script como `odoo-helper.sh`:

```bash
#!/bin/bash

# Configuración (EDITA ESTOS VALORES)
CONTAINER_NAME="odoo"  # Nombre de tu contenedor
ADDONS_PATH="/mnt/extra-addons"  # Ruta de addons en el contenedor

# Colores para output
GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m' # No Color

function install_module() {
    echo -e "${GREEN}📦 Instalando módulo...${NC}"
    
    # Clonar si no existe
    if [ ! -d "Redlabprojects" ]; then
        git clone https://github.com/agenciaredlab/Redlabprojects.git
    fi
    
    # Copiar al contenedor
    docker cp Redlabprojects/l10n_co_accounting_pro $CONTAINER_NAME:$ADDONS_PATH/
    
    # Dar permisos
    docker exec -u root $CONTAINER_NAME chown -R odoo:odoo $ADDONS_PATH/l10n_co_accounting_pro
    docker exec -u root $CONTAINER_NAME chmod -R 755 $ADDONS_PATH/l10n_co_accounting_pro
    
    echo -e "${GREEN}✅ Módulo instalado. Ahora reinicia Odoo con: ./odoo-helper.sh restart${NC}"
}

function update_module() {
    echo -e "${GREEN}🔄 Actualizando módulo...${NC}"
    
    cd Redlabprojects
    git pull origin main
    cd ..
    
    docker cp Redlabprojects/l10n_co_accounting_pro $CONTAINER_NAME:$ADDONS_PATH/
    docker exec -u root $CONTAINER_NAME chown -R odoo:odoo $ADDONS_PATH/l10n_co_accounting_pro
    
    echo -e "${GREEN}✅ Módulo actualizado${NC}"
}

function restart_odoo() {
    echo -e "${GREEN}🔄 Reiniciando Odoo...${NC}"
    docker restart $CONTAINER_NAME
    echo -e "${GREEN}✅ Odoo reiniciado${NC}"
}

function install_nano() {
    echo -e "${GREEN}📝 Instalando nano...${NC}"
    docker exec -u root $CONTAINER_NAME apt-get update
    docker exec -u root $CONTAINER_NAME apt-get install -y nano
    echo -e "${GREEN}✅ Nano instalado${NC}"
}

function show_logs() {
    echo -e "${GREEN}📋 Mostrando logs (Ctrl+C para salir)...${NC}"
    docker logs -f $CONTAINER_NAME
}

function enter_container() {
    echo -e "${GREEN}🐳 Entrando al contenedor...${NC}"
    docker exec -it $CONTAINER_NAME bash
}

function check_module() {
    echo -e "${GREEN}🔍 Verificando módulo...${NC}"
    docker exec $CONTAINER_NAME ls -la $ADDONS_PATH/l10n_co_accounting_pro
}

# Menú principal
case "$1" in
    install)
        install_module
        ;;
    update)
        update_module
        ;;
    restart)
        restart_odoo
        ;;
    nano)
        install_nano
        ;;
    logs)
        show_logs
        ;;
    shell)
        enter_container
        ;;
    check)
        check_module
        ;;
    *)
        echo "🐳 Odoo Helper - Comandos disponibles:"
        echo ""
        echo "  ./odoo-helper.sh install   - Instalar módulo"
        echo "  ./odoo-helper.sh update    - Actualizar módulo"
        echo "  ./odoo-helper.sh restart   - Reiniciar Odoo"
        echo "  ./odoo-helper.sh nano      - Instalar nano"
        echo "  ./odoo-helper.sh logs      - Ver logs"
        echo "  ./odoo-helper.sh shell     - Entrar al contenedor"
        echo "  ./odoo-helper.sh check     - Verificar módulo"
        echo ""
        echo "Ejemplo: ./odoo-helper.sh install"
        ;;
esac
```

**Uso:**

```bash
# Dar permisos
chmod +x odoo-helper.sh

# Editar el script y cambiar CONTAINER_NAME y ADDONS_PATH
nano odoo-helper.sh

# Usar:
./odoo-helper.sh install    # Instalar módulo
./odoo-helper.sh restart    # Reiniciar Odoo
./odoo-helper.sh nano       # Instalar nano
./odoo-helper.sh logs       # Ver logs
./odoo-helper.sh shell      # Entrar al contenedor
```

---

## 📋 Checklist de Instalación

- [ ] Conectado por SSH al servidor
- [ ] Identificado nombre del contenedor de Odoo
- [ ] Identificada ruta de addons
- [ ] Clonado el repositorio
- [ ] Copiado módulo al contenedor
- [ ] Dados permisos correctos
- [ ] Reiniciado Odoo
- [ ] Actualizada lista de aplicaciones en Odoo
- [ ] Instalado el módulo desde interfaz
- [ ] Configurada compañía
- [ ] Configurada DIAN (si aplica)
- [ ] ✅ ¡Todo funcionando!

---

## 🆘 Soporte

### ¿Necesitas ayuda?

- 📧 Email: contacto@redlab.com.co
- 🐛 GitHub Issues: https://github.com/agenciaredlab/Redlabprojects/issues
- 💬 Discusiones: https://github.com/agenciaredlab/Redlabprojects/discussions

---

## 📚 Más Documentación

- **[📖 Instalación General](INSTALACION.md)**
- **[🎯 Guía Rápida](INSTALACION_RAPIDA.md)**
- **[⚙️ Configuración DIAN](CONFIGURACION_DIAN.md)**
- **[👤 Manual de Usuario](MANUAL_USUARIO.md)**

---

**¡Gracias por usar Contabilidad Colombiana Pro con Docker! 🐳🇨🇴**
