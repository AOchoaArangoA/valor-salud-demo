#!/usr/bin/env bash
# Instala Valor en Salud · Retina en Linux (probado en Ubuntu 24.04) con un solo comando. Consigue Python solo.
#
#   Local (este equipo, sin sudo):   bash instalacion/instalar_linux.sh
#   Servidor (servicio + carga diaria): bash instalacion/instalar_linux.sh --servidor      (pide sudo)
#   Sin tener el proyecto:            curl -fsSL https://raw.githubusercontent.com/AOchoaArangoA/valor-salud-demo/main/instalacion/instalar_linux.sh | bash -s -- --servidor
#
# Opciones: --destino DIR  --datos DIR  --formulario RUTA  --prestador NOMBRE  --version 5.4.0  --puerto 8501
#           --sin-preguntas  --rama main
set -euo pipefail

MODO="local"; DESTINO=""; DATOS=""; FORMULARIO=""; PRESTADOR=""; VERSION_FORM="5.4.0"; PUERTO=8501
SIN_PREGUNTAS=0; RAMA="main"; REPO_URL="https://github.com/AOchoaArangoA/valor-salud-demo"
ARGS_ORIGINALES=("$@")
while [ $# -gt 0 ]; do
  case "$1" in
    --servidor) MODO="servidor" ;;
    --destino) DESTINO="$2"; shift ;;
    --datos) DATOS="$2"; shift ;;
    --formulario) FORMULARIO="$2"; shift ;;
    --prestador) PRESTADOR="$2"; shift ;;
    --version) VERSION_FORM="$2"; shift ;;
    --puerto) PUERTO="$2"; shift ;;
    --sin-preguntas) SIN_PREGUNTAS=1 ;;
    --rama) RAMA="$2"; shift ;;
    -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
    *) echo "Opción desconocida: $1"; exit 1 ;;
  esac
  shift
done

verde() { printf '\033[32m%s\033[0m\n' "$*"; }
paso() { printf '\n\033[36m[%s/6] %s\033[0m\n' "$1" "$2"; }
falla() { printf '\033[31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }
preguntar() {  # preguntar "Texto" "defecto" -> responde en stdout
  local r=""
  if [ "$SIN_PREGUNTAS" = 1 ] || [ ! -r /dev/tty ]; then printf '%s' "$2"; return; fi
  if [ -n "$2" ]; then read -r -e -p "$1 [$2]: " r </dev/tty; else read -r -e -p "$1: " r </dev/tty; fi
  r="${r%\"}"; r="${r#\"}"; r="${r%\'}"; r="${r#\'}"
  printf '%s' "${r:-$2}"
}
SUDO=""
if [ "$(id -u)" != 0 ]; then
  if [ "$MODO" = "servidor" ]; then
    echo "La instalación en servidor necesita permisos de administrador: se pide la clave de sudo."
    SCRIPT="${BASH_SOURCE[0]:-}"
    if [ -z "$SCRIPT" ] || [ ! -f "$SCRIPT" ]; then
      # llegó por «curl … | bash»: no hay archivo que relanzar con sudo, se descarga a uno temporal
      SCRIPT="$(mktemp)"
      curl -fsSL "https://raw.githubusercontent.com/AOchoaArangoA/valor-salud-demo/$RAMA/instalacion/instalar_linux.sh" -o "$SCRIPT" \
        || { echo "No se pudo descargar el instalador."; exit 1; }
    fi
    exec sudo bash "$SCRIPT" "${ARGS_ORIGINALES[@]}"
  fi
  command -v sudo >/dev/null && SUDO="sudo"
fi

if [ "$MODO" = "servidor" ]; then
  DESTINO="${DESTINO:-/opt/valorsalud}"; DATOS="${DATOS:-/var/lib/valorsalud}"
else
  DESTINO="${DESTINO:-$HOME/.local/share/valorsalud}"; DATOS="${DATOS:-$DESTINO/datos}"
fi

clear 2>/dev/null || true
verde "=============================================="
verde "  Valor en Salud · Retina - Instalación ($MODO)"
verde "=============================================="
if [ "$MODO" = "servidor" ]; then
  echo "Responda o presione Enter para aceptar el valor entre corchetes."
  DESTINO="$(preguntar "Carpeta de instalación" "$DESTINO")"
  DATOS="$(preguntar "Carpeta de datos (debe tener respaldo)" "$DATOS")"
fi
if [ -z "$FORMULARIO" ] && [ "$SIN_PREGUNTAS" = 0 ]; then
  echo; echo "¿Dónde quedará el formulario del prestador cada mes? (carpeta o archivo; puede arrastrarla aquí; Enter para omitir)"
fi
for _ in 1 2 3; do
  [ -n "$FORMULARIO" ] || [ "$SIN_PREGUNTAS" = 1 ] && break
  r="$(preguntar "Ruta del formulario" "")"
  [ -z "$r" ] && break
  r="${r/#\~/$HOME}"
  if [ -e "$r" ]; then FORMULARIO="$(cd "$(dirname "$r")" && pwd)/$(basename "$r")"; break; fi
  if [ "$MODO" = "servidor" ] && [[ "$(preguntar "La carpeta $r no existe. ¿Crearla?" "S")" =~ ^[sS] ]]; then
    mkdir -p "$r"; FORMULARIO="$(cd "$r" && pwd)"; break
  fi
  echo "  No encuentro $r. Revise la ruta e intente de nuevo."
done
QUIEN="servidor"
if [ -n "$FORMULARIO" ]; then
  for _ in 1 2 3; do [ -n "$PRESTADOR" ] && break; PRESTADOR="$(preguntar "Nombre corto del prestador (p. ej. las siglas de la institución)" "")"; done
  VERSION_FORM="$(preguntar "Versión del formulario" "$VERSION_FORM")"
  [ "$MODO" = "local" ] && QUIEN="$(preguntar "Su nombre (queda registrado en cada carga)" "${USER:-usuario}")"
fi
echo
echo "  Se instala en:  $DESTINO"
echo "  Datos en:       $DATOS"
mkdir -p "$DESTINO" "$DATOS"

# ---------------------------------------------------------------- 1. Python
paso 1 "Python 3.11 o 3.12"
PY=""; USA_UV=0
for c in python3.11 python3.12; do
  if command -v "$c" >/dev/null && "$c" -c "import venv, ensurepip" 2>/dev/null; then PY="$(command -v "$c")"; break; fi
done
if [ -z "$PY" ] && command -v apt-get >/dev/null; then
  # Ubuntu 24.04 trae Python 3.12: solo falta el módulo venv
  if command -v python3.12 >/dev/null || apt-cache show python3.12-venv >/dev/null 2>&1; then
    echo "  Instalando python3.12-venv con apt…"
    $SUDO apt-get update -qq >/dev/null 2>&1 || true   # en un servidor recién instalado la lista de paquetes suele estar vacía
    $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3.12 python3.12-venv >/dev/null && PY="$(command -v python3.12 || true)"
  fi
fi
if [ -z "$PY" ]; then
  echo "  Instalando Python 3.11 con uv (sin tocar el Python del sistema)…"
  export UV_INSTALL_DIR="$DESTINO/herramientas" UV_PYTHON_INSTALL_DIR="$DESTINO/herramientas/python"
  if ! command -v uv >/dev/null && [ ! -x "$UV_INSTALL_DIR/uv" ]; then
    curl -LsSf https://astral.sh/uv/install.sh | env INSTALLER_NO_MODIFY_PATH=1 sh >/dev/null || falla "no se pudo descargar uv."
  fi
  UV="$(command -v uv || echo "$UV_INSTALL_DIR/uv")"
  "$UV" python install 3.11 >/dev/null || falla "uv no pudo instalar Python 3.11."
  PY="$("$UV" python find 3.11)"; USA_UV=1
fi
echo "  Python $("$PY" -c 'import sys; print("%d.%d.%d" % sys.version_info[:3])') listo."

# ---------------------------------------------------------------- 2. Aplicación
paso 2 "Copiando la aplicación"
# En una actualización el tablero puede estar corriendo: se detiene antes de reemplazar la aplicación
# (si no, el proceso viejo queda vivo sobre una carpeta borrada y la página se queda en blanco).
if [ "$MODO" = "servidor" ] && [ -d /run/systemd/system ]; then systemctl stop valor-salud.service 2>/dev/null || true; fi
pkill -f "$DESTINO/venv/bin/python -m streamlit" 2>/dev/null || true
FUENTE=""
DIR_SCRIPT="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || true)"
if [ -n "$DIR_SCRIPT" ] && [ -f "$DIR_SCRIPT/../requirements.txt" ] && [ -d "$DIR_SCRIPT/../dashboard" ]; then
  FUENTE="$(cd "$DIR_SCRIPT/.." && pwd)"
else
  echo "  Descargando la aplicación ($RAMA)…"
  TMPD="$(mktemp -d)"; trap 'rm -rf "$TMPD"' EXIT
  curl -fsSL "$REPO_URL/archive/refs/heads/$RAMA.zip" -o "$TMPD/app.zip" || falla "no se pudo descargar la aplicación."
  "$PY" -m zipfile -e "$TMPD/app.zip" "$TMPD" && FUENTE="$(ls -d "$TMPD"/*/ | head -1)"; FUENTE="${FUENTE%/}"
fi
APP="$DESTINO/app"
rm -rf "$APP.nuevo" && mkdir -p "$APP.nuevo/data"
for d in dashboard pipeline tools instalacion .streamlit; do cp -r "$FUENTE/$d" "$APP.nuevo/"; done
[ -d "$FUENTE/data/reference" ] && cp -r "$FUENTE/data/reference" "$APP.nuevo/data/"
cp "$FUENTE/requirements.txt" "$APP.nuevo/"
[ -f "$APP/.env" ] && cp "$APP/.env" "$APP.nuevo/.env"          # una reinstalación conserva la configuración
mkdir -p "$APP.nuevo/instalacion/prueba"
find "$FUENTE/data/raw/p2" -name "Formulario*.xls*" -exec cp {} "$APP.nuevo/instalacion/prueba/" \; 2>/dev/null || true
find "$FUENTE/data/raw/p2" -name "ecv*.xlsx" -exec cp {} "$APP.nuevo/instalacion/prueba/" \; 2>/dev/null || true
find "$APP.nuevo" -name "__pycache__" -type d -prune -exec rm -rf {} +
rm -rf "$APP" && mv "$APP.nuevo" "$APP"
echo "  Listo."

# ---------------------------------------------------------------- 3. Librerías
paso 3 "Instalando las librerías (1-3 minutos)"
VENV="$DESTINO/venv"
if [ ! -x "$VENV/bin/python" ]; then "$PY" -m venv "$VENV"; fi
"$VENV/bin/python" -m pip install -q --disable-pip-version-check -r "$APP/requirements.txt" || falla "no se pudieron instalar las librerías."
echo "  Listo."

# ---------------------------------------------------------------- 4. Configuración y formulario anclado
paso 4 "Configuración y formulario anclado"
if [ ! -f "$APP/.env" ]; then
  cat > "$APP/.env" <<EOT
# Configuración de Valor en Salud · Retina (instalación $MODO del $(date +%F))
VLM_DATA_ROOT=$DATOS
VLM_PUERTO=$PUERTO
VLM_CARGA_HABILITADA=1
VLM_EJECUCION_HABILITADA=1
# Opcionales: PIN para cargar formularios y PIN para ver nombres y documentos
# VLM_UPLOAD_PIN=
# VLM_PIN_IDENTIFICACION=
EOT
fi
ANCLADO=0
if [ -n "$FORMULARIO" ]; then
  if "$VENV/bin/python" "$APP/tools/cargar_formulario.py" --datos "$DATOS" --solo-anclar --sin-preguntas \
       --fuente "$FORMULARIO" --prestador "$PRESTADOR" --version "$VERSION_FORM" --usuario "$QUIEN"; then ANCLADO=1
  else echo "  No se pudo anclar el formulario: se elegirá en la primera carga."; fi
else
  echo "  Sin ruta del formulario: se elegirá en la primera carga."
fi

# lanzadores
cat > "$DESTINO/cargar-formulario.sh" <<EOT
#!/usr/bin/env bash
# Carga el formulario anclado y ejecuta el pipeline.
"$VENV/bin/python" "$APP/tools/cargar_formulario.py" --datos "$DATOS" "\$@"
EOT
cat > "$DESTINO/verificar.sh" <<EOT
#!/usr/bin/env bash
# Verifica la instalación con el formulario de prueba sintético (no toca los datos reales).
"$VENV/bin/python" "$APP/instalacion/verificar_instalacion.py" --prueba "$APP/instalacion/prueba" --sin-puerto "\$@"
EOT
cat > "$DESTINO/abrir-tablero.sh" <<EOT
#!/usr/bin/env bash
# Abre el tablero en el navegador; si no está corriendo, lo arranca en segundo plano.
URL="http://localhost:$PUERTO"
if ! curl -fs "\$URL/_stcore/health" >/dev/null 2>&1; then
  cd "$APP" && nohup "$VENV/bin/python" -m streamlit run dashboard/app.py --server.address 127.0.0.1 --server.port $PUERTO --server.headless true >"$DATOS/tablero.log" 2>&1 &
  for _ in \$(seq 60); do curl -fs "\$URL/_stcore/health" >/dev/null 2>&1 && break; sleep 2; done
fi
echo "Tablero: \$URL"
command -v xdg-open >/dev/null && xdg-open "\$URL" >/dev/null 2>&1 || true
EOT
cat > "$DESTINO/desinstalar.sh" <<EOT
#!/usr/bin/env bash
# Desinstala Valor en Salud. Conserva los datos ($DATOS) salvo con --borrar-datos.
set -e
[ "\$(id -u)" != 0 ] && [ -f /etc/systemd/system/valor-salud.service ] && exec sudo bash "\$0" "\$@"
if command -v systemctl >/dev/null && [ -f /etc/systemd/system/valor-salud.service ]; then
  systemctl disable --now valor-salud.service valor-salud-carga.timer 2>/dev/null || true
  rm -f /etc/systemd/system/valor-salud.service /etc/systemd/system/valor-salud-carga.service /etc/systemd/system/valor-salud-carga.timer
  systemctl daemon-reload 2>/dev/null || true
fi
command -v ufw >/dev/null && ufw delete allow $PUERTO/tcp >/dev/null 2>&1 || true
pkill -f "$VENV/bin/python -m streamlit" 2>/dev/null || true
rm -f "\$HOME/.local/share/applications/valor-salud.desktop" "\$HOME/.local/share/applications/valor-salud-cargar.desktop"
rm -rf "$APP" "$VENV" "$DESTINO/herramientas" "$DESTINO"/*.sh
[ "\${1:-}" = "--borrar-datos" ] && rm -rf "$DATOS" && echo "Datos borrados."
echo "Valor en Salud quedó desinstalado."
EOT
chmod +x "$DESTINO"/*.sh

# ---------------------------------------------------------------- 5. Servicio (servidor) o accesos (local)
URL_FINAL="http://localhost:$PUERTO"
if [ "$MODO" = "servidor" ]; then
  paso 5 "Servicio, carga diaria y firewall"
  id valorsalud >/dev/null 2>&1 || useradd --system --home-dir "$DESTINO" --shell /usr/sbin/nologin valorsalud
  chown -R valorsalud:valorsalud "$DATOS"
  [ -n "$FORMULARIO" ] && [ -d "$FORMULARIO" ] && chmod o+rx "$FORMULARIO" 2>/dev/null || true
  cat > /etc/systemd/system/valor-salud.service <<EOT
[Unit]
Description=Valor en Salud - Retina (tablero)
After=network.target

[Service]
User=valorsalud
WorkingDirectory=$APP
ExecStart=$VENV/bin/python -m streamlit run dashboard/app.py --server.address 0.0.0.0 --server.port $PUERTO --server.headless true
Restart=always
RestartSec=10
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
EOT
  cat > /etc/systemd/system/valor-salud-carga.service <<EOT
[Unit]
Description=Valor en Salud - carga del formulario anclado

[Service]
Type=oneshot
User=valorsalud
WorkingDirectory=$APP
ExecStart=$VENV/bin/python tools/cargar_formulario.py --datos $DATOS --sin-preguntas
EOT
  cat > /etc/systemd/system/valor-salud-carga.timer <<EOT
[Unit]
Description=Valor en Salud - carga diaria a las 5:30

[Timer]
OnCalendar=*-*-* 05:30:00
Persistent=true

[Install]
WantedBy=timers.target
EOT
  if [ -d /run/systemd/system ]; then
    systemctl daemon-reload
    systemctl enable valor-salud.service >/dev/null 2>&1
    systemctl restart valor-salud.service   # restart, no «--now»: en una actualización debe tomar la aplicación nueva
    [ "$ANCLADO" = 1 ] && systemctl enable --now valor-salud-carga.timer >/dev/null
    echo "  Servicio «valor-salud» activo: arranca con el servidor y se reinicia si falla."
    [ "$ANCLADO" = 1 ] && echo "  Carga diaria a las 5:30 desde $FORMULARIO (solo si hay un formulario nuevo)."
  else
    echo "  Este equipo no usa systemd (contenedor o WSL): los servicios quedaron escritos pero no activos."
    echo "  Para arrancar el tablero a mano: cd $APP && sudo -u valorsalud $VENV/bin/python -m streamlit run dashboard/app.py --server.address 0.0.0.0 --server.port $PUERTO --server.headless true"
  fi
  if command -v ufw >/dev/null && ufw status 2>/dev/null | grep -q "Status: active"; then
    ufw allow "$PUERTO/tcp" >/dev/null && echo "  Firewall (ufw): puerto $PUERTO abierto."
  fi
  IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
  URL_FINAL="http://${IP:-$(hostname)}:$PUERTO"
else
  paso 5 "Accesos"
  if [ -d "$HOME/.local/share" ]; then
    mkdir -p "$HOME/.local/share/applications"
    printf '[Desktop Entry]\nType=Application\nName=Valor en Salud\nComment=Tablero de Valor en Salud · Retina\nExec=%s\nTerminal=false\nCategories=Office;\n' \
      "$DESTINO/abrir-tablero.sh" > "$HOME/.local/share/applications/valor-salud.desktop"
    printf '[Desktop Entry]\nType=Application\nName=Valor en Salud - Cargar formulario\nExec=%s\nTerminal=true\nCategories=Office;\n' \
      "$DESTINO/cargar-formulario.sh" > "$HOME/.local/share/applications/valor-salud-cargar.desktop"
    echo "  Accesos «Valor en Salud» y «Valor en Salud - Cargar formulario» en el menú de aplicaciones."
  fi
fi

# ---------------------------------------------------------------- 6. Verificación
paso 6 "Verificando con un formulario de prueba (1-2 minutos)"
"$DESTINO/verificar.sh" --breve || echo "  La verificación encontró problemas: copie el mensaje de arriba y envíelo a soporte."

echo
verde "=============================================="
verde "  Instalación terminada"
verde "=============================================="
echo "  Tablero:            $URL_FINAL"
echo "  Cargar formulario:  $DESTINO/cargar-formulario.sh"
echo "  Verificar:          $DESTINO/verificar.sh"
echo "  Desinstalar:        $DESTINO/desinstalar.sh"
if [ "$MODO" = "local" ] && [ "$SIN_PREGUNTAS" = 0 ] && [ -r /dev/tty ]; then
  if [[ "$(preguntar "¿Cargar ahora el formulario del prestador? [S/n]" "S")" =~ ^[sS] ]]; then "$DESTINO/cargar-formulario.sh" || true; fi
  "$DESTINO/abrir-tablero.sh"
fi
