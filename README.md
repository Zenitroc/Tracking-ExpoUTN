# ExpoUTN Hand Tracking

Aplicacion Python independiente que usa una webcam y la punta del dedo indice
para mover el cursor real del sistema. No realiza clicks ni modifica el sitio.

## Instalacion

Se recomienda Python 3.11 de 64 bits. En PowerShell (sin necesidad de activar
scripts, por lo que funciona incluso con una politica de ejecucion restrictiva):

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Uso

1. Abrir el sitio en Chrome y activar pantalla completa con `F11`.
2. Ejecutar `.\.venv\Scripts\python.exe hand_cursor.py`.
3. Mantener el indice dentro del rectangulo central durante 500 ms.
4. Volver a enfocar Chrome. PyAutoGUI envia movimiento normal del mouse.

Para ejecutarlo desde Git Bash:

```bash
./.venv/Scripts/python.exe ./hand_cursor.py
```

No usar `py hand_cursor.py`: en este equipo ejecuta Python 3.14 global en vez
del Python 3.11 del entorno virtual.

La ventana de camara debe tener el foco para sus controles:

- `q`: salir.
- `p`: pausar o reanudar el movimiento.
- `d`: ocultar o mostrar landmarks, zona activa y textos. La imagen permanece
  visible para que OpenCV pueda seguir recibiendo el teclado.

Las constantes configurables estan al comienzo de `hand_cursor.py`. Para probar
sin mover el cursor, usar `MOVE_MOUSE_ENABLED = False`. Cambiar `CAMERA_INDEX`
para elegir otra camara o `MIRROR_CAMERA` si el movimiento resulta invertido.

El programa observa hasta dos manos, prioriza inicialmente la mas centrada y
exige presencia continua durante `LOCK_DELAY_MS`. Con un usuario activo sigue
la muneca mas cercana a su ultima posicion. Al perderla, el mouse se detiene de
inmediato y el control se libera despues de `LOST_TIMEOUT_MS`.

La deteccion esta aislada del mapeo y la salida del mouse, facilitando reemplazar
MediaPipe mas adelante por seguimiento de guante, pulsera u objeto de color.
