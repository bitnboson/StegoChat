import os
import uuid
import pandas as pd
import requests
import json
import gradio as gr
import base64
from stego import AdaptiveLSB
from discord_bot import DiscordBot

bot = DiscordBot()

CONFIG_FILE = "discord_config.json"

def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r') as f:
                return json.load(f)
        except:
            pass
    return {"server": "", "channel": ""}

def save_config(server, channel):
    with open(CONFIG_FILE, 'w') as f:
        json.dump({"server": server, "channel": channel}, f)

config = load_config()

from meme_selector import MemeSelector

MEMES_DIR = "memes/images"
OUTPUT_DIR = "output_memes"

os.makedirs(OUTPUT_DIR, exist_ok=True)

print("Initializing semantic meme selector...")
meme_selector_service = MemeSelector()

meme_history = []

def select_meme(user_message):
    global meme_history
    meme_path = meme_selector_service.select_meme(user_message, meme_history)
    
    if meme_path:
        image_name = os.path.basename(meme_path)
        meme_history.append(image_name)
        # Keep only the last 30 memes in history to prevent repetition
        if len(meme_history) > 30:
            meme_history = meme_history[-30:]
        return meme_path
    
    return None


def get_image_html(image_path, height=100,width=100):
    try:
        with open(image_path, "rb") as image_file:
            encoded_string = base64.b64encode(image_file.read()).decode()
            ext = os.path.splitext(image_path)[1][1:].lower()
            if ext == 'jpg': ext = 'jpeg'
            return f'<img src="data:image/{ext};base64,{encoded_string}" style="height: {height}px;width: {width}px; border-radius: 8px; margin-top: 5px;"/>'
    except Exception as e:
        return f"[Image not found]"

def send_message(history, user_message):
    if not user_message.strip():
        return history, ""

    meme_path = select_meme(user_message)
    if not meme_path or not os.path.exists(meme_path):
        # Fallback to default cover if available
        if os.path.exists("cover.png"):
            meme_path = "cover.png"
        else:
            history.append({"role": "assistant", "content": "System: Cannot find suitable meme image."})
            return history, ""

    unique_id = uuid.uuid4().hex[:8]
    output_path = os.path.join(OUTPUT_DIR, f"sent_{unique_id}.png")
    
    try:
        AdaptiveLSB.embed(meme_path, output_path, user_message.encode('utf-8'))
        
        img_html = get_image_html(output_path, height=60, width=60)
        history.append({"role": "user", "content": f"{user_message}<br>{img_html}"})
        
        if bot.is_running and bot.target_server and bot.target_channel:
            success, msg = bot.send_message(output_path, text="Incoming meme delivery!")
            
    except Exception as e:
        history.append({"role": "assistant", "content": f"System Error embedding message: {e}"})
    
    return history, ""


def decode_message(history, image_path, sender_name="Other Person"):
    if not image_path:
        return history

    try:
        decoded_bytes = AdaptiveLSB.decode(image_path)
        decoded_text = decoded_bytes.decode('utf-8', errors='ignore')

        if not decoded_text:
            decoded_text = "[No hidden message found or decoding failed]"

    except Exception as e:
        decoded_text = f"[Error decoding: {e}]"

    img_html = get_image_html(image_path, height=60, width=60)
    
    if bot.my_username and sender_name == bot.my_username:
        history.append({"role": "user", "content": f"{decoded_text}<br>*(History)*<br>{img_html}"})
    else:
        history.append({"role": "assistant", "content": f"**{sender_name}**: {decoded_text}<br>{img_html}"})

    return history


def clear_chat():
    return [], ""

def login_interactive():
    bot.login_interactive()
    return "**Bot Status:** Interactive Login Open 🟡"

def connect_headless(server, channel):
    if not server or not channel:
        return "**Bot Status:** Need Server and Channel 🔴"
    save_config(server, channel)
    bot.target_server = server
    bot.target_channel = channel
    success = bot.start(headless=True)
    if success:
        bot.start_polling()
        username = bot.my_username if bot.my_username else "Unknown"
        return f"**Bot Status:** Connected & Polling Headlessly 🟢 | Logged in as: **{username}**"
    else:
        if bot.driver and "login" in bot.driver.current_url:
            return "**Bot Status:** Session not logged in. Please use Interactive Login 🔴"
        return "**Bot Status:** Connection Failed 🔴"

def open_debug():
    bot.open_debug_window()
    return "**Bot Status:** Debug Window Open 🟡"

def poll_discord_messages(history):
    if bot.is_running:
        new_msgs = bot.get_messages()
        for msg_tuple in new_msgs:
            # msg_tuple is (local_path, sender_name)
            msg_path, sender = msg_tuple
            history = decode_message(history, msg_path, sender_name=sender)
    return history


with gr.Blocks(title="StegoChat") as demo:
    gr.Markdown("# StegoChat\nSend hidden messages in memes!")
    
    with gr.Accordion("Discord Integration Settings", open=False):
        discord_status = gr.Markdown("**Bot Status:** Disconnected 🔴")
        with gr.Row():
            with gr.Column(scale=1):
                server_input = gr.Textbox(label="Server Name or ID", value=config.get("server", ""))
                channel_input = gr.Textbox(label="Text Channel Name", value=config.get("channel", ""))
            
            with gr.Column(scale=1):    
                interactive_login_btn = gr.Button("Interactive Login (First Time)")
                connect_headless_btn = gr.Button("Connect & Start Headless Poll", variant="primary")
                debug_window_btn = gr.Button("Open Debug Window")
            gr.Column(scale=1)
    chatbot = gr.Chatbot(height=500, avatar_images=(None, None))
    
    with gr.Row():
        with gr.Column(scale=8):
            msg_input = gr.Textbox(placeholder="Type a message to send...", show_label=False)
        with gr.Column(scale=1):
            send_btn = gr.Button("Send", variant="primary")
            
    with gr.Row():
        upload_input = gr.Image(type="filepath", label="Upload Incoming Meme to Decrypt")
        clear_btn = gr.Button("Clear Chat")
        
    interactive_login_btn.click(login_interactive, outputs=[discord_status])
    connect_headless_btn.click(connect_headless, inputs=[server_input, channel_input], outputs=[discord_status])
    debug_window_btn.click(open_debug, outputs=[discord_status])
        
    send_btn.click(send_message, inputs=[chatbot, msg_input], outputs=[chatbot, msg_input])
    msg_input.submit(send_message, inputs=[chatbot, msg_input], outputs=[chatbot, msg_input])
    
    upload_input.upload(decode_message, inputs=[chatbot, upload_input], outputs=[chatbot])
    clear_btn.click(clear_chat, outputs=[chatbot, msg_input])
    
    # Poll for new messages every 2 seconds
    timer = gr.Timer(2)
    timer.tick(poll_discord_messages, inputs=[chatbot], outputs=[chatbot])

if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0", server_port=7860, theme=gr.themes.Soft())
