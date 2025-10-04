## Requisitos previos

Antes de levantar la topología asegurate de tener instalado Mininet y xterm:
```bash
sudo apt-get update
sudo apt-get install mininet xterm
```
*(xterm se utilizará para abrir ventanas separadas por host (ej. h1, h2, hs))*

## Levantar la topología

Ejecutar el script de topología:

```bash
sudo python3 topology.py
```

**Parámetros opcionales:**

- ```--clients N``` → cantidad de clientes a crear (por defecto = 3).

- ```--info``` → muestra la configuración detallada de interfaces y colas al levantar la red.

**Ejemplos:**

```bash
# Topología con 3 clientes (default)
sudo python3 topology.py

# Topología con 5 clientes
sudo python3 topology.py --clients 5

# Topología con info de red al iniciar
sudo python3 topology.py --info
```

### 🖧 Topología generada

- Un switch s1 en modo bridge.

- N clientes h1 ... hN conectados a s1.

- Un servidor hs conectado a s1.

- El enlace hs–s1 tiene un 10% de pérdida de paquetes aplicada en hs-eth0.

<p align="center">
  <img src="lib/img/topology.png" alt="Topologia" width="300"/>
</p>

### Direcciones IP

- `h1` → 10.0.0.1  
- `h2` → 10.0.0.2  
- `h3` → 10.0.0.3  
- ...  
- `hs` (servidor) → 10.0.0.254  

### Validación de IPs

Para confirmar que cada host tiene su IP:

Desde el CLI de Mininet:

```bash
mininet> dump
```

Ejemplo:

```bash
h1: h1-eth0:10.0.0.1
h2: h2-eth0:10.0.0.2
hs: hs-eth0:10.0.0.254
```

Desde una xterm de un host:

```bash
ifconfig
```

*En h1 deberías ver 10.0.0.1, en hs deberías ver 10.0.0.254*

## Ejecución de servidor y clientes

Una vez levantada la topología y estando en el CLI de Mininet (`mininet>`):

### 1. Iniciar el servidor

```bash
# En la ventana del host servidor (hs):
hs python3 start-server -H 10.0.0.254 -p 5000
```

Esto deja corriendo el servidor en el puerto 5000, listo para recibir conexiones de los clientes.

### 2. Subir un archivo (upload) desde un cliente

```bash
# Desde un cliente cualquiera (ejemplo: h1, IP 10.0.0.1):
h1 python3 upload -H 10.0.0.254 -p 5000 -s ./archivo.txt -n archivo.txt
```

- `-s ./archivo.txt` → ruta del archivo a subir.

- `-n archivo.txt` → nombre con el que se guardará en el servidor.

### 3. Descargar un archivo (download) desde otro cliente

```bash
# Desde otro cliente (ejemplo: h2, IP 10.0.0.2):
h2 python3 download -H 10.0.0.254 -p 5000 -n archivo.txt
```

- `-n archivo.txt` → nombre del archivo que ya fue subido al servidor.

## Cierre de la topología

Cuando termines salí del CLI de Mininet escribiendo:

```bash
exit
```

Limpiá cualquier resto de la simulación con:

```bash
sudo mn -c
```

Esto elimina interfaces virtuales y asegura que el entorno quede listo para la próxima ejecución.