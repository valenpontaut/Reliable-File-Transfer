-- Plugin de Wireshark para UDP File Transfer Protocol

-- Declaración del protocolo
local udp_file_transfer_proto = Proto("udp_file_transfer", "UDP File Transfer Protocol")

-- ==============================================
-- DEFINICIÓN DE CAMPOS DEL PROTOCOLO
-- ==============================================

-- Header común (12 bytes)
local f_msg_type = ProtoField.uint8("udp_ft.msg_type", "Message Type", base.DEC, {
    [1] = "START",
    [2] = "READY",
    [3] = "READY_ACK",
    [4] = "ERROR",
    [5] = "DATA",
    [6] = "ACK",
    [7] = "END",
    [8] = "END_ACK"
})

local f_protocol = ProtoField.uint8("udp_ft.protocol", "Protocol", base.DEC, {
    [0] = "Stop-and-Wait",
    [1] = "Go-Back-N"
})

local f_seq_num = ProtoField.uint32("udp_ft.seq_num", "Sequence Number", base.DEC)
local f_ack_num = ProtoField.uint32("udp_ft.ack_num", "Acknowledgment", base.DEC)
local f_length = ProtoField.uint16("udp_ft.length", "Payload Length", base.DEC)

-- Campos del mensaje START
local f_operation = ProtoField.uint8("udp_ft.operation", "Operation", base.DEC, {
    [0] = "UPLOAD",
    [1] = "DOWNLOAD"
})

local f_name_len = ProtoField.uint8("udp_ft.name_len", "Filename Length", base.DEC)
local f_filename = ProtoField.string("udp_ft.filename", "Filename", nil)
local f_file_size = ProtoField.uint64("udp_ft.file_size", "File Size", base.DEC)
local f_chunk_size = ProtoField.uint16("udp_ft.chunk_size", "Chunk Size", base.DEC)
local f_window_size = ProtoField.uint16("udp_ft.window_size", "Window Size", base.DEC)

-- Campos del mensaje READY
local f_accepted_chunk = ProtoField.uint16("udp_ft.accepted_chunk", "Accepted Chunk Size", base.DEC)
local f_accepted_window = ProtoField.uint16("udp_ft.accepted_window", "Accepted Window Size", base.DEC)
local f_ready_file_size = ProtoField.uint64("udp_ft.ready_file_size", "Ready File Size", base.DEC)

-- Campos del mensaje ERROR
local f_error_code = ProtoField.uint16("udp_ft.error_code", "Error Code", base.DEC, {
    [1] = "INVALID_PARAMS",
    [2] = "FILE_NOT_FOUND",
    [3] = "UNSUPPORTED_PROTOCOL",
    [4] = "INVALID_PACKET"
})

local f_error_msg_len = ProtoField.uint8("udp_ft.error_msg_len", "Error Message Length", base.DEC)
local f_error_message = ProtoField.string("udp_ft.error_message", "Error Message", nil)

-- Campos del mensaje DATA
local f_data_payload = ProtoField.bytes("udp_ft.data_payload", "Data Payload", base.NONE)
local f_data_preview = ProtoField.string("udp_ft.data_preview", "Data Preview", nil)

-- ==============================================
-- COLUMNAS PERSONALIZADAS
-- ==============================================

-- Campos para las columnas personalizadas
local ft_type_col = ProtoField.string("udp_ft.type_col", "Type", "Tipo de mensaje")
local ft_protocol_col = ProtoField.string("udp_ft.protocol_col", "Protocol", "Protocolo de control")
local ft_operation_col = ProtoField.string("udp_ft.operation_col", "Operation", "Operación")
local ft_filename_col = ProtoField.string("udp_ft.filename_col", "Filename", "Nombre del archivo")
local ft_size_col = ProtoField.string("udp_ft.size_col", "Size", "Tamaño")
local ft_seq_col = ProtoField.string("udp_ft.seq_col", "Seq", "Número de secuencia")
local ft_ack_col = ProtoField.string("udp_ft.ack_col", "Ack", "Acknowledgment")
local ft_payload_col = ProtoField.string("udp_ft.payload_col", "Payload", "Vista previa del payload")

-- Nueva columna para identificar si pertenece al protocolo File Transfer
local ft_is_file_transfer_col = ProtoField.string("udp_ft.is_file_transfer_col", "File Transfer", "¿Pertenece al protocolo File Transfer?")

-- Registrar todos los campos
udp_file_transfer_proto.fields = {
    -- Header
    f_msg_type, f_protocol, f_seq_num, f_ack_num, f_length,
    
    -- START message
    f_operation, f_name_len, f_filename, f_file_size, f_chunk_size, f_window_size,
    
    -- READY message
    f_accepted_chunk, f_accepted_window, f_ready_file_size,
    
    -- ERROR message
    f_error_code, f_error_msg_len, f_error_message,
    
    -- DATA message
    f_data_payload, f_data_preview,
    
    -- Columnas personalizadas
    ft_type_col, ft_protocol_col, ft_operation_col, ft_filename_col, 
    ft_size_col, ft_seq_col, ft_ack_col, ft_payload_col,
    
    -- Nueva columna para identificar protocolo File Transfer
    ft_is_file_transfer_col
}

-- ==============================================
-- CONFIGURACIÓN DE COLUMNAS EN WIRESHARK
-- ==============================================

-- Las columnas personalizadas se configuran manualmente en Wireshark:
-- View > Column Preferences > Add Column
-- Usar los campos: udp_ft.type_col, udp_ft.protocol_col, etc.

-- ==============================================
-- FUNCIONES AUXILIARES
-- ==============================================

-- Función para leer un entero de 64 bits
local function read_uint64(buffer, offset)
    local high = buffer(offset, 4):uint()
    local low = buffer(offset + 4, 4):uint()
    return high * 0x100000000 + low
end

-- Función para crear preview de datos
local function create_data_preview(data_buffer, max_len)
    if not data_buffer or data_buffer:len() == 0 then
        return ""
    end
    
    local data_str = data_buffer:string()
    local preview_len = math.min(max_len or 50, #data_str)
    local preview = data_str:sub(1, preview_len)
    
    -- Intentar mostrar caracteres imprimibles
    local printable_preview = ""
    for i = 1, #preview do
        local byte = string.byte(preview, i)
        if byte >= 32 and byte <= 126 then
            printable_preview = printable_preview .. string.char(byte)
        else
            printable_preview = printable_preview .. string.format("\\x%02x", byte)
        end
    end
    
    if #data_str > preview_len then
        printable_preview = printable_preview .. "..."
    end
    
    return printable_preview
end

-- ==============================================
-- FUNCIÓN PRINCIPAL DEL DISECTOR
-- ==============================================

local function udp_file_transfer_dissector(buffer, pinfo, tree)
    local length = buffer:len()
    
    -- Verificar tamaño mínimo (header de 12 bytes)
    if length < 12 then
        return 0
    end
    
    -- Leer header
    local msg_type = buffer(0, 1):uint()
    local protocol = buffer(1, 1):uint()
    local seq_num = buffer(2, 4):uint()
    local ack_num = buffer(6, 4):uint()
    local payload_length = buffer(10, 2):uint()
    
    -- Verificar que tenemos suficiente datos
    if length < 12 + payload_length then
        return 0
    end
    
    -- Verificar tipos de mensaje válidos
    if msg_type < 1 or msg_type > 8 then
        return 0
    end
    
    -- Crear el árbol del protocolo
    local subtree = tree:add(udp_file_transfer_proto, buffer(), "UDP File Transfer Protocol")
    
    -- Crear subárbol del header
    local header_tree = subtree:add(buffer(0, 12), "Header")
    header_tree:add(f_msg_type, buffer(0, 1))
    header_tree:add(f_protocol, buffer(1, 1))
    header_tree:add(f_seq_num, buffer(2, 4))
    header_tree:add(f_ack_num, buffer(6, 4))
    header_tree:add(f_length, buffer(10, 2))
    
    -- Llenar columnas personalizadas básicas
    pinfo.cols.info:set(string.format("Type: %d, Seq: %d, Ack: %d, Len: %d", 
                                      msg_type, seq_num, ack_num, payload_length))
    
    -- Procesar payload según tipo de mensaje
    if payload_length > 0 then
        local payload_buffer = buffer(12, payload_length)
        local payload_tree = subtree:add(payload_buffer, "Payload")
        
        if msg_type == 1 then -- START
            parse_start_message(payload_buffer, payload_tree, subtree, pinfo, protocol, seq_num, ack_num)
        elseif msg_type == 2 then -- READY
            parse_ready_message(payload_buffer, payload_tree, subtree, pinfo, protocol, seq_num, ack_num)
        elseif msg_type == 3 then -- READY_ACK
            parse_ready_ack_message(payload_buffer, payload_tree, subtree, pinfo, protocol, seq_num, ack_num)
        elseif msg_type == 4 then -- ERROR
            parse_error_message(payload_buffer, payload_tree, subtree, pinfo, protocol, seq_num, ack_num)
        elseif msg_type == 5 then -- DATA
            parse_data_message(payload_buffer, payload_tree, subtree, pinfo, protocol, seq_num, ack_num)
        elseif msg_type == 6 then -- ACK
            parse_ack_message(payload_buffer, payload_tree, subtree, pinfo, protocol, seq_num, ack_num)
        elseif msg_type == 7 then -- END
            parse_end_message(payload_buffer, payload_tree, subtree, pinfo, protocol, seq_num, ack_num)
        elseif msg_type == 8 then -- END_ACK
            parse_end_ack_message(payload_buffer, payload_tree, subtree, pinfo, protocol, seq_num, ack_num)
        end
    else
        -- Mensaje sin payload (típicamente ACK, END, END_ACK, READY_ACK)
        if msg_type == 3 then
            parse_ready_ack_message(nil, nil, subtree, pinfo, protocol, seq_num, ack_num)
        elseif msg_type == 6 then
            parse_ack_message(nil, nil, subtree, pinfo, protocol, seq_num, ack_num)
        elseif msg_type == 7 then
            parse_end_message(nil, nil, subtree, pinfo, protocol, seq_num, ack_num)
        elseif msg_type == 8 then
            parse_end_ack_message(nil, nil, subtree, pinfo, protocol, seq_num, ack_num)
        end
    end
    
    return length
end

-- ==============================================
-- FUNCIONES DE PARSING POR TIPO DE MENSAJE
-- ==============================================

function parse_start_message(payload_buffer, payload_tree, subtree, pinfo, protocol, seq_num, ack_num)
    if payload_buffer:len() < 14 then -- op(1) + name_len(1) + filename(1+) + file_size(8) + chunk_size(2) + wnd_size(2)
        return
    end
    
    local offset = 0
    local operation = payload_buffer(offset, 1):uint()
    offset = offset + 1
    
    local name_len = payload_buffer(offset, 1):uint()
    offset = offset + 1
    
    if payload_buffer:len() < offset + name_len + 12 then
        return
    end
    
    local filename = payload_buffer(offset, name_len):string()
    offset = offset + name_len
    
    local file_size = read_uint64(payload_buffer, offset)
    offset = offset + 8
    
    local chunk_size = payload_buffer(offset, 2):uint()
    offset = offset + 2
    
    local window_size = payload_buffer(offset, 2):uint()
    offset = offset + 2
    
    -- Agregar campos al árbol
    payload_tree:add(f_operation, payload_buffer(0, 1))
    payload_tree:add(f_name_len, payload_buffer(1, 1))
    payload_tree:add(f_filename, payload_buffer(2, name_len))
    payload_tree:add(f_file_size, payload_buffer(2 + name_len, 8))
    payload_tree:add(f_chunk_size, payload_buffer(2 + name_len + 8, 2))
    payload_tree:add(f_window_size, payload_buffer(2 + name_len + 10, 2))
    
    -- Llenar columnas personalizadas
    subtree:add(ft_type_col, "START")
    subtree:add(ft_protocol_col, protocol == 0 and "SW" or "GBN")
    subtree:add(ft_operation_col, operation == 0 and "UPLOAD" or "DOWNLOAD")
    subtree:add(ft_filename_col, filename)
    subtree:add(ft_size_col, string.format("%d bytes", file_size))
    subtree:add(ft_seq_col, tostring(seq_num))
    subtree:add(ft_ack_col, tostring(ack_num))
    subtree:add(ft_payload_col, string.format("Chunk:%d Win:%d", chunk_size, window_size))
    subtree:add(ft_is_file_transfer_col, "YES")
    
    -- Actualizar info del paquete
    local op_str = operation == 0 and "UPLOAD" or "DOWNLOAD"
    local proto_str = protocol == 0 and "SW" or "GBN"
    pinfo.cols.info:set(string.format("START %s %s (%s) - %s", op_str, filename, proto_str, 
                                      string.format("%d bytes, chunk:%d, win:%d", file_size, chunk_size, window_size)))
end

function parse_ready_message(payload_buffer, payload_tree, subtree, pinfo, protocol, seq_num, ack_num)
    if payload_buffer:len() < 12 then -- accepted_chunk(2) + accepted_wnd(2) + file_size(8)
        return
    end
    
    local accepted_chunk = payload_buffer(0, 2):uint()
    local accepted_window = payload_buffer(2, 2):uint()
    local file_size = read_uint64(payload_buffer, 4)
    
    -- Agregar campos al árbol
    payload_tree:add(f_accepted_chunk, payload_buffer(0, 2))
    payload_tree:add(f_accepted_window, payload_buffer(2, 2))
    payload_tree:add(f_ready_file_size, payload_buffer(4, 8))
    
    -- Llenar columnas personalizadas
    subtree:add(ft_type_col, "READY")
    subtree:add(ft_protocol_col, protocol == 0 and "SW" or "GBN")
    subtree:add(ft_size_col, string.format("%d bytes", file_size))
    subtree:add(ft_seq_col, tostring(seq_num))
    subtree:add(ft_ack_col, tostring(ack_num))
    subtree:add(ft_payload_col, string.format("Chunk:%d Win:%d", accepted_chunk, accepted_window))
    subtree:add(ft_is_file_transfer_col, "YES")
    
    -- Actualizar info del paquete
    pinfo.cols.info:set(string.format("READY - %s, chunk:%d, win:%d, size:%d bytes", 
                                      protocol == 0 and "SW" or "GBN", accepted_chunk, accepted_window, file_size))
end

function parse_error_message(payload_buffer, payload_tree, subtree, pinfo, protocol, seq_num, ack_num)
    if payload_buffer:len() < 3 then -- error_code(2) + msg_len(1)
        return
    end
    
    local error_code = payload_buffer(0, 2):uint()
    local msg_len = payload_buffer(2, 1):uint()
    
    if payload_buffer:len() < 3 + msg_len then
        return
    end
    
    local error_message = ""
    if msg_len > 0 then
        error_message = payload_buffer(3, msg_len):string()
    end
    
    -- Agregar campos al árbol
    payload_tree:add(f_error_code, payload_buffer(0, 2))
    payload_tree:add(f_error_msg_len, payload_buffer(2, 1))
    if msg_len > 0 then
        payload_tree:add(f_error_message, payload_buffer(3, msg_len))
    end
    
    -- Llenar columnas personalizadas
    local error_types = {
        [1] = "INVALID_PARAMS",
        [2] = "FILE_NOT_FOUND", 
        [3] = "UNSUPPORTED_PROT",
        [4] = "INVALID_PACKET"
    }
    local error_type = error_types[error_code] or "UNKNOWN"
    
    -- Determinar contexto del error basado en seq/ack
    local error_context = ""
    if seq_num == 0 and ack_num == 0 then
        error_context = "Initial request error"
    elseif seq_num > 0 then
        error_context = string.format("Error during data transfer (seq %d)", seq_num)
    else
        error_context = "Protocol error"
    end
    
    subtree:add(ft_type_col, "ERROR")
    subtree:add(ft_protocol_col, protocol == 0 and "SW" or "GBN")
    subtree:add(ft_seq_col, tostring(seq_num))
    subtree:add(ft_ack_col, tostring(ack_num))
    subtree:add(ft_payload_col, error_type)
    subtree:add(ft_is_file_transfer_col, "YES")
    
    -- Actualizar info del paquete con contexto
    pinfo.cols.info:set(string.format("ERROR %s (%s): %s", error_type, error_context, error_message))
end

function parse_data_message(payload_buffer, payload_tree, subtree, pinfo, protocol, seq_num, ack_num)
    local data_size = payload_buffer:len()
    
    -- Agregar campos al árbol
    payload_tree:add(f_data_payload, payload_buffer)
    
    local data_preview = create_data_preview(payload_buffer, 50)
    payload_tree:add(f_data_preview, data_preview)
    
    -- Llenar columnas personalizadas
    subtree:add(ft_type_col, "DATA")
    subtree:add(ft_protocol_col, protocol == 0 and "SW" or "GBN")
    subtree:add(ft_size_col, string.format("%d bytes", data_size))
    subtree:add(ft_seq_col, tostring(seq_num))
    subtree:add(ft_ack_col, tostring(ack_num))
    subtree:add(ft_payload_col, data_preview)
    subtree:add(ft_is_file_transfer_col, "YES")
    
    -- Actualizar info del paquete
    pinfo.cols.info:set(string.format("DATA seq:%d (%s) - %d bytes", seq_num, 
                                      protocol == 0 and "SW" or "GBN", data_size))
end

function parse_ack_message(payload_buffer, payload_tree, subtree, pinfo, protocol, seq_num, ack_num)
    -- ACK no tiene payload
    if payload_tree then
        payload_tree:add("No payload")
    end
    
    -- Determinar tipo de ACK basado en los valores del header
    local ack_type = ""
    local ack_description = ""
    
    if seq_num == 0 and ack_num > 0 then
        ack_type = "DATA_ACK"
        ack_description = string.format("Confirming data up to seq %d", ack_num - 1)
    elseif seq_num == 0 and ack_num == 0 then
        ack_type = "CONTROL_ACK"
        ack_description = "Control message ACK"
    elseif seq_num > 0 then
        ack_type = "UNUSUAL_ACK"
        ack_description = string.format("ACK with seq=%d (unusual)", seq_num)
    else
        ack_type = "UNKNOWN_ACK"
        ack_description = "Unknown ACK pattern"
    end
    
    -- Llenar columnas personalizadas
    subtree:add(ft_type_col, "ACK")
    subtree:add(ft_protocol_col, protocol == 0 and "SW" or "GBN")
    subtree:add(ft_seq_col, tostring(seq_num))
    subtree:add(ft_ack_col, tostring(ack_num))
    subtree:add(ft_payload_col, ack_type)
    subtree:add(ft_is_file_transfer_col, "YES")
    
    -- Actualizar info del paquete con descripción más clara
    pinfo.cols.info:set(string.format("ACK %s - %s (%s)", ack_type, ack_description,
                                      protocol == 0 and "SW" or "GBN"))
end

function parse_end_message(payload_buffer, payload_tree, subtree, pinfo, protocol, seq_num, ack_num)
    -- END no tiene payload
    if payload_tree then
        payload_tree:add("No payload")
    end
    
    -- Llenar columnas personalizadas
    subtree:add(ft_type_col, "END")
    subtree:add(ft_protocol_col, protocol == 0 and "SW" or "GBN")
    subtree:add(ft_seq_col, tostring(seq_num))
    subtree:add(ft_ack_col, tostring(ack_num))
    subtree:add(ft_payload_col, "Transfer end signal")
    subtree:add(ft_is_file_transfer_col, "YES")
    
    -- Actualizar info del paquete
    pinfo.cols.info:set(string.format("END - Transfer completion signal (%s)", 
                                      protocol == 0 and "SW" or "GBN"))
end

function parse_end_ack_message(payload_buffer, payload_tree, subtree, pinfo, protocol, seq_num, ack_num)
    -- END_ACK no tiene payload
    if payload_tree then
        payload_tree:add("No payload")
    end
    
    -- Llenar columnas personalizadas
    subtree:add(ft_type_col, "END_ACK")
    subtree:add(ft_protocol_col, protocol == 0 and "SW" or "GBN")
    subtree:add(ft_seq_col, tostring(seq_num))
    subtree:add(ft_ack_col, tostring(ack_num))
    subtree:add(ft_payload_col, "Transfer end acknowledgment")
    subtree:add(ft_is_file_transfer_col, "YES")
    
    -- Actualizar info del paquete
    pinfo.cols.info:set(string.format("END_ACK - Transfer end confirmed (%s)", 
                                      protocol == 0 and "SW" or "GBN"))
end

function parse_ready_ack_message(payload_buffer, payload_tree, subtree, pinfo, protocol, seq_num, ack_num)
    -- READY_ACK no tiene payload
    if payload_tree then
        payload_tree:add("No payload")
    end
    
    -- Llenar columnas personalizadas
    subtree:add(ft_type_col, "READY_ACK")
    subtree:add(ft_protocol_col, protocol == 0 and "SW" or "GBN")
    subtree:add(ft_seq_col, tostring(seq_num))
    subtree:add(ft_ack_col, tostring(ack_num))
    subtree:add(ft_payload_col, "Ready acknowledgment")
    subtree:add(ft_is_file_transfer_col, "YES")
    
    -- Actualizar info del paquete
    pinfo.cols.info:set(string.format("READY_ACK - Connection parameters confirmed (%s)", 
                                      protocol == 0 and "SW" or "GBN"))
end

-- ==============================================
-- CONFIGURACIÓN DEL DISECTOR
-- ==============================================

-- Función principal del disector
function udp_file_transfer_proto.dissector(buffer, pinfo, tree)
    return udp_file_transfer_dissector(buffer, pinfo, tree)
end

-- Registrar el disector para puertos UDP específicos
local udp_dissector_table = DissectorTable.get("udp.port")
for port=1,65535 do
    udp_dissector_table:add(port, udp_file_transfer_proto)
end

-- Las columnas personalizadas se configuran manualmente en Wireshark

print("Plugin UDP File Transfer Protocol cargado exitosamente!")
print("Columnas personalizadas: Type, Protocol, Operation, Filename, Size, Seq, Ack, Payload, File Transfer")
print("Tipos de mensaje soportados: START, READY, ERROR, DATA, ACK, END, END_ACK, READY_ACK")
print("Todos los paquetes se muestran bajo: UDP File Transfer Protocol")
