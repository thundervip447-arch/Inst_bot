"""
TELEGRAM INSTAGRAM DOWNLOADER BOT
USING REQUESTS - NO python-telegram-bot REQUIRED
100% WORKING ON PYTHON 3.13
"""

import os
import re
import json
import time
import requests
import asyncio
from pathlib import Path
from flask import Flask, request, jsonify
import threading
import yt_dlp

# ============================================
# CONFIGURATION
# ============================================
BOT_TOKEN = "8762193676:AAF1CopJp76fwQqTd_SeuOyKzbvx3Gg4ySQ"
DOWNLOAD_DIR = "downloads"
TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}"

Path(DOWNLOAD_DIR).mkdir(exist_ok=True)

# Flask app for webhook (alternative)
app = Flask(__name__)


# ============================================
# TELEGRAM HELPERS
# ============================================

def send_message(chat_id, text, parse_mode="Markdown"):
    """Send message to Telegram"""
    url = f"{TELEGRAM_API}/sendMessage"
    data = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": parse_mode
    }
    try:
        requests.post(url, json=data, timeout=10)
    except Exception as e:
        print(f"Send error: {e}")


def send_video(chat_id, video_path, caption=""):
    """Send video to Telegram"""
    url = f"{TELEGRAM_API}/sendVideo"
    try:
        with open(video_path, 'rb') as f:
            files = {'video': f}
            data = {'chat_id': chat_id, 'caption': caption, 'parse_mode': 'Markdown'}
            requests.post(url, files=files, data=data, timeout=60)
    except Exception as e:
        print(f"Video send error: {e}")


def edit_message(chat_id, message_id, text):
    """Edit existing message"""
    url = f"{TELEGRAM_API}/editMessageText"
    data = {
        "chat_id": chat_id,
        "message_id": message_id,
        "text": text,
        "parse_mode": "Markdown"
    }
    try:
        requests.post(url, json=data, timeout=10)
    except:
        pass


# ============================================
# URL VALIDATION
# ============================================

def is_instagram_url(url):
    patterns = [
        r'(?:https?://)?(?:www\.)?instagram\.com/(?:p|reel|tv)/([a-zA-Z0-9_-]+)/?',
        r'(?:https?://)?(?:www\.)?instagr\.am/(?:p|reel|tv)/([a-zA-Z0-9_-]+)/?',
    ]
    return any(re.match(p, url.strip()) for p in patterns)


def extract_shortcode(url):
    patterns = [
        r'instagram\.com/(?:p|reel|tv)/([a-zA-Z0-9_-]+)',
        r'instagr\.am/(?:p|reel|tv)/([a-zA-Z0-9_-]+)',
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


# ============================================
# DOWNLOAD FUNCTION
# ============================================

def download_instagram_video(url, output_path):
    """Download Instagram video using yt-dlp"""
    ydl_opts = {
        'format': 'best[ext=mp4]/best',
        'outtmpl': output_path,
        'quiet': True,
        'no_warnings': True,
        'ignoreerrors': True,
        'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            
            if info and 'requested_downloads' in info:
                return info['requested_downloads'][0]['filepath']
            elif info and 'entries' and info['entries']:
                entry = info['entries'][0]
                if 'requested_downloads' in entry:
                    return entry['requested_downloads'][0]['filepath']
            
            # Fallback
            mp4_files = list(Path(DOWNLOAD_DIR).glob("*.mp4"))
            if mp4_files:
                return str(max(mp4_files, key=lambda f: f.stat().st_mtime))
        return None
    except Exception as e:
        print(f"Download error: {e}")
        return None


def cleanup_old_files():
    """Delete old files"""
    try:
        now = time.time()
        for file in Path(DOWNLOAD_DIR).glob("*.mp4"):
            if now - file.stat().st_mtime > 3600:
                file.unlink()
    except:
        pass


def delete_file_after_delay(file_path, delay=10):
    """Delete file after delay"""
    time.sleep(delay)
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
    except:
        pass


# ============================================
# MESSAGE HANDLER
# ============================================

def handle_update(update):
    """Process incoming message"""
    if 'message' not in update:
        return
    
    message = update['message']
    chat_id = message['chat']['id']
    message_id = message['message_id']
    text = message.get('text', '').strip()
    
    # Commands
    if text == '/start':
        send_message(chat_id, 
            "🎬 **Instagram Downloader Bot** 🎬\n\n"
            "Send me any Instagram Reel or Video link!\n\n"
            "/start - Start\n"
            "/help - Help\n"
            "/about - Info")
        return
    
    if text == '/help':
        send_message(chat_id,
            "📖 **How to use:**\n\n"
            "1. Copy Instagram Reel/Video link\n"
            "2. Paste and send here\n"
            "3. Get your video!\n\n"
            "⚠️ Only public content works\n"
            "📦 Max file size: 50MB")
        return
    
    if text == '/about':
        send_message(chat_id,
            "🤖 **Instagram Downloader Bot v2.0**\n\n"
            "✅ Download Reels\n"
            "✅ Download Video Posts\n"
            "✅ Auto cleanup\n\n"
            "Made with ❤️")
        return
    
    # Check if Instagram URL
    if not is_instagram_url(text):
        send_message(chat_id, 
            "❌ **Invalid Link!**\n\n"
            "Please send a valid Instagram Reel/Video link.\n"
            "Send /help for examples.")
        return
    
    shortcode = extract_shortcode(text)
    shortcode_text = f" (ID: {shortcode})" if shortcode else ""
    
    # Send processing message
    status_response = requests.post(f"{TELEGRAM_API}/sendMessage", json={
        "chat_id": chat_id,
        "text": f"📥 **Downloading...**{shortcode_text}\n⏳ Please wait.",
        "parse_mode": "Markdown"
    })
    
    status_data = status_response.json()
    status_msg_id = status_data.get('result', {}).get('message_id')
    
    try:
        timestamp = int(time.time())
        output_path = str(Path(DOWNLOAD_DIR) / f"video_{timestamp}.mp4")
        
        video_path = download_instagram_video(text, output_path)
        
        if not video_path or not os.path.exists(video_path):
            edit_message(chat_id, status_msg_id,
                "❌ **Download Failed!**\n\n"
                "• Private account?\n"
                "• Video deleted?\n"
                "• Instagram blocked?\n\n"
                "Try again later.")
            return
        
        file_size_mb = os.path.getsize(video_path) / (1024 * 1024)
        
        if file_size_mb > 50:
            edit_message(chat_id, status_msg_id,
                f"❌ **File too large!** ({file_size_mb:.1f}MB > 50MB)")
            os.remove(video_path)
            return
        
        edit_message(chat_id, status_msg_id, f"📤 **Uploading...** ({file_size_mb:.1f}MB)")
        
        send_video(chat_id, video_path, 
            f"🎬 **Here's your video!**\n📦 Size: {file_size_mb:.1f}MB")
        
        edit_message(chat_id, status_msg_id, "✅ **Success!** Video sent.")
        
        # Delete file
        threading.Thread(target=delete_file_after_delay, args=(video_path, 10)).start()
        
    except Exception as e:
        edit_message(chat_id, status_msg_id, f"❌ **Error:** {str(e)[:80]}\nTry again.")


# ============================================
# POLLING LOOP (GET UPDATES)
# ============================================

def polling_loop():
    """Get updates from Telegram API"""
    offset = 0
    print("✓ Polling started...")
    
    while True:
        try:
            response = requests.get(f"{TELEGRAM_API}/getUpdates", params={
                "offset": offset,
                "timeout": 30
            }, timeout=35)
            
            if response.status_code == 200:
                data = response.json()
                if data.get('ok') and data.get('result'):
                    for update in data['result']:
                        handle_update(update)
                        offset = update['update_id'] + 1
                        
        except Exception as e:
            print(f"Polling error: {e}")
        
        time.sleep(1)


# ============================================
# MAIN
# ============================================

def main():
    print("\n" + "="*60)
    print("🤖 INSTAGRAM DOWNLOADER BOT")
    print("="*60)
    print(f"Bot Token: {BOT_TOKEN[:20]}...")
    print(f"API URL: {TELEGRAM_API[:50]}...")
    
    # Clean old files
    cleanup_old_files()
    print("✓ Cleaned old files")
    
    # Test API connection
    try:
        test = requests.get(f"{TELEGRAM_API}/getMe", timeout=10)
        if test.status_code == 200:
            bot_info = test.json()
            print(f"✓ Bot connected: @{bot_info['result']['username']}")
        else:
            print(f"❌ API Error: {test.status_code}")
            return
    except Exception as e:
        print(f"❌ Connection error: {e}")
        return
    
    print("✓ Bot is running...")
    print("="*60)
    print("Press Ctrl+C to stop\n")
    
    # Start polling
    try:
        polling_loop()
    except KeyboardInterrupt:
        print("\n✓ Bot stopped")


if __name__ == "__main__":
    main()