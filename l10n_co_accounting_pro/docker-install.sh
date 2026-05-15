#!/bin/bash

# ============================================================================
# Script de Instalación para Módulo de Contabilidad Colombiana - Odoo Docker
# ============================================================================

# Colores para output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Configuración por defecto
DEFAULT_CONTAINER="odoo"
DEFAULT_ADDONS_PATH="/mnt/extra-addons"
MODULE_NAME="l10n_co_accounting_pro"
REPO_URL="https://github.com/agenciaredlab/Redlabprojects.git"

# Banner
function show_banner() {
    echo -e "${BLUE}"
    echo "╔═══════════════════════════════════════════════════════════╗"
    echo "║                                                           ║"
    echo "║     🇨🇴  CONTABILIDAD COLOMBIANA PRO - ODOO 17.0        ║"
    echo "║                                                           ║"
    echo "║     Script de Instalación para Docker                    ║"
    echo "║     Versión: 2.0.0                                        ║"
    echo "║                                                           ║"
    echo "╚═══════════════════════════════════════════════════════════╝"
    echo -e "${NC}"
}

# Detectar contenedor de Odoo
function detect_container() {
    echo -e "${BLUE}🔍 Buscando contenedor de Odoo...${NC}"
    
    # Buscar contenedores que contengan "odoo" en el nombre
    CONTAINERS=$(docker ps --format '{{.Names}}' | grep -i odoo)
    
    if [ -z "$CONTAINERS" ]; then
        echo -e "${RED}❌ No se encontró ningún contenedor de Odoo ejecutándose${NC}"
        echo -e "${YELLOW}💡 Asegúrate de que Odoo esté corriendo con: docker ps${NC}"
        exit 1
    fi
    
    # Si hay solo uno, usarlo
    COUNT=$(echo "$CONTAINERS" | wc -l)
    if [ "$COUNT" -eq 1 ]; then
        CONTAINER_NAME="$CONTAINERS"
        echo -e "${GREEN}✅ Contenedor detectado: $CONTAINER_NAME${NC}"
    else
        # Si hay varios, preguntar
        echo -e "${YELLOW}Se encontraron varios contenedores:${NC}"
        echo "$CONTAINERS"
        echo ""
        read -p "Ingresa el nombre del contenedor a usar: " CONTAINER_NAME
    fi
}

# Detectar ruta de addons
function detect_addons_path() {
    echo -e "${BLUE}🔍 Detectando ruta de addons...${NC}"
    
    # Intentar obtener la ruta de addons del contenedor
    ADDONS_PATH=$(docker exec $CONTAINER_NAME printenv ADDONS_PATH 2>/dev/null)
    
    if [ -z "$ADDONS_PATH" ]; then
        # Si no está definida, usar la ruta por defecto
        ADDONS_PATH=$DEFAULT_ADDONS_PATH
        echo -e "${YELLOW}⚠️  No se pudo detectar ADDONS_PATH, usando por defecto: $ADDONS_PATH${NC}"
    else
        echo -e "${GREEN}✅ Ruta de addons detectada: $ADDONS_PATH${NC}"
    fi
}

# Clonar o actualizar repositorio
function clone_or_update_repo() {
    echo -e "${BLUE}📦 Descargando módulo...${NC}"
    
    if [ -d "Redlabprojects" ]; then
        echo -e "${YELLOW}📂 Repositorio ya existe, actualizando...${NC}"
        cd Redlabprojects
        git pull origin main
        cd ..
        echo -e "${GREEN}✅ Repositorio actualizado${NC}"
    else
        echo -e "${YELLOW}📥 Clonando repositorio...${NC}"
        git clone $REPO_URL
        if [ $? -eq 0 ]; then
            echo -e "${GREEN}✅ Repositorio clonado${NC}"
        else
            echo -e "${RED}❌ Error al clonar repositorio${NC}"
            exit 1
        fi
    fi
}

# Copiar módulo al contenedor
function copy_module() {
    echo -e "${BLUE}📋 Copiando módulo al contenedor...${NC}"
    
    # Verificar que el módulo existe
    if [ ! -d "Redlabprojects/$MODULE_NAME" ]; then
        echo -e "${RED}❌ No se encontró el módulo en Redlabprojects/$MODULE_NAME${NC}"
        exit 1
    fi
    
    # Copiar al contenedor
    docker cp Redlabprojects/$MODULE_NAME $CONTAINER_NAME:$ADDONS_PATH/
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✅ Módulo copiado al contenedor${NC}"
    else
        echo -e "${RED}❌ Error al copiar módulo${NC}"
        exit 1
    fi
}

# Dar permisos correctos
function set_permissions() {
    echo -e "${BLUE}🔐 Configurando permisos...${NC}"
    
    docker exec -u root $CONTAINER_NAME chown -R odoo:odoo $ADDONS_PATH/$MODULE_NAME 2>/dev/null
    docker exec -u root $CONTAINER_NAME chmod -R 755 $ADDONS_PATH/$MODULE_NAME 2>/dev/null
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✅ Permisos configurados${NC}"
    else
        echo -e "${YELLOW}⚠️  Advertencia: No se pudieron configurar permisos (puede ser normal)${NC}"
    fi
}

# Verificar instalación
function verify_installation() {
    echo -e "${BLUE}🔍 Verificando instalación...${NC}"
    
    # Verificar que el módulo existe en el contenedor
    docker exec $CONTAINER_NAME ls -la $ADDONS_PATH/$MODULE_NAME/__manifest__.py > /dev/null 2>&1
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✅ Módulo instalado correctamente${NC}"
        return 0
    else
        echo -e "${RED}❌ Error: No se pudo verificar la instalación${NC}"
        return 1
    fi
}

# Instalar el módulo
function install_module() {
    show_banner
    
    detect_container
    detect_addons_path
    clone_or_update_repo
    copy_module
    set_permissions
    
    if verify_installation; then
        echo ""
        echo -e "${GREEN}╔═══════════════════════════════════════════════════════════╗${NC}"
        echo -e "${GREEN}║                                                           ║${NC}"
        echo -e "${GREEN}║  ✅  ¡Instalación Completada con Éxito!                  ║${NC}"
        echo -e "${GREEN}║                                                           ║${NC}"
        echo -e "${GREEN}╚═══════════════════════════════════════════════════════════╝${NC}"
        echo ""
        echo -e "${YELLOW}📝 Próximos pasos:${NC}"
        echo ""
        echo -e "  1️⃣  Reiniciar Odoo:"
        echo -e "     ${BLUE}docker restart $CONTAINER_NAME${NC}"
        echo ""
        echo -e "  2️⃣  En Odoo, ir a:"
        echo -e "     Aplicaciones → Actualizar Lista de Aplicaciones"
        echo ""
        echo -e "  3️⃣  Buscar:"
        echo -e "     \"Contabilidad Colombiana Pro\""
        echo ""
        echo -e "  4️⃣  Hacer clic en:"
        echo -e "     Instalar"
        echo ""
        echo -e "${YELLOW}💡 Tip: Puedes reiniciar ahora con:${NC}"
        echo -e "   ${BLUE}./docker-install.sh restart${NC}"
        echo ""
    else
        echo -e "${RED}❌ La instalación falló. Revisa los mensajes de error arriba.${NC}"
        exit 1
    fi
}

# Actualizar el módulo
function update_module() {
    show_banner
    echo -e "${BLUE}🔄 Actualizando módulo...${NC}"
    
    detect_container
    detect_addons_path
    clone_or_update_repo
    copy_module
    set_permissions
    
    echo -e "${GREEN}✅ Módulo actualizado${NC}"
    echo -e "${YELLOW}💡 Recuerda reiniciar Odoo: docker restart $CONTAINER_NAME${NC}"
}

# Reiniciar Odoo
function restart_odoo() {
    show_banner
    
    detect_container
    
    echo -e "${BLUE}🔄 Reiniciando Odoo...${NC}"
    docker restart $CONTAINER_NAME
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✅ Odoo reiniciado correctamente${NC}"
        echo -e "${YELLOW}⏳ Espera 30 segundos antes de acceder a Odoo${NC}"
    else
        echo -e "${RED}❌ Error al reiniciar Odoo${NC}"
        exit 1
    fi
}

# Instalar nano
function install_nano() {
    show_banner
    
    detect_container
    
    echo -e "${BLUE}📝 Instalando nano en el contenedor...${NC}"
    
    docker exec -u root $CONTAINER_NAME apt-get update -qq
    docker exec -u root $CONTAINER_NAME apt-get install -y nano
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✅ Nano instalado correctamente${NC}"
        echo -e "${YELLOW}⚠️  Nota: Nano se perderá al reiniciar el contenedor${NC}"
        echo -e "${YELLOW}💡 Para instalarlo permanentemente, ver INSTALACION_DOCKER.md${NC}"
    else
        echo -e "${RED}❌ Error al instalar nano${NC}"
    fi
}

# Ver logs
function show_logs() {
    detect_container
    
    echo -e "${BLUE}📋 Mostrando logs de Odoo (Ctrl+C para salir)...${NC}"
    docker logs -f --tail 100 $CONTAINER_NAME
}

# Entrar al contenedor
function enter_shell() {
    detect_container
    
    echo -e "${BLUE}🐳 Entrando al contenedor (escribe 'exit' para salir)...${NC}"
    docker exec -it $CONTAINER_NAME bash
}

# Verificar estado
function check_status() {
    show_banner
    
    detect_container
    detect_addons_path
    
    echo -e "${BLUE}📊 Estado del sistema:${NC}"
    echo ""
    
    # Estado del contenedor
    STATUS=$(docker inspect -f '{{.State.Status}}' $CONTAINER_NAME)
    if [ "$STATUS" == "running" ]; then
        echo -e "  Contenedor: ${GREEN}✅ Ejecutándose${NC}"
    else
        echo -e "  Contenedor: ${RED}❌ Detenido${NC}"
    fi
    
    # Verificar módulo
    docker exec $CONTAINER_NAME test -d $ADDONS_PATH/$MODULE_NAME > /dev/null 2>&1
    if [ $? -eq 0 ]; then
        echo -e "  Módulo: ${GREEN}✅ Instalado${NC}"
        
        # Mostrar archivos
        echo ""
        echo -e "${BLUE}📂 Archivos del módulo:${NC}"
        docker exec $CONTAINER_NAME ls -lh $ADDONS_PATH/$MODULE_NAME | head -20
    else
        echo -e "  Módulo: ${RED}❌ No instalado${NC}"
    fi
    
    echo ""
}

# Desinstalar módulo
function uninstall_module() {
    show_banner
    
    detect_container
    detect_addons_path
    
    echo -e "${RED}⚠️  ¡ADVERTENCIA! Esto eliminará el módulo del contenedor${NC}"
    read -p "¿Estás seguro? (si/no): " confirm
    
    if [ "$confirm" == "si" ] || [ "$confirm" == "SI" ]; then
        echo -e "${BLUE}🗑️  Eliminando módulo...${NC}"
        docker exec -u root $CONTAINER_NAME rm -rf $ADDONS_PATH/$MODULE_NAME
        echo -e "${GREEN}✅ Módulo eliminado del contenedor${NC}"
        echo -e "${YELLOW}💡 El repositorio local se mantiene en: Redlabprojects${NC}"
    else
        echo -e "${YELLOW}❌ Operación cancelada${NC}"
    fi
}

# Menú de ayuda
function show_help() {
    show_banner
    
    echo -e "${YELLOW}📖 Uso: ./docker-install.sh [comando]${NC}"
    echo ""
    echo -e "${BLUE}Comandos disponibles:${NC}"
    echo ""
    echo -e "  ${GREEN}install${NC}      - Instalar el módulo en Odoo"
    echo -e "  ${GREEN}update${NC}       - Actualizar el módulo a la última versión"
    echo -e "  ${GREEN}restart${NC}      - Reiniciar el contenedor de Odoo"
    echo -e "  ${GREEN}nano${NC}         - Instalar nano en el contenedor"
    echo -e "  ${GREEN}logs${NC}         - Ver logs de Odoo en tiempo real"
    echo -e "  ${GREEN}shell${NC}        - Entrar al contenedor (bash)"
    echo -e "  ${GREEN}status${NC}       - Ver estado del módulo y contenedor"
    echo -e "  ${GREEN}uninstall${NC}    - Desinstalar el módulo del contenedor"
    echo -e "  ${GREEN}help${NC}         - Mostrar esta ayuda"
    echo ""
    echo -e "${BLUE}Ejemplos:${NC}"
    echo ""
    echo -e "  Instalación completa:"
    echo -e "    ${YELLOW}./docker-install.sh install${NC}"
    echo -e "    ${YELLOW}./docker-install.sh restart${NC}"
    echo ""
    echo -e "  Actualizar módulo:"
    echo -e "    ${YELLOW}./docker-install.sh update${NC}"
    echo -e "    ${YELLOW}./docker-install.sh restart${NC}"
    echo ""
    echo -e "  Ver logs:"
    echo -e "    ${YELLOW}./docker-install.sh logs${NC}"
    echo ""
    echo -e "${BLUE}📚 Documentación completa:${NC}"
    echo -e "  - INSTALACION_DOCKER.md"
    echo -e "  - INSTALACION_RAPIDA.md"
    echo ""
}

# Main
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
        enter_shell
        ;;
    status)
        check_status
        ;;
    uninstall)
        uninstall_module
        ;;
    help|--help|-h|"")
        show_help
        ;;
    *)
        echo -e "${RED}❌ Comando desconocido: $1${NC}"
        echo ""
        show_help
        exit 1
        ;;
esac
