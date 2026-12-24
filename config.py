import os

BOT_TOKEN = os.getenv("BOT_TOKEN", "SIZNING_BOT_TOKENINGIZ")
OWNER_ID = int(os.getenv("OWNER_ID", "123456789"))  # O'zingizning Telegram ID

# Backup (zaxira nusxa) yuboriladigan yopiq kanal ID (masalan: -1001234567890)
BACKUP_CHANNEL_ID = os.getenv("BACKUP_CHANNEL_ID", "")

# VIP to'lov ma'lumotlari
PAYMENT_CARD = "8600 0000 0000 0000"
PAYMENT_OWNER = "Ism Familiya"
VIP_PRICE_TEXT = "10 000 so'm (30 kun)"
VIP_DAYS = 30
