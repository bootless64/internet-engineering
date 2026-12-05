
import tkinter as tk
import socket
import threading

HOST = '192.168.2.50'
PORT = 5000

client_socket = None


def connect_server():
    global client_socket

    while True:
        try:
            client_socket = socket.socket(
                socket.AF_INET,
                socket.SOCK_STREAM
            )

            client_socket.connect((HOST, PORT))

            print("Connected to Server")

            threading.Thread(
                target=receive_messages,
                daemon=True
            ).start()

            break

        except:
            client_socket.close()


def receive_messages():
    while True:
        try:
            data = client_socket.recv(1024)

            if not data:
                break

            message = data.decode()

            root.after(0, lambda m=message: show_message(m))

        except:
            break

def send_message(event=None):
    if client_socket:
        message = input_box.get("1.0", "end-1c")

        if message.strip():
            try:
                client_socket.sendall(message.encode("utf-8"))
                input_box.delete("1.0", tk.END)
            except:
                pass

    return "break"
    if client_socket:
        message = input_box.get("1.0", tk.END).strip()

        if message:
            try:
                client_socket.send(message.encode())
                input_box.delete("1.0", tk.END)
            except:
                pass


def show_message(message):
    output_box.insert(tk.END, message + "\n")
    output_box.see(tk.END)


root = tk.Tk()
root.title("Program B - Client")
root.geometry("600x400")

left_frame = tk.Frame(root)
left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

right_frame = tk.Frame(root)
right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

tk.Label(left_frame, text="Write Message").pack()

input_box = tk.Text(left_frame, width=30)
input_box.pack(fill=tk.BOTH, expand=True)

input_box.bind("<Return>", send_message)

tk.Label(right_frame, text="Received Messages").pack()

output_box = tk.Text(right_frame, width=30, bg="lightgreen")
output_box.pack(fill=tk.BOTH, expand=True)

threading.Thread(target=connect_server, daemon=True).start()

root.mainloop()
