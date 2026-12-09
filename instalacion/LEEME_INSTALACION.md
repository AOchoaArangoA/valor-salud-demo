# Instalación de Valor en Salud · Retina

Guía para instalar la aplicación en el equipo de un prestador, cargar su formulario y, si se requiere, dejarla en un servidor propio. Todo funciona sin internet desde el paquete.

## 1. Qué llevar a la reunión

| Llevar | Para qué |
|---|---|
| USB con el paquete `paquete_ValorSalud_<fecha>` (carpeta y .zip) | Instalar sin internet: trae la aplicación, las librerías, Python y un formulario de prueba |
| Portátil con el mismo paquete y la app abierta | Plan B si el equipo del prestador no permite instalar; demostración |
| Esta guía y la ficha técnica para TICs | Requisitos del servidor y respuestas técnicas |
| Huella del paquete (`SHA256SUMS.txt`) | Comprobar que el paquete llegó completo |

Información que hay que pedirle al prestador ese día:

- Nombre corto del prestador (por ejemplo `imevi`) y versión de su formulario.
- Dónde quedará el formulario cada mes: archivo o carpeta (local o compartida). Esa ruta se «ancla».
- Quién carga el formulario y quién consulta el tablero.
- El archivo de calidad de vida (ECV), si lo tienen, y la tabla maestra de costos diligenciada.
- Para servidor: cuenta de servicio, carpeta de datos con respaldo, certificado interno, nombre en el DNS interno y grupo del directorio con los usuarios autorizados.

Decisiones para tomar con ellos: PIN para cargar formularios y PIN para ver nombres y documentos.

## 2. Antes de la reunión

1. En un equipo con internet y Python, desde la carpeta del proyecto:
   ```
   python instalacion/preparar_paquete.py
   ```
   Crea `paquete_ValorSalud_<fecha>` y su `.zip` (unos 120 MB). Con `--sin-python` no incluye el instalador de Python.
2. Pruebe el paquete en un PC con Windows: `INSTALAR.bat -Destino C:\ValorSaludPrueba`. Al final debe decir «TODO EN ORDEN».
3. Copie la carpeta y el .zip a la USB.

## 3. Instalación local (un PC)

No necesita permisos de administrador ni internet.

1. Copie la carpeta del paquete al equipo (por ejemplo al escritorio). Si copió el .zip: clic derecho → Propiedades → «Desbloquear» antes de extraer.
2. Doble clic en `INSTALAR.bat`. Por defecto instala en `C:\ValorSalud` y deja los datos en `C:\ValorSalud\datos`. Para otras rutas, desde una consola en la carpeta del paquete:
   ```
   INSTALAR.bat -Destino D:\ValorSalud -Datos E:\DatosValorSalud -Prestador imevi
   ```
3. El instalador usa Python 3.11 o 3.12 si ya está; si no, instala el del paquete solo para este usuario y dentro de la carpeta destino. Luego instala las librerías, crea la configuración (`app\.env`) y los accesos del escritorio.
4. Al final verifica la instalación con el formulario de prueba sintético en una carpeta temporal: no deja datos de prueba.

Quedan dos accesos en el escritorio:

- **Valor en Salud - Tablero**: abre la aplicación en el navegador (`http://localhost:8501`). Cerrar la ventana negra la detiene.
- **Valor en Salud - Cargar formulario**: carga el formulario y ejecuta el pipeline.

## 4. Anclar el formulario y ejecutar el pipeline

La primera vez, indique la fuente y los datos del prestador con `-Recordar`:

```
powershell -ExecutionPolicy Bypass -File C:\ValorSalud\cargar_formulario.ps1 -Fuente "\\servidor\compartida\Formularios" -Prestador imevi -Version 5.4.0 -Usuario "Nombre Apellido" -Recordar
```

- `-Fuente` puede ser el libro (`.xlsm`/`.xlsx`) o una carpeta: en una carpeta se toma el libro más reciente.
- Con `-Recordar` la fuente queda guardada en `<datos>\fuente_formulario.json`. Las siguientes cargas son doble clic en «Cargar formulario», sin parámetros.
- Si el mismo archivo ya se cargó, no se vuelve a procesar (`-Forzar` lo carga de nuevo).
- Opcionales: `-Ecv <archivo>` (calidad de vida) y `-Costos <archivo>` (tabla de costos aparte; sin ella se usa la hoja `maestra_costos` del formulario).
- `-Mostrar` muestra la fuente anclada.

Cada carga queda como una versión nueva en `<datos>\raw` y `<datos>\processed`, con su log en `<datos>\logs`. El tablero la muestra en «Corrida de datos». También se puede cargar desde la página «Pipeline de datos» de la aplicación.

## 5. Servidor propio

### Windows Server + IIS

1. Instale con `INSTALAR.bat -Destino C:\ValorSalud -Datos <carpeta de datos con respaldo> -SinAccesosEnEscritorio`.
2. En PowerShell como administrador, registre el servicio con la cuenta de servicio:
   ```
   powershell -ExecutionPolicy Bypass -File C:\ValorSalud\app\instalacion\servidor\instalar_servicio.ps1 -Destino C:\ValorSalud -Cuenta "DOMINIO\svc_valorsalud"
   ```
   Queda una tarea «ValorSalud» que arranca con el equipo, se reinicia si falla y escucha solo en `127.0.0.1:8501`. Dé a la cuenta lectura en `C:\ValorSalud` y lectura y escritura en la carpeta de datos.
3. Publique con IIS usando `servidor\iis-web.config` (instrucciones dentro del archivo): WebSocket Protocol, URL Rewrite y ARR con `preserveHostHeader`, HTTPS y autenticación de Windows restringida a un grupo.
4. Para la carga mensual, programe «Cargar formulario» con la fuente anclada en el Programador de tareas, o cárguelo desde la página «Pipeline de datos».

`instalar_servicio.ps1 -Quitar` retira el servicio. `-EnRed` lo expone en la red sin HTTPS: solo para pruebas.

### Linux + Nginx

```
sudo mkdir -p /opt/valorsalud && sudo cp -r app /opt/valorsalud/
cd /opt/valorsalud && sudo python3.11 -m venv venv && sudo venv/bin/pip install -r app/requirements.txt
echo "VLM_DATA_ROOT=/srv/valorsalud/datos" | sudo tee app/.env
```

Luego `servidor/valor-salud.service` (systemd) y `servidor/nginx-valor-salud.conf` (proxy con HTTPS y WebSockets). Las instrucciones están dentro de cada archivo.

## 6. Actualizar a una versión nueva

Arme un paquete nuevo y ejecute `INSTALAR.bat` con el mismo `-Destino`. Se reemplaza la aplicación y se conservan la configuración (`app\.env`) y los datos. En servidor, detenga antes el servicio (`Stop-ScheduledTask ValorSalud`) y arránquelo al terminar.

## 7. Solución de problemas

| Síntoma | Qué hacer |
|---|---|
| Windows bloquea el `.bat` o pide confirmar | Desbloquee el .zip antes de extraer (Propiedades → Desbloquear) o ejecute `Unblock-File` sobre la carpeta |
| «la ejecución de scripts está deshabilitada» | Use siempre los `.bat` o `powershell -ExecutionPolicy Bypass -File …`. Si una directiva de grupo lo impide, TICs debe autorizarlo |
| La página carga en blanco detrás de IIS o Nginx | Faltan WebSockets o el encabezado Host: revise `preserveHostHeader` (IIS) o las líneas `Upgrade`/`Connection`/`Host` (Nginx) |
| «Puerto 8501 ocupado» | La aplicación ya está abierta, o use otro puerto: `INSTALAR.bat -Puerto 8502` |
| «Hay otra carga en proceso» | Espere a que termine la otra carga; un bloqueo de más de 30 minutos se libera solo |
| La verificación marca FALLA en una librería | Reinstale con el paquete completo (carpeta `wheels\`) |
| Revisar una instalación | `C:\ValorSalud\venv\Scripts\python.exe C:\ValorSalud\app\instalacion\verificar_instalacion.py` |

## 8. Datos y seguridad

- Los datos reales quedan solo en la carpeta de datos del prestador. El paquete no trae datos de pacientes: el formulario de prueba es sintético.
- Nombres y documentos están ocultos por defecto; con `VLM_PIN_IDENTIFICACION` en `app\.env` se muestran solo con PIN.
- La carga de formularios se puede proteger con `VLM_UPLOAD_PIN` o apagar con `VLM_CARGA_HABILITADA=0`.
- Proteja la carpeta de datos con permisos de Windows (solo la cuenta de servicio y los administradores) y, si es posible, con cifrado de disco (BitLocker). En esta versión los resultados de cada carga se guardan sin cifrar dentro de esa carpeta.
