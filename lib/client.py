import socket
import logging
import os
from lib.file_assembler import FileAssembler
from lib.go_back_n_sender import GoBackNSender
from lib.protocol import ErrorCode, Operation, create_start_packet, ReadyMessage, parse_packet, MessageType, ErrorMessage
from lib.protocol import Protocol
from lib.packet_processor import PacketProcessor


PACKET_RECEIVE_SIZE = 2048
CHUNK_OFFER_SIZE = 1024
TIMEOUT = 1
WIND_GBN_OFFER = 5
WIND_SW_OFFER = 1
MAX_RETRIES_START = 10
MAX_COUNTER_TIMEOUT = 5 
class ServerError(Exception):
    pass


class FileTransferClient:
    def __init__(self, serverHost='localhost', serverPort=8000, protocol='stop-and-wait'):
        self.dest_addr = (serverHost, serverPort)  
        self.serverHost = serverHost
        self.serverPort = serverPort
        self.protocol, self.wnd =  (Protocol.GO_BACK_N, WIND_GBN_OFFER) if protocol == 'go-back-n' else (Protocol.STOP_AND_WAIT, WIND_SW_OFFER)
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.settimeout(TIMEOUT)
        self.logger = logging.getLogger(__name__)
        self.chunk = CHUNK_OFFER_SIZE 

    def _connect(self, filename, operation):
        for _ in range(MAX_RETRIES_START):
            try:
                self._start_connection(filename, operation)
                ok = self._receive_ready()
                if not ok:
                    continue
                self.logger.info("Connection established with server")
                return True
            except socket.timeout:
                self.logger.warning("Timeout waiting for server response, retrying...")
            except ServerError as se:
                self.logger.error(f"Server error during connection: {se.decode()}")
                return False

        self.logger.error("Failed to receive response from server after multiple attempts")
        self._close_socket()
        return False


    def upload_file(self, src_path, filename=None):
        """Sube un archivo al servidor"""
        path = src_path + '/' + filename
        if not os.path.exists(path):
            self.logger.error(f"File not found: {src_path}")
            return False
        
        self.logger.info(f"Starting upload: {src_path} -> {filename}")

        try:
            with open(path, 'rb') as f:
                file_data = f.read()
            
            self.file_size = len(file_data)
            self.logger.info(f"File size: {self.file_size} bytes")
            upload_message = f"UPLOAD:{filename}:{self.file_size}"
            self.logger.debug(f"Sending upload request: {upload_message}")
            if not self._connect(filename, Operation.UPLOAD):
                return False
            
            
            self._start_go_back_n_transfer(path, window_size=self.wnd)

            self._receive_acks()

            self.logger.info("Upload completed successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Upload failed: {e}")
            return False
    
    def _start_go_back_n_transfer(self, file_path, window_size):
        """Starts the transfer using Go-Back-N"""
        try:
            # Create and start Go-Back-N sender
            self.gbn_sender = GoBackNSender(
                sock=self.socket,
                dest_addr=self.dest_addr,
                protocol_type=self.protocol,
                file_path=file_path,
                chunk_size=self.chunk,
                window_size=window_size,
                logger=self.logger
            )
            
            self.gbn_sender.start_transfer()
            self.logger.info(f"Starting Go-Back-N transfer, window_size={window_size}")
            
        except Exception as e:
            self.logger.error(f"Error starting transfer: {e}")
            self._send_error(ErrorCode.INVALID_PARAMS, str(e))



    def download_file(self, filename, dst_path='.'):
        self.logger.info(f"Starting download: {filename} -> {dst_path}")
        
        download_message = f"DOWNLOAD:{filename}"
        self.logger.debug(f"Sending download request: {download_message}")
        self.file_size = 0

        try:
            if not self._connect(filename, Operation.DOWNLOAD):
                return False
            
            self.logger.info(f"Expected file size: {self.file_size} bytes")

            processor = PacketProcessor(self.socket, self.dest_addr ,self.protocol)
            assembler = FileAssembler(dst_path, filename, self.file_size)
            counter_timeout= 0

            # transmisor envia ultimo paquete 
            # receptor recibe, envia ack, completa archivo, envia end 
            # transmisor recibe ack, loop se cierra, 
            # transmisor recibe end, manda end ack, se cierra 
            # transmisor no recibe nada, reenvia ultimo paquete -> receptor manda end 
            # 

            while counter_timeout < MAX_COUNTER_TIMEOUT:         
                try:
                    packet_data, _ = self.socket.recvfrom(PACKET_RECEIVE_SIZE)   
                    self.logger.info(f"Data received")
                    counter_timeout= 0
                    if not assembler.file_completed(): 
                        chunks = processor.process_packet(packet_data)
                        for chunk in chunks:
                            logging.debug(f"Processing chunk of size {len(chunk)} bytes")
                            assembler.add_chunk(chunk)
                        self.logger.debug(f"Progress: {assembler.get_size()} bytes")
                        if assembler.file_completed(): 
                            processor.send_end()
                    else: ## caso se termino de completar el archivo
                        if processor.handle_closure(packet_data): 
                            break 

                except Exception as e:
                    self.logger.error(f"Error: {e}")
                    counter_timeout +=1
                    
            assembler.close()

            if assembler.file_completed():
                self.logger.info("Download completed successfully")
                return True
            else:
                self.logger.warning(f"Download incomplete: {assembler.get_size()}/{self.file_size} bytes")
                return False
            
        except Exception as e:
            self.logger.error(f"Download failed: {e}")
            return False
    
    def disconnect(self):
        if self.socket:
            try:
                self.socket.close()
                self.logger.info("Disconnected from server")
            except socket.timeout:
                self.logger.warning("Timeout waiting for server response, retrying...")
            except Exception as e:
                self.logger.error(f"Error during disconnect: {e}")

    def _close_socket(self):
        if self.socket:
            self.socket.close()
            self.socket = None
            self.logger.info("Socket closed")

    def _start_connection(self, filename, operation):
        packet = create_start_packet(
            protocol = self.protocol,
            filename = filename,
            file_size = self.file_size,
            chunk_size = self.chunk,
            wnd_size = self.wnd,
            operation = operation
        )
        self.socket.sendto(packet, (self.serverHost, self.serverPort))

    def _receive_ready(self):
        data, address = self.socket.recvfrom(PACKET_RECEIVE_SIZE)
        header, payload = parse_packet(data)
        if header.type == MessageType.READY:
            ready_msg = ReadyMessage.unpack(payload)
            self.chunk = ready_msg.accepted_chunk
            self.wnd = ready_msg.accepted_wnd
            self.file_size = ready_msg.file_size
            self.dest_addr = address
            self.serverHost, self.serverPort = address
            return True
        elif header.type == MessageType.ERROR:
            error_msg = ErrorMessage.unpack(payload)
            raise ServerError(error_msg.message)
        return False

    def _receive_acks(self):
        if not self.gbn_sender:
            return
        
        try:
            while not self.gbn_sender.state.is_transfer_complete():
                try:
                    packet_data, _ = self.socket.recvfrom(PACKET_RECEIVE_SIZE)
                    header, _ = parse_packet(packet_data)
                    if header.type == MessageType.ACK:
                        self.gbn_sender.handle_ack(header.ack)
                    else:
                        self.logger.warning(f"Unexpected packet type received: {header.type}")
                        self.gbn_sender.stop_transfer()
                        break
                except socket.timeout:
                    continue
        except Exception as e:
            self.logger.error(f"Error receiving ACKs: {e}")
        finally:
            if self.gbn_sender:
                self.gbn_sender.stop_transfer()
                self.gbn_sender = None