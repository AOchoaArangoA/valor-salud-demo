# Instalación de Valor en Salud · Retina

Todo se hace con doble clic. No necesita internet ni conocimientos técnicos.

| Quiero… | Haga doble clic en… |
|---|---|
| Usar la aplicación en este PC | **Instalar en este PC** (carpeta del paquete) |
| Dejarla en un servidor para varias personas | **Instalar en servidor** (carpeta del paquete) |
| Ver el tablero | **Valor en Salud** (escritorio) · en servidor: la dirección que muestra el instalador |
| Cargar el formulario del mes | **Valor en Salud - Cargar formulario** (escritorio) |
| Quitar la aplicación | **Desinstalar Valor en Salud** (menú Inicio) |

Antes de empezar, copie la carpeta del paquete al disco del equipo (no la abra desde la USB ni desde una unidad de red). Si recibió el .zip: clic derecho → Propiedades → marque «Desbloquear» → Aceptar, y luego extraiga.

## 1. Instalación en un PC

1. Doble clic en **Instalar en este PC**. No pide permisos de administrador ni hace preguntas.
2. Espere de 3 a 5 minutos. Verá siete pasos y una verificación automática con un formulario de prueba.
3. Al final pregunta **«¿Cargar ahora el formulario del prestador?»**. Responda S y elija el archivo en la ventana que se abre (vea la sección 2).
4. El tablero se abre solo en el navegador.

Quedan dos accesos en el escritorio y en el menú Inicio:

- **Valor en Salud**: abre el tablero. Mientras está abierto queda una ventana minimizada en la barra de tareas; al cerrarla se apaga el tablero.
- **Valor en Salud - Cargar formulario**: carga un formulario nuevo.

La aplicación queda en `%LOCALAPPDATA%\ValorSalud` y los datos en `%LOCALAPPDATA%\ValorSalud\datos`.

## 2. Cargar el formulario

**La primera vez**, doble clic en **Valor en Salud - Cargar formulario**:

1. Elija el libro del formulario (`.xlsm` o `.xlsx`) en la ventana.
2. Responda tres preguntas: nombre corto del prestador (por ejemplo `imevi`), versión del formulario (Enter acepta 5.4.0) y su nombre.
3. Espere cerca de un minuto. Al terminar pregunta si abre el tablero.

La aplicación recuerda el archivo y las respuestas. **Las siguientes veces** basta con reemplazar el formulario en la misma ruta y hacer doble clic en el acceso: no pregunta nada. Si el archivo no cambió desde la última carga, avisa y no lo vuelve a procesar.

Cada carga queda guardada como una versión nueva y se puede elegir en el tablero, en «Corrida de datos». También se puede cargar desde la aplicación, en la página «Pipeline de datos».

## 3. Instalación en un servidor

1. Doble clic en **Instalar en servidor**. Windows pide permisos de administrador: acepte.
2. Responda tres preguntas (Enter acepta lo que está entre corchetes):
   - **Carpeta de instalación** (`C:\ValorSalud`).
   - **Carpeta de datos**: elija una que esté incluida en los respaldos del servidor.
   - **Carpeta donde llegará el formulario cada mes**: opcional. Si la indica, también pide el nombre corto del prestador y la versión, y el servidor carga solo el formulario nuevo cada día a las 5:30.
3. Espere de 3 a 5 minutos. Al final muestra la **dirección para los usuarios**, por ejemplo `http://servidor-retina.clinica.local:8501`. Compártala: se abre en cualquier navegador de la red interna, sin instalar nada.

Lo que deja configurado:

- Un servicio «ValorSalud» que arranca con el servidor y se reinicia si falla.
- El puerto 8501 abierto en el firewall solo para la red interna (dominio y privada).
- El acceso «Valor en Salud - Cargar formulario» en el escritorio del servidor, para cargas manuales.

**HTTPS (opcional).** Antes de instalar, copie el certificado interno en la carpeta `certificado` del paquete como `cert.pem` y `key.pem`. El instalador lo detecta y la dirección queda con `https://`.

**Carga automática desde una carpeta de red.** El servicio corre con la cuenta del sistema. Si la carpeta del formulario está en otro equipo, TICs debe dar permiso de lectura a la cuenta del servidor, o se usa una carpeta local del servidor.

**Inicio de sesión.** El acceso queda limitado a la red interna, y nombres y documentos de pacientes están ocultos por defecto. Si la Clínica exige inicio de sesión con las cuentas de Windows, vea «Opciones avanzadas».

## 4. Actualizar a una versión nueva

Con el paquete nuevo, haga doble clic en el mismo instalador que usó la primera vez y responda con las mismas carpetas. Se reemplaza la aplicación y se conservan la configuración y los datos.

## 5. Desinstalar

Menú Inicio → Valor en Salud → **Desinstalar Valor en Salud**. Quita la aplicación, el servicio, el firewall y los accesos. Los datos se conservan, salvo que responda que también se borren.

## 6. Si algo falla

| Lo que pasa | Qué hacer |
|---|---|
| Windows dice que protegió el equipo o bloquea el archivo | Clic en «Más información» → «Ejecutar de todas formas», o desbloquee el .zip antes de extraer (ver arriba) |
| «La ejecución de scripts está deshabilitada en este sistema» | Una directiva de la organización lo impide: TICs debe permitir PowerShell para esta instalación |
| El instalador de servidor no encuentra la aplicación | Copie el paquete al disco local del servidor antes de instalar (las unidades de red no se ven como administrador) |
| La verificación muestra líneas FALLA | Copie el texto de la ventana y envíelo a soporte |
| El tablero no abre en el navegador | Busque la ventana «Valor en Salud» en la barra de tareas y revise el mensaje. Si otro programa usa el puerto 8501, reinstale desde una consola con `"Instalar en este PC.bat" -Puerto 8502` |
| En servidor, los usuarios no llegan a la dirección | Revise que estén en la red interna o la VPN y que el puerto 8501 no esté bloqueado por un firewall de red |
| La carga automática no procesa el formulario | Abra el Programador de tareas → «ValorSalud - Carga diaria» → Historial. La cuenta del sistema debe poder leer la carpeta |

Para revisar una instalación en cualquier momento: abra la carpeta de instalación, escriba `cmd` en la barra de direcciones del explorador y ejecute `venv\Scripts\python.exe app\instalacion\verificar_instalacion.py`.

## 7. Para quien prepara la visita

**Un día antes**, en un equipo con internet y Python, desde la carpeta del proyecto:

```
python instalacion/preparar_paquete.py
```

Crea `paquete_ValorSalud_<fecha>` y su `.zip` (unos 130 MB). Pruébelo en un PC con Windows con **Instalar en este PC**: debe terminar con «TODO EN ORDEN» y abrir el tablero. Luego copie la carpeta y el .zip a una USB.

**Qué llevar:** la USB con el paquete, un portátil con la aplicación instalada (demostración y plan B), esta guía y la ficha técnica para TICs.

**Qué pedir al prestador:**

- Nombre corto del prestador y versión de su formulario.
- Dónde quedará el formulario cada mes (archivo o carpeta).
- Quién carga y quién consulta.
- El archivo de calidad de vida, si lo tienen, y la tabla maestra de costos diligenciada.
- Para servidor: un equipo con Windows Server, permisos de administrador durante la instalación, una carpeta de datos con respaldo y, si quieren HTTPS, el certificado interno en PEM.

## 8. Opciones avanzadas

- **Configuración** (`app\.env` en la carpeta de instalación): `VLM_UPLOAD_PIN` (PIN para cargar), `VLM_PIN_IDENTIFICACION` (PIN para ver nombres y documentos), `VLM_CARGA_HABILITADA=0` (apaga la carga desde la aplicación). Reinicie el tablero o el servicio después de cambiarla.
- **Instalación sin preguntas**: desde una consola abierta como administrador, en la carpeta del paquete: `"Instalar en servidor.bat" -SinPreguntas -Destino D:\ValorSalud -Datos E:\Datos`.
- **Carga por línea de comandos**: `cargar_formulario.ps1 -Fuente <archivo o carpeta> -Prestador <nombre> -Version 5.4.0 -Usuario <nombre> -Recordar` (en `app\instalacion`).
- **Inicio de sesión con cuentas de Windows y HTTPS por IIS**: `servidor\iis-web.config` (instrucciones dentro). En ese caso la aplicación debe escuchar solo en `127.0.0.1`.
- **Servidor Linux**: `servidor/valor-salud.service` (systemd) y `servidor/nginx-valor-salud.conf` (proxy con HTTPS, probado con la aplicación).

## 9. Datos y seguridad

- Los datos reales quedan solo en la carpeta de datos elegida. El paquete no trae datos de pacientes: el formulario de prueba es sintético y la verificación lo borra al terminar.
- Proteja la carpeta de datos con permisos de Windows y, si es posible, con cifrado de disco (BitLocker). En esta versión los resultados de cada carga se guardan sin cifrar dentro de esa carpeta.
