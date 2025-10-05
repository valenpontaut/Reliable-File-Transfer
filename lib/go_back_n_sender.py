"""
Go-Back-N Sender Module

This module provides a reusable Go-Back-N sender that can be used b        while self.state.can_send():
            if self.state.should_fast_retransmit():
                break
            if not self.state.send_and_register_packet(self.sock, self.dest_addr):
                breakh
client and server for reliable data transmission over UDP.
"""

import threading
import logging

from lib.protocol import create_end_ack_packet
from .go_back_n_state import GoBackNState
from .file_chunker import FileChunker


class GoBackNSender:
    def __init__(self, sock, dest_addr, protocol_type, 
                 file_path, chunk_size, window_size, logger=None):
        self.sock = sock
        self.dest_addr = dest_addr
        self.protocol_type = protocol_type
        self.chunk_size = chunk_size
        self.window_size = window_size
        
        self.logger = logger or logging.getLogger(f"{__name__}")
        
        self.file_chunker = FileChunker(file_path, chunk_size)
        self.state = GoBackNState(window_size, self.file_chunker.file_size, chunk_size, protocol_type, file_path)

        
        self.sender_thread = None
        
    def start_transfer(self):
        """Start the file transfer in a separate thread"""
        if self.file_chunker.file_size == 0:
            self.logger.info("Empty file - transfer completed immediately")
            return
            
        self.sender_thread = threading.Thread(target=self._sender_loop, daemon=True)
        self.sender_thread.start()
    
    def stop_transfer(self):
        """Stop the transfer and clean up all resources"""
        if self.state:
            self.state.cancel()
        
        self.sender_thread = None # Signal daemon sender thread to stop
        
        if self.state:
            self.state.close()
        
    def handle_ack(self, ack_num):
        """
        Handle received ACK
        """
        self.logger.debug(f"ACK received: {ack_num}")
        if not self.state:
            return False
        
        self.state.ack_received(ack_num)

    
    def _sender_loop(self):
        """Main packet sending loop (runs in separate thread)"""
        try:
            self._send_available_packets()
            
            while not self.state.should_stop():
                self.state.work_available.wait()
                self.state.work_available.clear()
                
                if self.state.should_stop():
                    break
                
                self._send_available_packets()
                
                if self.state.is_transfer_complete():
                    self.logger.info("Transfer completed successfully")
                    break
                
        except Exception as e:
            self.logger.error(f"Error in sender_loop: {e}", exc_info=True)
    
    def _send_available_packets(self):
        """Send all packets that can be sent in the current window"""   
        sent_count = 0
        while self.state.send_and_register_packet(self.sock, self.dest_addr):
            sent_count += 1
        
        if sent_count > 0:
            self.logger.debug(f"Sent {sent_count} packets in current window")


    def _handle_end(self):
        """Send END ACK for END packet received"""   
        packet = create_end_ack_packet(self.protocol_type)

        self.sock.sendto(packet, self.dest_addr)
        self.logger.debug(f"Sent END ACK to {self.dest_addr} packets in current window")

