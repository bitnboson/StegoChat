import os
import uuid
import pandas as pd
import requests
import json
import gradio as gr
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

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "llama3.2:1b"
MEMES_DIR = "memes/images"
LABELS_FILE = "memes/labels.csv"
OUTPUT_DIR = "output_memes"

os.makedirs(OUTPUT_DIR, exist_ok=True)

try:
    df_memes = pd.read_csv(LABELS_FILE)
except Exception as e:
    df_memes = None
    print(f"Could not load meme labels: {e}")

meme_history = []

def select_meme():
    if df_memes is None or len(df_memes) == 0:
        return None

    sample_df = df_memes.sample(n=min(20, len(df_memes)))
    
    meme_options = []
    for idx, row in sample_df.iterrows():
        meme_options.append(f"ID: {row['image_name']} | Text: {str(row.get('text_corrected', ''))[:100]}")
    
    options_str = "\n".join(meme_options)
    
    history_str = "\n".join([f"- {m}" for m in meme_history[-5:]]) if meme_history else "No memes yet, start the conversation!"
    
    prompt = f"""You are participating in a meme battle chat.
Here is the recent history of memes sent:
{history_str}

Choose the MOST appropriate next meme from the list below to continue the meme conversation smoothly or start a funny new topic.
Respond ONLY with the exact ID (e.g. image_123.jpg).

Options:
{options_str}

Chosen ID:"""

    try:
        response = requests.post(OLLAMA_URL, json={
            "model": MODEL_NAME,
            "prompt": prompt,
            "stream": False
        })
        response.raise_for_status()
        result = response.json()['response'].strip()
        
        for img_name in sample_df['image_name']:
            if img_name in result:
                # Add chosen meme to history
                text_val = sample_df.loc[sample_df['image_name'] == img_name, 'text_corrected'].values[0]
                meme_history.append(str(text_val))
                return os.path.join(MEMES_DIR, img_name)
                
        fallback_img = sample_df.iloc[0]['image_name']
        fallback_text = sample_df.iloc[0].get('text_corrected', fallback_img)
        meme_history.append(str(fallback_text))
        return os.path.join(MEMES_DIR, fallback_img)

    except Exception as e:
        print(f"Error calling Ollama: {e}")
        return os.path.join(MEMES_DIR, sample_df.iloc[0]['image_name'])


def send_message(history, user_message):
    if not user_message.strip():
        return history, ""

    history.append({"role": "user", "content": user_message})
    
    meme_path = select_meme()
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
        history.append({"role": "assistant", "content": {"path": output_path}})
        history.append({"role": "assistant", "content": f"System: Meme generated and saved to {output_path}"})
        
        if bot.is_running and bot.target_server and bot.target_channel:
            success, msg = bot.send_message(output_path, text="Incoming meme delivery!")
            history.append({"role": "assistant", "content": f"Discord Bot: {msg}"})
            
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

    history.append({"role": "user", "content": {"path": image_path}})
    history.append({"role": "assistant", "content": f"{sender_name}: {decoded_text}"})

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
        return "**Bot Status:** Connected & Polling Headlessly 🟢"
    else:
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
            server_input = gr.Textbox(label="Server Name or ID", value=config.get("server", ""))
            channel_input = gr.Textbox(label="Text Channel Name", value=config.get("channel", ""))
        with gr.Row():
            interactive_login_btn = gr.Button("Interactive Login (First Time)")
            connect_headless_btn = gr.Button("Connect & Start Headless Poll", variant="primary")
            debug_window_btn = gr.Button("Open Debug Window")
            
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
