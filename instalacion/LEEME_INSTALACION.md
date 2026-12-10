# Instalación de Valor en Salud · Retina

En Windows todo se hace con doble clic, sin internet ni conocimientos técnicos. En Linux, con un solo comando (sección 3.1).

| Quiero… | Haga doble clic en… |
|---|---|
| Usar la aplicación en este PC | **Instalar en este PC** (carpeta del paquete) |
| Dejarla en un servidor para varias personas | **Instalar en servidor** (carpeta del paquete) |
| Ver el tablero | **Valor en Salud** (escritorio) · en servidor: la dirección que muestra el instalador |
| Cargar el formulario del mes | **Valor en Salud - Cargar formulario** (escritorio) |
| Comprobar que todo funciona | **Verificar instalación** (menú Inicio → Valor en Salud) |
| Probar todo antes de una visita | Sección 9 de esta guía |
| Quitar la aplicación | **Desinstalar Valor en Salud** (menú Inicio → Valor en Salud) |
| Instalar en Linux (Ubuntu) | Un solo comando: sección 3.1 |

Antes de empezar, copie la carpeta del paquete al disco del equipo: no la abra desde la USB ni desde una unidad de red. Si recibió el .zip: clic derecho → Propiedades → marque «Desbloquear» → Aceptar, y luego extraiga.

## 1. Instalación en un PC

1. Doble clic en **Instalar en este PC**. No pide permisos de administrador.
2. Le pregunta **dónde quedará el formulario del prestador cada mes**. Escriba la ruta de la carpeta (o del archivo), o arrástrela a la ventana y presione Enter. Luego confirme el nombre corto del prestador (por ejemplo, las siglas de la institución), la versión del formulario (Enter acepta 5.4.0) y su nombre. Si deja la ruta vacía, el archivo se elige en la primera carga.
3. Espere de 3 a 5 minutos. Verá siete pasos y una verificación automática con un formulario de prueba sintético.
4. Al final pregunta **«¿Cargar ahora el formulario del prestador?»**. Con la ruta anclada, la carga no pregunta nada más.
5. El tablero se abre solo en el navegador.

Quedan dos accesos en el escritorio y en el menú Inicio:

- **Valor en Salud** abre el tablero. Mientras está abierto, queda una ventana minimizada en la barra de tareas; al cerrarla, el tablero se apaga.
- **Valor en Salud - Cargar formulario** carga el formulario.

La aplicación queda en `%LOCALAPPDATA%\ValorSalud` y los datos en `%LOCALAPPDATA%\ValorSalud\datos`.

## 2. Cargar el formulario

Reemplace el formulario en la ruta anclada y haga doble clic en **Valor en Salud - Cargar formulario**:

- Si la ruta es una carpeta, se usa el libro (`.xlsm` o `.xlsx`) más reciente que haya en ella.
- La carga tarda cerca de un minuto. Al terminar pregunta si abre el tablero.
- Si el archivo no cambió desde la última carga, avisa y no lo vuelve a procesar.
- Si no se ancló una ruta al instalar, la primera carga abre una ventana para elegir el archivo, hace tres preguntas y las recuerda.

Cada carga queda guardada como una versión nueva y se puede elegir en el tablero, en «Corrida de datos». También se puede cargar desde la aplicación, en la página «Pipeline de datos».

## 3. Instalación en un servidor

1. Doble clic en **Instalar en servidor**. Windows pide permisos de administrador: acepte.
2. Responda las preguntas. Enter acepta lo que está entre corchetes:
   - **Carpeta de instalación** (`C:\ValorSalud`).
   - **Carpeta de datos**: elija una que esté incluida en los respaldos del servidor.
   - **Ruta del formulario**: la carpeta donde el prestador dejará el formulario cada mes. Si no existe, el instalador ofrece crearla. Luego pide el nombre corto del prestador y la versión.
3. Espere de 3 a 5 minutos. Al final muestra la **dirección para los usuarios**, por ejemplo `http://servidor-retina.clinica.local:8501`. Compártala: se abre en cualquier navegador de la red interna, sin instalar nada.

Lo que deja configurado:

- Un servicio «ValorSalud» que arranca con el servidor y se reinicia si falla.
- El puerto 8501 abierto en el firewall de Windows solo para la red interna (perfiles dominio y privado).
- Con la ruta anclada, una **carga automática todos los días a las 5:30**: si hay un formulario nuevo en la carpeta, lo procesa; si no, no hace nada.
- El acceso «Valor en Salud - Cargar formulario» en el escritorio del servidor, para cargas manuales.

**HTTPS (opcional).** Antes de instalar, copie el certificado interno en la carpeta `certificado` del paquete como `cert.pem` y `key.pem` (la clave sin contraseña). El instalador lo detecta y la dirección queda con `https://`.

**Inicio de sesión.** El acceso queda limitado a la red interna, y los nombres y documentos de pacientes están ocultos por defecto. Si la Clínica exige inicio de sesión con las cuentas de Windows, vea «Opciones avanzadas».

### 3.1 Servidor o PC con Linux (Ubuntu)

Un solo comando, en una terminal con internet. El instalador consigue Python solo (no hay que instalar nada antes), descarga la aplicación, pregunta la ruta del formulario y el prestador, deja todo funcionando y lo verifica.

Servidor (servicio que arranca con el equipo y carga diaria a las 5:30; pide la clave de sudo):

```bash
curl -fsSL https://raw.githubusercontent.com/AOchoaArangoA/valor-salud-demo/main/instalacion/instalar_linux.sh | bash -s -- --servidor
```

Solo para este equipo (sin sudo):

```bash
curl -fsSL https://raw.githubusercontent.com/AOchoaArangoA/valor-salud-demo/main/instalacion/instalar_linux.sh | bash
```

Si ya tiene el proyecto descargado, desde su carpeta: `bash instalacion/instalar_linux.sh` (o con `--servidor`).

Qué deja:

| | Servidor | Este equipo |
|---|---|---|
| Aplicación | `/opt/valorsalud` | `~/.local/share/valorsalud` |
| Datos (con respaldo) | `/var/lib/valorsalud` | `~/.local/share/valorsalud/datos` |
| Tablero | `http://<IP del servidor>:8501`, servicio `valor-salud` | menú de aplicaciones → **Valor en Salud** |
| Cargar formulario | automática a las 5:30 (temporizador `valor-salud-carga.timer`) o `/opt/valorsalud/cargar-formulario.sh` | menú → **Valor en Salud - Cargar formulario** |
| Verificar / desinstalar | `verificar.sh` y `desinstalar.sh` en la carpeta de la aplicación | igual |

En el servidor la aplicación corre con un usuario propio sin privilegios (`valorsalud`), que debe poder leer la carpeta del formulario. Si `ufw` está activo, el instalador abre el puerto 8501. Para ver el estado: `systemctl status valor-salud`; para ver la última carga: `journalctl -u valor-salud-carga`.

Para actualizar, vuelva a ejecutar el mismo comando: reemplaza la aplicación y conserva la configuración, la ruta anclada y los datos.

## 4. Pruebas mínimas después de instalar

Toman unos 10 minutos. Si alguna no da el resultado esperado, copie el mensaje de la ventana y envíelo a soporte.

| # | Prueba | Resultado esperado |
|---|---|---|
| 1 | Menú Inicio → Valor en Salud → **Verificar instalación** | Termina con «TODO EN ORDEN» |
| 2 | Doble clic en **Valor en Salud** | Se abre el navegador en `http://localhost:8501`; arriba a la izquierda se ve «Período de la información» |
| 3 | Doble clic en **Valor en Salud - Cargar formulario** | Termina con «LISTO» y el número de paciente-ojo reingreso |
| 4 | En el tablero, barra lateral → **Corrida de datos** | Aparece el prestador con la fecha de hoy y la Visión ejecutiva muestra cifras |
| 5 | Abrir **Seguimiento de aplicaciones**, **Análisis exploratorio de la BEV** y **Completitud de datos** | Las tres páginas cargan sin mensajes de error |
| 6 | En Seguimiento de aplicaciones → Visor de pacientes, buscar un paciente | Aparecen la línea de tiempo y la tabla de aplicaciones |
| 7 | Volver a hacer doble clic en **Cargar formulario** sin cambiar el archivo | Avisa «Este mismo archivo ya se cargó» y no lo procesa de nuevo |
| 8 | Cerrar la ventana minimizada «Valor en Salud» y volver a abrir el acceso | El tablero se apaga y vuelve a abrir |

En servidor, además:

| # | Prueba | Resultado esperado |
|---|---|---|
| 9 | Desde otro PC de la red, abrir la dirección que mostró el instalador | Se ve el tablero |
| 10 | Reiniciar el servidor y, sin iniciar sesión, abrir la dirección desde otro PC | El tablero responde (el servicio arranca solo) |
| 11 | Copiar un formulario nuevo en la carpeta anclada. En el Programador de tareas, clic derecho en «ValorSalud - Carga diaria» → Ejecutar. Esperar dos minutos | En el tablero aparece una corrida nueva con la fecha de hoy |

## 5. Requisitos para el equipo de TI

| | PC local | Servidor |
|---|---|---|
| Sistema operativo | Windows 10 u 11 de 64 bits | Windows Server 2016 o posterior, 64 bits (recomendado 2019 o 2022), o Linux Ubuntu 22.04/24.04 (otras distribuciones con systemd también sirven) |
| Procesador y memoria | 2 núcleos y 4 GB de RAM (recomendado 8 GB) | 2 vCPU y 4 GB de RAM (recomendado 4 vCPU y 8 GB) |
| Disco | 1 GB libre para la aplicación, más los datos | 1 GB para la aplicación; para datos, unos 10 MB por cada carga mensual (10 GB alcanzan para años) |
| Permisos para instalar | Usuario normal, sin administrador | Administrador solo durante la instalación |
| PowerShell | Permitir ejecutar los `.bat` y PowerShell 5.1 (no bloqueados por AppLocker o directivas de grupo) | Igual |
| Antivirus | Permitir `python.exe` dentro de la carpeta de instalación | Igual |
| Red | Ninguna: todo queda en el equipo | Puerto TCP **8501** entrante desde la red interna, también en los firewalls de red. Nombre en el DNS interno (opcional) |
| Internet | No se necesita (el paquete trae todo) | Windows: no se necesita. Linux: solo durante la instalación (GitHub, PyPI y los repositorios de Ubuntu) |
| Formulario en carpeta de red | La cuenta del usuario debe poder leerla | La cuenta del equipo servidor (`DOMINIO\SERVIDOR$`) debe tener lectura en la carpeta |
| Respaldo | Recomendado: la carpeta de datos | Obligatorio: incluir la carpeta de datos en los respaldos |
| Navegador de los usuarios | Chrome o Edge actualizados | Chrome o Edge actualizados, en cualquier equipo de la red interna |
| HTTPS | No aplica | Opcional: certificado interno en formato PEM (`cert.pem` y `key.pem` sin contraseña) |

No requiere base de datos, licencias ni conexión a internet. Consumo medido con un prestador de prueba de unos 2.300 paciente-ojo: cada carga tarda alrededor de un minuto y usa unos 260 MB de memoria; la aplicación usa unos 360 MB con tres usuarios a la vez.

En el servidor, la aplicación corre como un servicio del sistema (cuenta SYSTEM) que escucha en el puerto 8501 de todas las interfaces, con HTTP o HTTPS.

## 6. Actualizar a una versión nueva

Con el paquete nuevo, haga doble clic en el mismo instalador que usó la primera vez y responda con las mismas carpetas. Se reemplaza la aplicación y se conservan la configuración, la ruta anclada y los datos.

## 7. Desinstalar

Menú Inicio → Valor en Salud → **Desinstalar Valor en Salud**. Quita la aplicación, el servicio, la regla del firewall y los accesos. Los datos se conservan, salvo que responda que también se borren.

## 8. Si algo falla

| Lo que pasa | Qué hacer |
|---|---|
| Windows dice que protegió el equipo o bloquea el archivo | Clic en «Más información» → «Ejecutar de todas formas», o desbloquee el .zip antes de extraer (ver arriba) |
| «La ejecución de scripts está deshabilitada en este sistema» | Una directiva de la organización lo impide: TI debe permitir PowerShell para esta instalación |
| El instalador de servidor no encuentra la aplicación | Copie el paquete al disco local del servidor antes de instalar (las unidades de red no se ven como administrador) |
| «No encuentro la ruta» al anclar el formulario | Revise que la carpeta exista y que tenga permiso para abrirla; puede arrastrarla a la ventana para no escribirla |
| La verificación muestra líneas FALLA | Copie el texto de la ventana y envíelo a soporte |
| El tablero no abre en el navegador | Busque la ventana «Valor en Salud» en la barra de tareas y revise el mensaje. Si otro programa usa el puerto 8501, reinstale desde una consola con `"Instalar en este PC.bat" -Puerto 8502` |
| En servidor, los usuarios no llegan a la dirección | Revise que estén en la red interna o la VPN y que el puerto 8501 no esté bloqueado por un firewall de red |
| La carga automática no procesa el formulario | Programador de tareas → «ValorSalud - Carga diaria» → Historial. El servidor debe poder leer la carpeta del formulario |

## 9. Para quien prepara la visita: armar el paquete y probarlo

### 9.1 Armar el paquete (una vez, en su PC con internet)

1. Descargue el proyecto: `https://github.com/AOchoaArangoA/valor-salud-demo/archive/refs/heads/main.zip`, y extráigalo.
2. En la carpeta extraída, haga doble clic en **Armar paquete.bat**.

No necesita tener Python: si no lo encuentra, lo instala solo (primero con winget, si no con el instalador oficial de python.org), sin pedir administrador. En unos minutos crea `paquete_ValorSalud_<fecha>` y su `.zip` (unos 130 MB) en esa misma carpeta y la abre.

El paquete trae su propio instalador de Python, así que el equipo del prestador tampoco necesita Python ni internet. Si por alguna razón falta, el instalador intenta winget y luego python.org antes de rendirse.

### 9.2 Probar la instalación local en su PC

1. Abra `paquete_ValorSalud_<fecha>` y haga doble clic en **Instalar en este PC**.
2. Cuando pregunte la ruta del formulario, use la carpeta `prueba` del paquete (trae un formulario sintético). Prestador: `prueba`.
3. Haga las pruebas mínimas de la sección 4.
4. Al terminar, desinstale desde el menú Inicio (responda «s» para borrar también los datos de prueba).

No toca nada fuera de `%LOCALAPPDATA%\ValorSalud` ni necesita permisos de administrador.

### 9.3 Probar la instalación en servidor sin un servidor: Windows Sandbox

Windows Sandbox es un Windows limpio y desechable que corre dentro de su PC: al cerrarlo se borra todo. Viene con Windows 10 y 11 Pro, Enterprise y Education.

1. Actívelo una sola vez: menú Inicio → «Activar o desactivar las características de Windows» → marque **Espacio aislado de Windows** (Windows Sandbox) → Aceptar → reinicie.
2. En el paquete, abra la carpeta `sandbox` y haga doble clic en **Probar en Windows Sandbox**. Se abre el Sandbox con el paquete en `C:\paquete`.
3. Dentro del Sandbox, doble clic en **Instalar en servidor**. Como ruta del formulario escriba `C:\paquete\prueba` y como prestador `prueba`.
4. Haga las pruebas mínimas de la sección 4:
   - La prueba 9 (otro PC): dentro del Sandbox ejecute `ipconfig`, y desde el navegador de su PC abra `http://<esa IP>:8501`. Si su red no lo permite, ábralo con el navegador dentro del Sandbox.
   - La prueba 10 (reinicio) no se puede hacer en el Sandbox: en su lugar, en el Programador de tareas, finalice la tarea «ValorSalud» y vuelva a ejecutarla.
   - La prueba 11 (carga diaria) sí se puede hacer.
5. Cierre la ventana del Sandbox: todo se borra.

**Sin Windows Sandbox** (Windows Home): instale en modo servidor en su propio PC, haga las pruebas y desinstale después desde el menú Inicio (quita el servicio y la regla del firewall). Otra opción, más lenta, es una máquina virtual con Windows Server de evaluación (gratuita por 180 días) en Hyper-V o VirtualBox.

### 9.4 Qué llevar y qué pedir

**Qué llevar:** la USB con el paquete probado, un portátil con la aplicación instalada (para la demostración y como plan B) y esta guía.

**Qué pedir al prestador:** el nombre corto del prestador y la versión de su formulario; la carpeta donde dejará el formulario cada mes; quién carga y quién consulta; el archivo de calidad de vida, si lo tienen, y la tabla maestra de costos diligenciada. Para servidor, además, los requisitos de la sección 5.

## 10. Opciones avanzadas

- **Configuración** (`app\.env` en la carpeta de instalación): `VLM_UPLOAD_PIN` (PIN para cargar), `VLM_PIN_IDENTIFICACION` (PIN para ver nombres y documentos), `VLM_CARGA_HABILITADA=0` (apaga la carga desde la aplicación). Reinicie el tablero o el servicio después de cambiarla.
- **Cambiar la ruta anclada**: en una consola en la carpeta de instalación, `venv\Scripts\python.exe app\tools\cargar_formulario.py --fuente <nueva ruta> --solo-anclar --recordar` (cambia la ruta sin cargar nada).
- **Instalación sin preguntas**: desde una consola abierta como administrador, en la carpeta del paquete: `"Instalar en servidor.bat" -SinPreguntas -Destino D:\ValorSalud -Datos E:\Datos -Formulario \\equipo\Formularios -Prestador prestador1`.
- **Inicio de sesión con cuentas de Windows y HTTPS por IIS**: `servidor\iis-web.config` (instrucciones dentro). En ese caso la aplicación debe escuchar solo en `127.0.0.1`.
- **Servidor Linux**: ver sección 3.1. Opciones del instalador: `--destino`, `--datos`, `--formulario`, `--prestador`, `--version`, `--puerto`, `--sin-preguntas`. Para HTTPS, `servidor/nginx-valor-salud.conf` (proxy probado con la aplicación).

## 11. Datos y seguridad

- Los datos reales quedan solo en la carpeta de datos elegida. El paquete no trae datos de pacientes: el formulario de prueba es sintético y la verificación lo procesa en una carpeta temporal que borra al terminar.
- Proteja la carpeta de datos con permisos de Windows y, si es posible, con cifrado de disco (BitLocker). En esta versión los resultados de cada carga se guardan sin cifrar dentro de esa carpeta.
