import logging
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler
import sqlite3
import os
from datetime import datetime
import json
import time

# Direct token - NO .env file needed
BOT_TOKEN = "8042573810:AAG0Ci5Fy5p0_26VYz0i201aN9cq-T0VVeA"
ADMIN_IDS = [8317814961]  # Apna Telegram ID
UPDATE_CHANNEL = "https://t.me/patelpython99"
ADMIN_HELP = "@patelnvrdie"
UPI_ID = "CONTACT ADMIN FOR PAID"

# Setup logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', 
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ==================== DATABASE SETUP ====================
class Database:
    def __init__(self, db_name='bot_database.db'):
        self.db_name = db_name
        self.init_db()
    
    def get_connection(self):
        """Har query ke liye naya connection banayein"""
        conn = sqlite3.connect(self.db_name, timeout=10)
        conn.row_factory = sqlite3.Row  # Column names se access karne ke liye
        return conn
    
    def init_db(self):
        """Database tables create karein"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Users table
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            last_name TEXT,
            points INTEGER DEFAULT 0,
            referral_count INTEGER DEFAULT 0,
            referred_by INTEGER,
            is_banned INTEGER DEFAULT 0,
            is_admin INTEGER DEFAULT 0,
            instagram_accounts TEXT DEFAULT '[]',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        ''')
        
        # Orders table
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            username TEXT,
            instagram_username TEXT,
            followers INTEGER,
            type TEXT,
            amount REAL,
            payment_id TEXT,
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        ''')
        
        # Settings table (for bot settings)
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
        ''')
        
        conn.commit()
        conn.close()
        logger.info("Database initialized successfully")
    
    # ========== USER FUNCTIONS ==========
    def get_user(self, user_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        user = cursor.fetchone()
        conn.close()
        return user
    
    def create_user(self, user_id, username, first_name, last_name, referred_by=None):
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Check if user exists
        cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        existing = cursor.fetchone()
        
        if not existing:
            cursor.execute('''
                INSERT INTO users (user_id, username, first_name, last_name, referred_by, is_admin)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (user_id, username, first_name, last_name, referred_by, 1 if user_id in ADMIN_IDS else 0))
            conn.commit()
            conn.close()
            return True
        
        conn.close()
        return False
    
    def update_user_points(self, user_id, points):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET points = points + ? WHERE user_id = ?", (points, user_id))
        conn.commit()
        conn.close()
    
    def get_user_points(self, user_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT points FROM users WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()
        conn.close()
        return result[0] if result else 0
    
    def increment_referral_count(self, user_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET referral_count = referral_count + 1 WHERE user_id = ?", (user_id,))
        conn.commit()
        conn.close()
    
    def update_instagram_accounts(self, user_id, accounts):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET instagram_accounts = ? WHERE user_id = ?", 
                     (json.dumps(accounts), user_id))
        conn.commit()
        conn.close()
    
    def ban_user(self, user_id, ban_status=1):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET is_banned = ? WHERE user_id = ?", (ban_status, user_id))
        conn.commit()
        conn.close()
    
    # ========== ORDER FUNCTIONS ==========
    def create_order(self, user_id, username, instagram_username, followers, order_type, amount=0, payment_id=None):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO orders (user_id, username, instagram_username, followers, type, amount, payment_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (user_id, username, instagram_username, followers, order_type, amount, payment_id))
        conn.commit()
        order_id = cursor.lastrowid
        conn.close()
        return order_id
    
    def get_order(self, order_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM orders WHERE id = ?", (order_id,))
        order = cursor.fetchone()
        conn.close()
        return order
    
    def update_order_status(self, order_id, status):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order_id))
        conn.commit()
        conn.close()
    
    # ========== ADMIN FUNCTIONS ==========
    def get_all_users(self, limit=20):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users ORDER BY created_at DESC LIMIT ?", (limit,))
        users = cursor.fetchall()
        conn.close()
        return users
    
    def get_all_orders(self, limit=20):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM orders ORDER BY created_at DESC LIMIT ?", (limit,))
        orders = cursor.fetchall()
        conn.close()
        return orders

# Database instance
db = Database()

# Keyboard markup
def get_main_keyboard():
    keyboard = [
        [KeyboardButton("🆓 Free Followers"), KeyboardButton("💰 Paid Followers")],
        [KeyboardButton("👥 Referral System"), KeyboardButton("💎 My Balance")],
        [KeyboardButton("📢 Update Channel"), KeyboardButton("🆘 Help")],
        [KeyboardButton("📱 Add Instagram Account")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

# ==================== COMMAND HANDLERS ====================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    
    # Check for referral
    referred_by = None
    if context.args and len(context.args) > 0:
        try:
            referred_by = int(context.args[0])
            logger.info(f"Referral from user {referred_by} for new user {user.id}")
        except:
            pass
    
    # Create user if not exists
    is_new = db.create_user(
        user.id, 
        user.username, 
        user.first_name, 
        user.last_name,
        referred_by if referred_by and referred_by != user.id else None
    )
    
    # Give points to referrer if new user and valid referral
    if is_new and referred_by and referred_by != user.id:
        referrer = db.get_user(referred_by)
        if referrer:
            db.update_user_points(referred_by, 10)
            db.increment_referral_count(referred_by)
            logger.info(f"Gave 10 points to referrer {referred_by} for new user {user.id}")
            
            try:
                await context.bot.send_message(
                    referred_by,
                    f"🎉 *Badhai ho!*\n\n"
                    f"Aapke referral @{user.username or user.first_name} ne join kiya!\n"
                    f"💎 Aapko 10 points mile hain.\n"
                    f"💰 Naya balance: {db.get_user_points(referred_by)} points",
                    parse_mode='Markdown'
                )
            except Exception as e:
                logger.error(f"Failed to notify referrer: {e}")
    
    user_data = db.get_user(user.id)
    points = user_data[4] if user_data else 0
    
    welcome_msg = (
        f"👋 Namaste {user.first_name}!\n\n"
        f"✨ Instagram Followers Bot mein aapka swagat hai.\n"
        f"🔹 Free followers hasil karein\n"
        f"🔹 Paid followers order karein\n"
        f"🔹 Refer karein aur points kamaayein\n\n"
        f"💎 Aapke points: {points}\n"
        f"📢 Update Channel: {UPDATE_CHANNEL}\n"
        f"🆘 Help: {ADMIN_HELP}"
    )
    
    await update.message.reply_text(welcome_msg, reply_markup=get_main_keyboard())

async def free_followers(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    points = db.get_user_points(user_id)
    
    msg = (
        "📥 *Free Followers*\n\n"
        "Kripya Instagram username aur followers count bhejein.\n"
        "Format: `username|count`\n"
        "Example: `instagram|100`\n\n"
        "⚠️ Minimum: 100 followers\n"
        f"💎 Aapke points: {points}"
    )
    await update.message.reply_text(msg, parse_mode='Markdown')

async def paid_followers(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = (
        "💰 *Paid Followers*\n\n"
        "💰 Price: 20₹ per 100 followers\n"
        f"📱 UPI ID: `{UPI_ID}`\n\n"
        "Order karne ke liye format mein bhejein:\n"
        "`PAID|username|count|payment_ref`\n"
        "Example: `PAID|instagram|200|UPI123456`\n\n"
        "⚠️ Minimum: 100 followers"
    )
    await update.message.reply_text(msg, parse_mode='Markdown')

async def referral_system(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user = db.get_user(user_id)
    
    if not user:
        await update.message.reply_text("❌ User not found. Please /start karein.")
        return
    
    # Bot ka username - isko apne bot ke username se replace karein
    bot_username = "earninstafollowers_bot"  # <-- YAHAN APNA BOT USERNAME DALEIN
    
    # Referral link
    referral_link = f"https://t.me/{bot_username}?start={user_id}"
    
    # Inline keyboard with clickable button
    keyboard = [
        [InlineKeyboardButton("🔗 Share Referral Link", url=f"https://t.me/share/url?url={referral_link}&text=🔥 Join this awesome bot and earn free Instagram followers!")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    msg = (
        "🤝 *Referral System*\n\n"
        "Har referral ke liye aapko *10 points* milenge!\n\n"
        "👇 *Aapka Referral Link:*\n"
        f"`{referral_link}`\n\n"
        f"👥 Total Referrals: {user[5]}\n"
        f"💎 Total Points: {user[4]}\n\n"
        "Link copy karke friends ko bhejo ya neeche button se share karo!"
    )
    
    await update.message.reply_text(msg, parse_mode='Markdown', reply_markup=reply_markup)

async def my_balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user = db.get_user(user_id)
    
    if not user:
        await update.message.reply_text("❌ User not found. Please /start karein.")
        return
    
    msg = (
        "💰 *Aapka Balance*\n\n"
        f"💎 Points: {user[4]}\n"
        f"👥 Referrals: {user[5]}\n"
        f"📅 Member since: {user[10]}"
    )
    await update.message.reply_text(msg, parse_mode='Markdown')

async def update_channel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Inline button for channel
    keyboard = [
        [InlineKeyboardButton("📢 Join Channel", url=UPDATE_CHANNEL)]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        f"📢 *Update Channel*\n\n{UPDATE_CHANNEL}", 
        parse_mode='Markdown',
        reply_markup=reply_markup
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Inline button for admin help
    keyboard = [
        [InlineKeyboardButton("🆘 Contact Admin", url=f"https://t.me/{ADMIN_HELP.replace('@', '')}")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    msg = (
        "🆘 *Help & Support*\n\n"
        f"📢 Update Channel: {UPDATE_CHANNEL}\n"
        f"👨‍💻 Admin Help: {ADMIN_HELP}\n\n"
        "Kisi bhi samasya ke liye admin se sampark karein."
    )
    await update.message.reply_text(msg, parse_mode='Markdown', reply_markup=reply_markup)

async def add_instagram(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = (
        "📱 *Instagram Account Add Karein*\n\n"
        "Apna Instagram username aur password bhejein:\n"
        "Format: `INSTA|username|password`\n"
        "Example: `INSTA|john_doe|mypassword123`\n\n"
        "⚠️ Admin verify karega aur verify hone par 10 points milenge!"
    )
    await update.message.reply_text(msg, parse_mode='Markdown')

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    user_id = update.effective_user.id
    username = update.effective_user.username
    
    # Check if user is banned
    user = db.get_user(user_id)
    if user and user[7] == 1:
        await update.message.reply_text("❌ Aapko bot use karne se pratibandhit (ban) kar diya gaya hai.")
        return
    
    # Handle menu buttons
    if text == "🆓 Free Followers":
        await free_followers(update, context)
    elif text == "💰 Paid Followers":
        await paid_followers(update, context)
    elif text == "👥 Referral System":
        await referral_system(update, context)
    elif text == "💎 My Balance":
        await my_balance(update, context)
    elif text == "📢 Update Channel":
        await update_channel(update, context)
    elif text == "🆘 Help":
        await help_command(update, context)
    elif text == "📱 Add Instagram Account":
        await add_instagram(update, context)
    
    # Handle free followers order
    elif '|' in text and not text.startswith('PAID') and not text.startswith('INSTA'):
        try:
            parts = text.split('|')
            if len(parts) != 2:
                await update.message.reply_text("❌ Galat format. Sahi format: `username|count`")
                return
            
            username_insta, count_str = parts
            username_insta = username_insta.strip()
            count = int(count_str.strip())
            
            if count < 100:
                await update.message.reply_text("❌ Minimum 100 followers order karein.")
                return
            
            points = db.get_user_points(user_id)
            if points < count:
                await update.message.reply_text(f"❌ Insufficient points. Need: {count}, You have: {points}")
                return
            
            # Deduct points
            db.update_user_points(user_id, -count)
            
            # Create order
            order_id = db.create_order(
                user_id, 
                username, 
                username_insta, 
                count, 
                'free'
            )
            
            logger.info(f"New free order #{order_id} from user {user_id}")
            
            # Notify admins
            for admin_id in ADMIN_IDS:
                try:
                    keyboard = [
                        [InlineKeyboardButton("✅ Complete", callback_data=f"complete_{order_id}"),
                         InlineKeyboardButton("❌ Cancel", callback_data=f"cancel_{order_id}")]
                    ]
                    reply_markup = InlineKeyboardMarkup(keyboard)
                    
                    await context.bot.send_message(
                        admin_id,
                        f"🆓 *New Free Order #{order_id}*\n\n"
                        f"👤 User: {update.effective_user.first_name} (@{username or 'N/A'})\n"
                        f"🆔 User ID: {user_id}\n"
                        f"📱 Instagram: {username_insta}\n"
                        f"👥 Followers: {count}\n"
                        f"💎 Points Deducted: {count}\n"
                        f"📅 Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                        parse_mode='Markdown',
                        reply_markup=reply_markup
                    )
                except Exception as e:
                    logger.error(f"Failed to notify admin {admin_id}: {e}")
            
            await update.message.reply_text(f"✅ Order received! Aapke {count} followers jald hi aayenge.\nOrder ID: #{order_id}")
            
        except ValueError:
            await update.message.reply_text("❌ Followers count number mein hona chahiye.")
        except Exception as e:
            logger.error(f"Free order error: {e}")
            await update.message.reply_text("❌ Kuch error hua hai. Please dobara try karein.")
    
    # Handle paid followers order
    elif text.startswith('PAID|'):
        try:
            parts = text.split('|')
            if len(parts) != 4:
                await update.message.reply_text("❌ Galat format. Sahi format: `PAID|username|count|payment_ref`")
                return
            
            _, username_insta, count_str, payment_ref = parts
            username_insta = username_insta.strip()
            count = int(count_str.strip())
            payment_ref = payment_ref.strip()
            
            if count < 100:
                await update.message.reply_text("❌ Minimum 100 followers order karein.")
                return
            
            amount = (count / 100) * 20
            
            # Create order
            order_id = db.create_order(
                user_id, 
                username, 
                username_insta, 
                count, 
                'paid', 
                amount, 
                payment_ref
            )
            
            logger.info(f"New paid order #{order_id} from user {user_id}")
            
            # Notify admins
            for admin_id in ADMIN_IDS:
                try:
                    keyboard = [
                        [InlineKeyboardButton("✅ Complete", callback_data=f"complete_{order_id}"),
                         InlineKeyboardButton("❌ Cancel", callback_data=f"cancel_{order_id}")]
                    ]
                    reply_markup = InlineKeyboardMarkup(keyboard)
                    
                    await context.bot.send_message(
                        admin_id,
                        f"💰 *New Paid Order #{order_id}*\n\n"
                        f"👤 User: {update.effective_user.first_name} (@{username or 'N/A'})\n"
                        f"🆔 User ID: {user_id}\n"
                        f"📱 Instagram: {username_insta}\n"
                        f"👥 Followers: {count}\n"
                        f"💵 Amount: ₹{amount}\n"
                        f"📝 Payment Ref: {payment_ref}\n"
                        f"🏦 UPI: {UPI_ID}\n"
                        f"📅 Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                        parse_mode='Markdown',
                        reply_markup=reply_markup
                    )
                except Exception as e:
                    logger.error(f"Failed to notify admin {admin_id}: {e}")
            
            await update.message.reply_text(f"✅ Paid order received! Admin jald hi verify karega.\nOrder ID: #{order_id}")
            
        except ValueError:
            await update.message.reply_text("❌ Followers count number mein hona chahiye.")
        except Exception as e:
            logger.error(f"Paid order error: {e}")
            await update.message.reply_text("❌ Kuch error hua hai. Please dobara try karein.")
    
    # Handle Instagram account add
    elif text.startswith('INSTA|'):
        try:
            parts = text.split('|')
            if len(parts) != 3:
                await update.message.reply_text("❌ Galat format. Sahi format: `INSTA|username|password`")
                return
            
            _, insta_username, password = parts
            insta_username = insta_username.strip()
            password = password.strip()
            
            # Get current instagram accounts
            user = db.get_user(user_id)
            accounts = []
            if user and user[9]:
                accounts = json.loads(user[9])
            
            accounts.append({
                "username": insta_username,
                "password": password,
                "is_verified": False,
                "added_at": str(datetime.now())
            })
            
            # Update user
            db.update_instagram_accounts(user_id, accounts)
            
            logger.info(f"New Instagram account added by user {user_id}: {insta_username}")
            
            # Notify admins
            for admin_id in ADMIN_IDS:
                try:
                    keyboard = [
                        [InlineKeyboardButton("✅ Verify", callback_data=f"verify_{user_id}_{insta_username}"),
                         InlineKeyboardButton("❌ Reject", callback_data=f"reject_{user_id}_{insta_username}")]
                    ]
                    reply_markup = InlineKeyboardMarkup(keyboard)
                    
                    await context.bot.send_message(
                        admin_id,
                        f"📱 *New Instagram Account*\n\n"
                        f"👤 User: {update.effective_user.first_name} (@{username or 'N/A'})\n"
                        f"🆔 User ID: {user_id}\n"
                        f"📱 Instagram: {insta_username}\n"
                        f"🔑 Password: {password}\n"
                        f"📅 Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                        parse_mode='Markdown',
                        reply_markup=reply_markup
                    )
                except Exception as e:
                    logger.error(f"Failed to notify admin {admin_id}: {e}")
            
            await update.message.reply_text("✅ Instagram account add kar diya gaya hai. Admin verify karega!")
            
        except Exception as e:
            logger.error(f"Instagram add error: {e}")
            await update.message.reply_text("❌ Galat format. Sahi format: `INSTA|username|password`")

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    data = query.data
    parts = data.split('_')
    action = parts[0]
    
    if action == "complete":
        order_id = int(parts[1])
        
        db.update_order_status(order_id, 'completed')
        
        await query.edit_message_reply_markup(reply_markup=None)
        await query.message.reply_text(f"✅ Order #{order_id} completed!")
        
        # Notify user
        order = db.get_order(order_id)
        if order:
            try:
                await context.bot.send_message(
                    order[1],
                    f"✅ *Order Completed #{order_id}*\n\n"
                    f"Aapke {order[4]} followers @{order[3]} ko bhej diye gaye hain!",
                    parse_mode='Markdown'
                )
            except Exception as e:
                logger.error(f"Failed to notify user: {e}")
    
    elif action == "cancel":
        order_id = int(parts[1])
        
        order = db.get_order(order_id)
        
        if order:
            # Refund points for free order
            if order[5] == 'free':
                db.update_user_points(order[1], order[4])
            
            db.update_order_status(order_id, 'cancelled')
        
        await query.edit_message_reply_markup(reply_markup=None)
        await query.message.reply_text(f"❌ Order #{order_id} cancelled!")
        
        # Notify user
        if order:
            try:
                refund_msg = "Points wapas kar diye gaye hain." if order[5] == 'free' else ""
                await context.bot.send_message(
                    order[1],
                    f"❌ *Order Cancelled #{order_id}*\n\n"
                    f"Aapka order cancel kar diya gaya hai.\n{refund_msg}",
                    parse_mode='Markdown'
                )
            except Exception as e:
                logger.error(f"Failed to notify user: {e}")
    
    elif action == "verify":
        user_id = int(parts[1])
        insta_username = '_'.join(parts[2:])
        
        # Get user
        user = db.get_user(user_id)
        
        if user and user[9]:
            accounts = json.loads(user[9])
            for acc in accounts:
                if acc['username'] == insta_username:
                    acc['is_verified'] = True
                    break
            
            db.update_instagram_accounts(user_id, accounts)
            
            # Give points
            db.update_user_points(user_id, 10)
            
            logger.info(f"Verified Instagram account {insta_username} for user {user_id}")
            
            await query.edit_message_reply_markup(reply_markup=None)
            await query.message.reply_text(f"✅ Account @{insta_username} verified! 10 points given.")
            
            # Notify user
            try:
                points = db.get_user_points(user_id)
                await context.bot.send_message(
                    user_id,
                    f"✅ *Instagram Account Verified!*\n\n"
                    f"Aapka account @{insta_username} verify ho gaya hai!\n"
                    f"🎉 Aapko 10 points mil chuke hain.\n"
                    f"💎 Naya balance: {points} points",
                    parse_mode='Markdown'
                )
            except Exception as e:
                logger.error(f"Failed to notify user: {e}")
    
    elif action == "reject":
        user_id = int(parts[1])
        insta_username = '_'.join(parts[2:])
        
        await query.edit_message_reply_markup(reply_markup=None)
        await query.message.reply_text(f"❌ Account @{insta_username} rejected!")
        
        # Notify user
        try:
            await context.bot.send_message(
                user_id,
                f"❌ *Instagram Account Rejected*\n\n"
                f"Aapka account @{insta_username} reject kar diya gaya hai.\n"
                f"Kripya sahi credentials bhejein.",
                parse_mode='Markdown'
            )
        except Exception as e:
            logger.error(f"Failed to notify user: {e}")

# ==================== ADMIN COMMANDS ====================
async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("❌ Aap admin nahi hain.")
        return
    
    msg = (
        "👨‍💻 *Admin Panel*\n\n"
        "Commands:\n"
        "/users - All users list\n"
        "/orders - All orders\n"
        "/free_orders - Free orders\n"
        "/paid_orders - Paid orders\n"
        "/ban [user_id] - Ban user\n"
        "/unban [user_id] - Unban user\n"
        "/addpoints [user_id] [points] - Add points"
    )
    await update.message.reply_text(msg, parse_mode='Markdown')

async def list_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        return
    
    users = db.get_all_users(20)
    
    if not users:
        await update.message.reply_text("No users found.")
        return
    
    msg = "👥 *All Users (Last 20)*\n\n"
    
    for i, user in enumerate(users):
        msg += f"{i+1}. {user[2]} (@{user[1] or 'N/A'})\n"
        msg += f"   ID: `{user[0]}`\n"
        msg += f"   Points: {user[4]}\n"
        msg += f"   Referrals: {user[5]}\n"
        msg += f"   Status: {'❌ Banned' if user[7] else '✅ Active'}\n"
        msg += f"   Joined: {user[10]}\n\n"
    
    # Send in chunks if too long
    if len(msg) > 4000:
        for i in range(0, len(msg), 4000):
            await update.message.reply_text(msg[i:i+4000], parse_mode='Markdown')
    else:
        await update.message.reply_text(msg, parse_mode='Markdown')

async def list_orders(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        return
    
    order_type = context.args[0] if context.args else 'all'
    
    orders = db.get_all_orders(20)
    
    if not orders:
        await update.message.reply_text("No orders found.")
        return
    
    msg = f"📋 *{order_type.title()} Orders (Last 20)*\n\n"
    
    for i, order in enumerate(orders):
        if order_type != 'all' and order[5] != order_type:
            continue
            
        status_emoji = {
            'pending': '⏳',
            'completed': '✅',
            'cancelled': '❌'
        }.get(order[8], '❓')
        
        msg += f"{i+1}. {status_emoji} Order #{order[0]}\n"
        msg += f"   User: {order[2]} (ID: `{order[1]}`)\n"
        msg += f"   Instagram: @{order[3]}\n"
        msg += f"   Followers: {order[4]}\n"
        msg += f"   Type: {order[5].title()}\n"
        if order[6]:
            msg += f"   Amount: ₹{order[6]}\n"
        msg += f"   Status: {order[8].title()}\n"
        msg += f"   Date: {order[9]}\n\n"
    
    await update.message.reply_text(msg, parse_mode='Markdown')

async def ban_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        return
    
    try:
        user_id = int(context.args[0])
        db.ban_user(user_id, 1)
        await update.message.reply_text(f"✅ User `{user_id}` ko ban kar diya gaya.", parse_mode='Markdown')
        logger.info(f"Admin banned user {user_id}")
    except (IndexError, ValueError):
        await update.message.reply_text("❌ Usage: /ban [user_id]")

async def unban_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        return
    
    try:
        user_id = int(context.args[0])
        db.ban_user(user_id, 0)
        await update.message.reply_text(f"✅ User `{user_id}` ka ban hata diya gaya.", parse_mode='Markdown')
        logger.info(f"Admin unbanned user {user_id}")
    except (IndexError, ValueError):
        await update.message.reply_text("❌ Usage: /unban [user_id]")

async def add_points(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        return
    
    try:
        user_id = int(context.args[0])
        points = int(context.args[1])
        db.update_user_points(user_id, points)
        await update.message.reply_text(f"✅ User `{user_id}` ko {points} points diye gaye.", parse_mode='Markdown')
        
        # Notify user
        try:
            new_points = db.get_user_points(user_id)
            await context.bot.send_message(
                user_id,
                f"🎉 *Points Added!*\n\nAapko {points} points diye gaye hain!\n💎 Naya balance: {new_points} points",
                parse_mode='Markdown'
            )
        except:
            pass
        
        logger.info(f"Admin added {points} points to user {user_id}")
    except (IndexError, ValueError):
        await update.message.reply_text("❌ Usage: /addpoints [user_id] [points]")

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    logger.error(f"Update {update} caused error {context.error}")

# ==================== MAIN FUNCTION ====================
def main():
    # Direct token - NO .env file
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Add handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("admin", admin_panel))
    application.add_handler(CommandHandler("users", list_users))
    application.add_handler(CommandHandler("orders", list_orders))
    application.add_handler(CommandHandler("free_orders", list_orders))
    application.add_handler(CommandHandler("paid_orders", list_orders))
    application.add_handler(CommandHandler("ban", ban_user))
    application.add_handler(CommandHandler("unban", unban_user))
    application.add_handler(CommandHandler("addpoints", add_points))
    
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.add_handler(CallbackQueryHandler(button_callback))
    
    # Error handler
    application.add_error_handler(error_handler)
    
    # Start bot
    print("=" * 50)
    print("🤖 Bot started! Press Ctrl+C to stop.")
    print(f"👤 Admin ID: {ADMIN_IDS}")
    print(f"🤖 Bot Username: @earninstafollowers_bot")
    print(f"📁 Database: bot_database.db")
    print("=" * 50)
    
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()