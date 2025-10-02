import os


class FileChunker:
    """Handles file reading and partitioning into chunks"""
    
    def __init__(self, file_path, chunk_size):
        self.file_path = file_path
        self.chunk_size = chunk_size
        self.file_handle = None
        self.file_size = 0
        self.current_position = 0
        
        self.file_handle = open(file_path, 'rb')
        self.file_size = os.path.getsize(file_path)
        
    def get_chunks(self, count):
        """
        Reads 'count' chunks from current position
        Returns list of data chunks
        """
        chunks = []
        
        for i in range(count):
            if self.current_position >= self.file_size:
                break
                
            bytes_to_read = min(self.chunk_size, self.file_size - self.current_position) 
            
            if bytes_to_read <= 0:
                break
                
            data = self.file_handle.read(bytes_to_read)
            
            if not data:
                break
                
            chunks.append(data)
            self.current_position += len(data)
            
        return chunks
    
    def close(self):
        """Close file handle"""
        if self.file_handle:
            self.file_handle.close()
            self.file_handle = None