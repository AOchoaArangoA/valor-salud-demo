#!/usr/bin/env bash
# Segunda parte: desinstalar (como lo haría TI: el script pide sudo solo).
set -u
RES="$1"; RESUMEN="$RES/resumen.txt"; FALLAS=0
anotar() { if [ "$1" = 0 ]; then echo "OK     $2" | tee -a "$RESUMEN"; else echo "FALLA  $2" | tee -a "$RESUMEN"; FALLAS=$((FALLAS+1)); fi; }
/opt/valorsalud/desinstalar.sh > "$RES/6_desinstalar.txt" 2>&1; anotar $? "desinstalar.sh termina sin errores"
sleep 3
! systemctl list-unit-files | grep -q "^valor-salud"; anotar $? "Desinstalar quita el servicio y la carga diaria"
! curl -fs http://localhost:8501/_stcore/health >/dev/null 2>&1; anotar $? "Después de desinstalar el tablero ya no responde"
[ ! -d /opt/valorsalud/app ] && [ ! -d /opt/valorsalud/venv ]; anotar $? "Desinstalar borra la aplicación"
[ "$(sudo find /var/lib/valorsalud/processed/prueba -mindepth 1 -maxdepth 1 -type d 2>/dev/null | wc -l)" -ge 1 ]; anotar $? "Desinstalar conserva los datos (/var/lib/valorsalud)"
exit $FALLAS
