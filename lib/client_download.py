from lib.client import FileTransferClient

def create_download_client(host, port, dst_path, filename, protocol):
    client = FileTransferClient(host, port, protocol)
    
    if not client.connect():
        return False
    
    success = client.download_file(filename, dst_path)
    client.disconnect()
    return success