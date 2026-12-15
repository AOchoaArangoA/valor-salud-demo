#!/usr/bin/env bash
# Prueba de punta a punta del instalador Linux en modo servidor, en un Ubuntu real con systemd (GitHub Actions).
# Usa el mismo comando de una línea que recibe el prestador, ejecutado por un usuario normal (pide sudo solo).
set -u
RAMA="$1"; RES="$2"; mkdir -p "$RES"
RESUMEN="$RES/resumen.txt"; FALLAS=0
anotar() { if [ "$1" = 0 ]; then echo "OK     $2" | tee -a "$RESUMEN"; else echo "FALLA  $2" | tee -a "$RESUMEN"; FALLAS=$((FALLAS+1)); fi; }
nota() { echo "$*" | tee -a "$RESUMEN"; }
esperar_http() { for _ in $(seq "$2"); do curl -fs "$1" >/dev/null 2>&1 && return 0; sleep 2; done; return 1; }
entregas() { sudo find /var/lib/valorsalud/processed/prueba -mindepth 1 -maxdepth 1 -type d 2>/dev/null | wc -l; }
carga() { sudo systemctl start valor-salud-carga.service; }   # Type=oneshot: espera a que termine

nota "Equipo de prueba: $(. /etc/os-release; echo "$PRETTY_NAME"), systemd $(systemctl --version | head -1 | awk '{print $2}'), usuario $(whoami)"
nota "Python del sistema: $(python3 --version 2>&1)"
nota ""
sudo mkdir -p /srv/formularios

# ---------------------------------------------------------------- 1. Instalación con el comando de una línea
URL="https://raw.githubusercontent.com/AOchoaArangoA/valor-salud-demo/$RAMA/instalacion/instalar_linux.sh"
T0=$(date +%s)
curl -fsSL "$URL" | bash -s -- --servidor --rama "$RAMA" --sin-preguntas --formulario /srv/formularios --prestador prueba > "$RES/1_instalar.txt" 2>&1
COD=$?; MIN=$(( ($(date +%s) - T0) / 60 ))
cat "$RES/1_instalar.txt"
anotar $COD "El comando de una línea instala como servidor sin errores (~$MIN min, código $COD)"
grep -q "TODO EN ORDEN" "$RES/1_instalar.txt"; anotar $? "La verificación del instalador dice TODO EN ORDEN"
! grep -qE "ERROR|Traceback" "$RES/1_instalar.txt"; anotar $? "Sin mensajes de error en la salida del instalador"

# ---------------------------------------------------------------- 2. Lo que deja instalado
id valorsalud >/dev/null 2>&1; anotar $? "Usuario de servicio 'valorsalud' creado"
[ "$(stat -c %U /var/lib/valorsalud)" = valorsalud ]; anotar $? "La carpeta de datos /var/lib/valorsalud pertenece a valorsalud"
systemctl is-enabled --quiet valor-salud.service; anotar $? "Servicio 'valor-salud' habilitado al arrancar el equipo"
systemctl is-active --quiet valor-salud.service; anotar $? "Servicio 'valor-salud' activo"
[ "$(systemctl show -p User --value valor-salud.service)" = valorsalud ]; anotar $? "El servicio corre con el usuario valorsalud (sin privilegios)"
systemctl is-enabled --quiet valor-salud-carga.timer; anotar $? "Carga diaria (valor-salud-carga.timer, 5:30) habilitada"
nota "       próxima carga: $(systemctl show -p NextElapseUSecRealtime --value valor-salud-carga.timer)"
[ -x /opt/valorsalud/desinstalar.sh ] && [ -x /opt/valorsalud/verificar.sh ] && [ -x /opt/valorsalud/cargar-formulario.sh ]
anotar $? "Archivos de apoyo: cargar-formulario.sh, verificar.sh, desinstalar.sh"

# ---------------------------------------------------------------- 3. El tablero responde
esperar_http http://localhost:8501/_stcore/health 90; anotar $? "El tablero responde en http://localhost:8501"
IP=$(hostname -I | awk '{print $1}'); echo "$IP" > "$RES/ip.txt"
esperar_http "http://$IP:8501/" 15; anotar $? "El tablero responde por la IP del equipo (http://$IP:8501), como lo vería otro PC"

# ---------------------------------------------------------------- 4. Carga del formulario
A=$(entregas); carga; R=$?
[ $R = 0 ] && [ "$(entregas)" = "$A" ]; anotar $? "Carga diaria con la carpeta vacía: termina bien y no procesa nada"
sudo cp data/raw/p2/v5.4.0_2026-10-27/Formulario_sintetico.xlsx /srv/formularios/
carga; R=$?
[ $R = 0 ] && [ "$(entregas)" = "$((A+1))" ]; anotar $? "Llega un formulario: la carga diaria lo procesa como valorsalud (entregas: $(entregas))"
carga; [ "$(entregas)" = "$((A+1))" ]; anotar $? "El mismo formulario no se procesa dos veces"
sudo journalctl -u valor-salud-carga.service --no-pager > "$RES/2_carga_diaria.txt" 2>&1

# ---------------------------------------------------------------- 5. Lanzadores
sudo -u valorsalud /opt/valorsalud/verificar.sh > "$RES/3_verificar.txt" 2>&1
grep -q "TODO EN ORDEN" "$RES/3_verificar.txt" && ! grep -q FALLA "$RES/3_verificar.txt"; anotar $? "verificar.sh dice TODO EN ORDEN"
sudo -u valorsalud /opt/valorsalud/cargar-formulario.sh --sin-preguntas > "$RES/4_cargar.txt" 2>&1
grep -q "ya se carg" "$RES/4_cargar.txt"; anotar $? "cargar-formulario.sh reconoce que el formulario ya estaba cargado"

# ---------------------------------------------------------------- 6. Reinicio y caída
sudo systemctl restart valor-salud.service
esperar_http http://localhost:8501/_stcore/health 90; anotar $? "El servicio se reinicia y vuelve a responder"
sudo pkill -9 -f "streamlit run dashboard/app.py"; sleep 15
esperar_http http://localhost:8501/_stcore/health 90; anotar $? "Si el proceso se cae, systemd lo levanta solo (Restart=always)"

# ---------------------------------------------------------------- 7. Actualización (el mismo comando otra vez)
HENV=$(sudo sha256sum /opt/valorsalud/app/.env | cut -d' ' -f1); E=$(entregas)
curl -fsSL "$URL" | bash -s -- --servidor --rama "$RAMA" --sin-preguntas --formulario /srv/formularios --prestador prueba > "$RES/5_reinstalar.txt" 2>&1
anotar $? "Reinstalar encima (actualización) termina sin errores"
grep -q "TODO EN ORDEN" "$RES/5_reinstalar.txt"; anotar $? "La actualización dice TODO EN ORDEN"
[ "$(sudo sha256sum /opt/valorsalud/app/.env | cut -d' ' -f1)" = "$HENV" ]; anotar $? "La actualización conserva la configuración (.env)"
[ "$(entregas)" = "$E" ]; anotar $? "La actualización conserva los datos cargados ($E entrega)"
esperar_http http://localhost:8501/_stcore/health 90; anotar $? "El tablero vuelve a responder después de actualizar"
exit $FALLAS
