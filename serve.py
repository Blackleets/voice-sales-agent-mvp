from voice_sales_agent_mvp.server import create_server

HOST = "127.0.0.1"
PORT = 18087

if __name__ == "__main__":
    server = create_server(HOST, PORT)
    print(f"Voice Sales Agent MVP escuchando en http://{HOST}:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
