# Guía Paso a Paso: Crear Columnas en Wireshark para UDP File Transfer Protocol

## 📋 Índice
1. [Preparación](#preparación)
2. [Configuración de Columnas](#configuración-de-columnas)
3. [Orden Recomendado](#orden-recomendado)
4. [Verificación](#verificación)
5. [Filtros Útiles](#filtros-útiles)
6. [Solución de Problemas](#solución-de-problemas)

---

## 🚀 Preparación

### Paso 1: Instalar el Plugin
1. Copia el archivo `udp_file_transfer.lua` a la carpeta de plugins de Wireshark:
   - **Windows**: `%APPDATA%\Wireshark\plugins\`
   - **Linux**: `~/.local/lib/wireshark/plugins/`
   - **macOS**: `~/Library/Application Support/Wireshark/plugins/`

2. Reinicia Wireshark completamente

### Paso 2: Verificar que el Plugin Funciona
1. Abre Wireshark
2. Ve a **Help > About Wireshark > Plugins**
3. Busca `udp_file_transfer.lua` en la lista
4. Si aparece, el plugin está cargado correctamente

---

## ⚙️ Configuración de Columnas

### Método 1: Configuración Individual (Recomendado)

#### 🔹 Columna 1: File Transfer (Identificador Principal)
1. Ve a **View > Column Preferences**
2. Haz clic en **Add** (botón verde +)
3. Configura:
   - **Title**: `File Transfer`
   - **Type**: `Custom`
   - **Fields**: `udp_ft.is_file_transfer_col`
   - **Width**: `80`
4. Haz clic en **OK**

#### 🔹 Columna 2: Type (Tipo de Mensaje)
1. Haz clic en **Add** nuevamente
2. Configura:
   - **Title**: `Type`
   - **Type**: `Custom`
   - **Fields**: `udp_ft.type_col`
   - **Width**: `100`
3. Haz clic en **OK**

#### 🔹 Columna 3: Protocol (Protocolo de Control)
1. Haz clic en **Add**
2. Configura:
   - **Title**: `Protocol`
   - **Type**: `Custom`
   - **Fields**: `udp_ft.protocol_col`
   - **Width**: `70`
3. Haz clic en **OK**

#### 🔹 Columna 4: Operation (Operación)
1. Haz clic en **Add**
2. Configura:
   - **Title**: `Operation`
   - **Type**: `Custom`
   - **Fields**: `udp_ft.operation_col`
   - **Width**: `80`
3. Haz clic en **OK**

#### 🔹 Columna 5: Filename (Nombre de Archivo)
1. Haz clic en **Add**
2. Configura:
   - **Title**: `Filename`
   - **Type**: `Custom`
   - **Fields**: `udp_ft.filename_col`
   - **Width**: `150`
3. Haz clic en **OK**

#### 🔹 Columna 6: Size (Tamaño)
1. Haz clic en **Add**
2. Configura:
   - **Title**: `Size`
   - **Type**: `Custom`
   - **Fields**: `udp_ft.size_col`
   - **Width**: `120`
3. Haz clic en **OK**

#### 🔹 Columna 7: Seq (Secuencia)
1. Haz clic en **Add**
2. Configura:
   - **Title**: `Seq`
   - **Type**: `Custom`
   - **Fields**: `udp_ft.seq_col`
   - **Width**: `50`
3. Haz clic en **OK**

#### 🔹 Columna 8: Ack (Acknowledgment)
1. Haz clic en **Add**
2. Configura:
   - **Title**: `Ack`
   - **Type**: `Custom`
   - **Fields**: `udp_ft.ack_col`
   - **Width**: `50`
3. Haz clic en **OK**

#### 🔹 Columna 9: Payload (Vista Previa)
1. Haz clic en **Add**
2. Configura:
   - **Title**: `Payload`
   - **Type**: `Custom`
   - **Fields**: `udp_ft.payload_col`
   - **Width**: `200`
3. Haz clic en **OK**

### Método 2: Configuración Rápida (Avanzado)

Si tienes experiencia con Wireshark, puedes usar este método más rápido:

1. Ve a **View > Column Preferences**
2. Haz clic en **Import** (si tienes un archivo de configuración)
3. O usa **Export** para guardar tu configuración actual

---

## 📊 Orden Recomendado

### Configuración Óptima de Columnas (de izquierda a derecha):

| Orden | Columna | Campo | Ancho | Propósito |
|-------|---------|-------|-------|-----------|
| 1 | **File Transfer** | `udp_ft.is_file_transfer_col` | 80 | Identificar paquetes del protocolo |
| 2 | **Type** | `udp_ft.type_col` | 100 | Tipo de mensaje (START, DATA, ACK, etc.) |
| 3 | **Protocol** | `udp_ft.protocol_col` | 70 | Protocolo usado (SW/GBN) |
| 4 | **Operation** | `udp_ft.operation_col` | 80 | Dirección (UPLOAD/DOWNLOAD) |
| 5 | **Filename** | `udp_ft.filename_col` | 150 | Archivo siendo transferido |
| 6 | **Size** | `udp_ft.size_col` | 120 | Progreso de transferencia |
| 7 | **Seq** | `udp_ft.seq_col` | 50 | Número de secuencia |
| 8 | **Ack** | `udp_ft.ack_col` | 50 | Número de acknowledgment |
| 9 | **Payload** | `udp_ft.payload_col` | 200 | Vista previa del contenido |

### Pasos para Reordenar:
1. En **Column Preferences**, selecciona una columna
2. Usa las flechas **↑** y **↓** para moverla
3. Haz clic en **OK** para aplicar

---

## ✅ Verificación

### Paso 1: Capturar Tráfico de Prueba
1. Inicia el servidor: `python3 src/start-server`
2. En otra terminal, ejecuta un cliente:
   ```bash
   python3 src/upload archivo/test.txt
   ```
3. En Wireshark, captura en la interfaz de loopback (`lo` o `lo0`)

### Paso 2: Verificar Columnas
Deberías ver algo como esto:

| File Transfer | Type | Protocol | Operation | Filename | Size | Seq | Ack | Payload |
|---------------|------|----------|-----------|----------|------|-----|-----|---------|
| YES | 📁 START | GBN | UPLOAD | test.txt | Chunk:1024 Win:5 | 0 | 0 | Chunk:1024 Win:5 |
| YES | ✅ READY | GBN | | | Chunk:1024 Win:5 | 0 | 0 | Chunk:1024 Win:5 |
| YES | 📦 DATA | GBN | | | 1024 bytes | 1 | 0 | Hello, World!... |
| YES | ✅ ACK | GBN | | | | 0 | 1 | DATA_ACK |

### Paso 3: Verificar Filtros
Prueba estos filtros en la barra de filtros:

```
udp_ft.is_file_transfer_col == "YES"
udp_ft.type_col == "📁 START"
udp_ft.protocol_col == "GBN"
```

---

## 🔍 Filtros Útiles

### Filtros Básicos
```bash
# Solo paquetes del protocolo File Transfer
udp_ft.is_file_transfer_col == "YES"

# Solo mensajes START
udp_ft.type_col == "📁 START"

# Solo datos (DATA)
udp_ft.type_col == "📦 DATA"

# Solo ACKs
udp_ft.type_col == "✅ ACK"

# Solo errores
udp_ft.type_col == "❌ ERROR"
```

### Filtros por Protocolo
```bash
# Stop-and-Wait
udp_ft.protocol_col == "SW"

# Go-Back-N
udp_ft.protocol_col == "GBN"
```

### Filtros por Operación
```bash
# Solo uploads
udp_ft.operation_col == "UPLOAD"

# Solo downloads
udp_ft.operation_col == "DOWNLOAD"
```

### Filtros por Archivo
```bash
# Archivo específico
udp_ft.filename_col contains "document.pdf"

# Archivos de texto
udp_ft.filename_col contains ".txt"
```

### Filtros por Secuencia
```bash
# Secuencia específica
udp_ft.seq_col == "5"

# ACK específico
udp_ft.ack_col == "10"

# Paquetes con secuencia > 0 (datos)
udp_ft.seq_col != "0"
```

### Filtros Combinados
```bash
# Datos de Go-Back-N
udp_ft.protocol_col == "GBN" and udp_ft.type_col == "📦 DATA"

# Errores durante upload
udp_ft.operation_col == "UPLOAD" and udp_ft.type_col == "❌ ERROR"

# ACKs de datos (no de control)
udp_ft.type_col == "✅ ACK" and udp_ft.ack_col != "0"
```

---

## 🛠️ Solución de Problemas

### Problema 1: Las columnas aparecen vacías
**Causa**: El plugin no está cargado o hay un error
**Solución**:
1. Verifica que `udp_file_transfer.lua` esté en la carpeta correcta
2. Reinicia Wireshark completamente
3. Verifica en **Help > About Wireshark > Plugins**

### Problema 2: Error "Field not found"
**Causa**: El campo no existe o está mal escrito
**Solución**:
1. Verifica que el nombre del campo sea exacto (ej: `udp_ft.type_col`)
2. Asegúrate de que el plugin esté funcionando
3. Revisa la consola de Wireshark para errores

### Problema 3: Columnas no se muestran en el orden correcto
**Causa**: Orden de configuración incorrecto
**Solución**:
1. Ve a **View > Column Preferences**
2. Usa las flechas para reordenar
3. Haz clic en **OK**

### Problema 4: Ancho de columnas incorrecto
**Causa**: Configuración de ancho no optimizada
**Solución**:
1. Ajusta el ancho en **Column Preferences**
2. O arrastra los bordes de las columnas directamente

### Problema 5: Filtros no funcionan
**Causa**: Sintaxis incorrecta o campos inexistentes
**Solución**:
1. Verifica la sintaxis del filtro
2. Usa autocompletado (Ctrl+Espacio)
3. Prueba filtros simples primero

---

## 💡 Consejos Avanzados

### 1. Guardar Configuración
- Ve a **View > Column Preferences**
- Haz clic en **Export** para guardar tu configuración
- Usa **Import** para restaurarla en otra instalación

### 2. Perfiles de Wireshark
- Crea un perfil específico para análisis de File Transfer
- Ve a **Edit > Configuration Profiles**
- Crea un nuevo perfil llamado "File Transfer"

### 3. Estadísticas Útiles
- Ve a **Statistics > Protocol Hierarchy** para ver distribución de protocolos
- Usa **Statistics > Conversations** para analizar flujos

### 4. Exportar Datos
- Selecciona paquetes filtrados
- Ve a **File > Export Specified Packets**
- Elige formato CSV para análisis en Excel

---

## 📚 Referencias

- [Documentación oficial de Wireshark](https://www.wireshark.org/docs/)
- [Guía de desarrollo de disectores](https://www.wireshark.org/docs/wsdg_html_chunked/)
- [Archivo de configuración de columnas](COLUMNAS_DISECTOR.md)

---

## 🎯 Resumen Rápido

Para configurar todas las columnas rápidamente:

1. **Abre Wireshark**
2. **Ve a View > Column Preferences**
3. **Agrega cada columna** con los campos correspondientes:
   - File Transfer: `udp_ft.is_file_transfer_col`
   - Type: `udp_ft.type_col`
   - Protocol: `udp_ft.protocol_col`
   - Operation: `udp_ft.operation_col`
   - Filename: `udp_ft.filename_col`
   - Size: `udp_ft.size_col`
   - Seq: `udp_ft.seq_col`
   - Ack: `udp_ft.ack_col`
   - Payload: `udp_ft.payload_col`
4. **Reordena** según la tabla recomendada
5. **Haz clic en OK**

¡Listo! Ahora tienes todas las columnas configuradas para analizar el protocolo UDP File Transfer.