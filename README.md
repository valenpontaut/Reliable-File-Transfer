# TP1 – File Transfer (UDP & RDT)

Materia: Redes (TA048)

Cátedra: Alvarez Hamelin

Fecha de entrega: 07/10/2025

Facultad de Ingeniería – Universidad de Buenos Aires

Integrantes:

- Valentina Llanos Pontaut
- Milton Formiga
- María Agustina Fontana 
- Santiago Novaro
- Franco Daniel Capra

## Descripción general

El objetivo de este trabajo práctico es implementar una aplicación de transferencia de archivos sobre una arquitectura cliente–servidor utilizando UDP como protocolo de transporte.
Debido a que UDP no garantiza confiabilidad extremo a extremo, se desarrollan mecanismos de Reliable Data Transfer (RDT) en la capa de aplicación.

La aplicación implementa dos variantes de protocolo:

- Stop & Wait

- Go-Back-N

Ambas se ejecutan en una topología simulada en *Mininet*, donde se fuerza una pérdida de paquetes del 10% para validar la confiabilidad del protocolo.

## Requisitos previos

Antes de levantar la topología asegurate de tener instalado Mininet y xterm:
```bash
sudo apt-get update
sudo apt-get install mininet xterm
```
*xterm se utilizará para abrir ventanas separadas por host (ej. h1, h2, hs)*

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
  <img src="src/lib/img/topology.png" alt="Topologia" width="300"/>
</p>

### Direcciones IP

- `h1` → 10.0.0.1  
- `h2` → 10.0.0.2  
- `h3` → 10.0.0.3  
- ...  
- `hs` (servidor) → 10.0.0.254  

## Ejecución de servidor y clientes

Una vez levantada la topología y estando en el CLI de Mininet (`mininet>`):

### 1. Iniciar el servidor

```bash
# En la ventana del host servidor (hs):
hs python3 start-server -H 10.0.0.254 -p 5000 -s ./storage -v
```

**Parámetros disponibles:**

- ```--H```, ```--host``` → Dirección IP del servicio (ej.: 10.0.0.254)

- ```--p```, ```--port``` → Puerto del servicio (ej.: 5000)

- ```--s```, ```--storage``` → Directorio de almacenamiento en el servidor

- ```--v```, ```--verbose``` → Aumenta verbosidad del log

- ```--q```, ```--quiet``` → Reduce verbosidad del log

- ```--h```, ```--help``` → Muestra la ayuda y sale

Esto deja corriendo el servidor en el puerto 5000, listo para recibir conexiones de los clientes.

### 2. Subir un archivo (UPLOAD)

```bash
# Desde un cliente (ejemplo: h1, IP 10.0.0.1):
h1 python3 upload -H 10.0.0.254 -p 5000 -s ./archivo.txt -n archivo.txt -r go-back-n -v
```
**Parámetros disponibles:**

- ```--H```, ```--host``` → Dirección IP del servicio (ej.: 10.0.0.254)

- ```--p```, ```--port``` → Puerto del servicio (ej.: 5000)

- ```--s```, ```--src``` → Directorio del archivo fuente

- ```--n```, ```--name``` → Nombre del archivo

- ```--v```, ```--verbose``` → Aumenta verbosidad del log

- ```--q```, ```--quiet``` → Reduce verbosidad del log

- ```--h```, ```--help``` → Muestra la ayuda y sale

- ```--r```, ```--protocol``` → Protocolo de recuperación de errores (stop-and-wait / go-back-n)

### 3. Descargar un archivo (DOWNLOAD)

```bash
# Desde otro cliente (ejemplo: h2, IP 10.0.0.2):
h2 python3 download -H 10.0.0.254 -p 5000 -d ./downloads -n archivo.txt -r stop-and-wait -v
```

**Parámetros disponibles:**

- ```--H```, ```--host``` → Dirección IP del servicio (ej.: 10.0.0.254)

- ```--p```, ```--port``` → Puerto del servicio (ej.: 5000)

- ```--d```, ```--dst``` → Carpeta destino donde guardar el archivo descargado

- ```--n```, ```--name``` → Nombre del archivo a solicitar

- ```--v```, ```--verbose``` → Aumenta verbosidad del log

- ```--q```, ```--quiet``` → Reduce verbosidad del log

- ```--h```, ```--help``` → Muestra la ayuda y sale

- ```--r```, ```--protocol``` → Protocolo de recuperación de errores (stop-and-wait / go-back-n)

## Cierre de la topología

Cuando termines, salí del CLI de Mininet escribiendo:

```bash
mininet> exit
```

Limpiá cualquier resto de la simulación con:

```bash
sudo mn -c
```

Esto elimina interfaces virtuales y asegura que el entorno quede listo para la próxima ejecución.
