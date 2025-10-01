"""
Go-Back-N Sender Module

This module provides a reusable Go-Back-N sender that can be used by both
client and server for reliable data transmission over UDP.
"""

import threading
import time
import logging
from .go_back_n_state import GoBackNState
from .file_chunker import FileChunker
from .protocol import MessageType, Header, create_data_packet


class GoBackNSender:
    def __init__(self, sock, dest_addr, protocol_type, session_id, 
                 file_path, chunk_size, window_size, logger=None):
        self.sock = sock
        self.dest_addr = dest_addr
        self.protocol_type = protocol_type
        self.session_id = session_id
        self.chunk_size = chunk_size
        self.window_size = window_size
        
        self.logger = logger or logging.getLogger(f"{__name__}")
        
        self.file_chunker = FileChunker(file_path, chunk_size)
        self.state = GoBackNState(window_size, self.file_chunker.file_size, chunk_size)
        
        self.packet_buffer = []  # Starts empty, grows to window_size
        
        self.sender_thread = None
        
    def start_transfer(self):
        """Start the file transfer in a separate thread"""
        if self.file_chunker.file_size == 0:
            self.logger.info("Empty file - transfer completed immediately")
            return
            
        self.sender_thread = threading.Thread(target=self._sender_loop, daemon=True)
        self.sender_thread.start()
        self.logger.info(f"Go-Back-N transfer started: window_size={self.window_size}, "
                        f"file_size={self.file_chunker.file_size}")
    
    def stop_transfer(self):
        """Stop the transfer and clean up all resources"""
        if self.state:
            self.state.cancel()
        
        self.sender_thread = None # Signal daemon sender thread to stop
        
        if self.state:
            self.state.close()
        
        if self.file_chunker:
                self.file_chunker.close()
                self.logger.debug("File chunker closed")
        
    def handle_ack(self, ack_num):
        """
        Handle received ACK
        """
        if not self.state:
            return False
            
        old_base = self.state.base
        
        if self.state.ack_received(ack_num):
            self.logger.debug(f"ACK received: {ack_num}, new base: {self.state.base}")
            
            packets_acked = self.state.base - old_base
            if packets_acked > 0:
                self.packet_buffer = self.packet_buffer[packets_acked:]
                
            return True
        return False
    
    def _sender_loop(self):
        """Main packet sending loop (runs in separate thread)"""
        try:
            self._send_available_packets()
            
            while not self.state.should_stop():
                self._wait_for_any_event()
                self.state.work_available.clear()
                
                if self.state.should_stop():
                    break
                
                if self.state.timeout_event.is_set():
                    self.state.timeout_event.clear()
                    self._handle_timeout()
                
                self._send_available_packets()
                
                if self.state.is_transfer_complete():
                    self.logger.info("Transfer completed successfully")
                    break
                
        except Exception as e:
            self.logger.error(f"Error in sender_loop: {e}")
    
    def _wait_for_any_event(self):
        """Wait until any event is signaled - true event-driven approach"""
        events = [self.state.work_available, self.state.timeout_event]
        
        if any(event.is_set() for event in events):
            return
            
        wake_up = threading.Event()
        
        def event_waiter(event, wake_up_event):
            while not event.is_set():
                event.wait()
            wake_up_event.set()
        
        waiters = []
        for event in events:
            waiter = threading.Thread(target=event_waiter, args=(event, wake_up), daemon=True)
            waiter.start()
            waiters.append(waiter)

        while not wake_up.is_set():
            wake_up.wait()
    
    def _send_available_packets(self):
        """Send all packets that can be sent in the current window"""
        self._fill_buffer_if_needed()
        
        while self.state.can_send():
            seq_num = self.state.next_seq_num
            buffer_index = seq_num - self.state.base
            
            if buffer_index < len(self.packet_buffer):
                self._send_buffered_packet(seq_num, buffer_index)
            else:
                break  # No more packets available
                
    def _fill_buffer_if_needed(self):
        """Fill buffer with new chunks using sliding window approach"""
        if not self.state.has_more_data():
            return
            
        current_size = len(self.packet_buffer)
        
        if current_size < self.window_size:
            chunks_needed = self.window_size - current_size
            new_chunk_data = self.file_chunker.get_chunks(chunks_needed)
            self.packet_buffer.extend(new_chunk_data)
                    
    def _send_buffered_packet(self, seq_num, buffer_index):
        """Send a packet from the buffer"""
        if buffer_index >= len(self.packet_buffer):
            return False
            
        data = self.packet_buffer[buffer_index]
        
        packet = create_data_packet(
            self.protocol_type,
            self.session_id,
            seq_num,
            data
        )
        self.sock.sendto(packet, self.dest_addr)
        
        self.state.register_sent_packet(seq_num)
        
        self.logger.debug(f"Sent buffered packet seq={seq_num}, bytes={len(data)}")
        return True
    
    def _handle_timeout(self):
        """Handle timeout - retransmit all packets from base"""
        if not self.state:
            return
            
        self.logger.warning(f"Timeout detected, retransmitting from base {self.state.base}")
        self._retransmit_from_base()

    def _retransmit_from_base(self):
        """Retransmits all packets from base to next_seq_num-1 (Go-Back-N)"""
        if not self.state:
            return
            
        packets_to_retransmit = self.state.next_seq_num - self.state.base
            
        self.logger.warning(f"Retransmitting {packets_to_retransmit} packets from base {self.state.base}")
        
        for i in range(packets_to_retransmit):
            seq_num = self.state.base + i
            self._send_buffered_packet(seq_num, i)