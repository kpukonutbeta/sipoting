import socket

def local_ip(request):
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return {'local_ip': ip}
    except Exception:
        try:
            ip = socket.gethostbyname(socket.gethostname())
            return {'local_ip': ip}
        except Exception:
            return {'local_ip': '127.0.0.1'}
